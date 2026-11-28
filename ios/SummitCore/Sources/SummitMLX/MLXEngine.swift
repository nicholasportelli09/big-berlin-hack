import CoreImage
import Foundation
import MLX
import MLXLLM
import MLXLMCommon
import MLXVLM
import SummitInference
import Tokenizers

/// Engine 2: MLX Swift with MLX-format safetensors models (e.g. `mlx-community/Qwen3.5-2B-4bit`), LoRA adapters
/// (MLX-native or Hugging Face PEFT, as distil labs exports them) and the Qwen3.5 vision model.
///
/// Text prompts arrive fully rendered (`PromptBuilder`) and are tokenized as is, exactly like llama.cpp gets
/// them, and the raw decoded text comes back, so parsing and schema checks are identical on both engines.
/// MLX does not enforce `OutputConstraint` while decoding; the output is checked after, as on every engine.
public final class MLXEngine: InferenceEngine, @unchecked Sendable {
    public let kind = EngineKind.mlx
    public let capabilities = EngineCapabilities(vision: true, runtimeAdapters: true, constrainedDecoding: false)

    /// The engine's state is only touched by one call at a time (`ModelManager` serialises); the lock guards
    /// against misuse from elsewhere.
    private let lock = NSLock()
    private var container: ModelContainer?
    private var adapter: (url: URL, value: ModelAdapter)?
    private var modelName = ""
    /// PROTOTYPE: the loaded model's folder, part of every snapshot key.
    private var modelPath = ""
    /// Cache state after each role's constant prompt prefix, keyed by prefix tokens and adapter (see
    /// `PromptBuilder.cacheablePrefix`). Copied before use, so the saved state is never modified.
    private var snapshots: [SnapshotKey: CacheSnapshot] = [:]
    /// PROTOTYPE: llama.cpp's vocabulary for grammar-constrained decoding, when the model folder has
    /// `grammar-vocab.gguf` (llama.cpp's models/ggml-vocab-qwen35.gguf). Without it MLX checks after only.
    private var grammarVocabulary: GrammarVocabulary?

    struct SnapshotKey: Hashable {
        /// PROTOTYPE: the model folder, so saved prefixes survive unloading and reloading the same model
        /// (the photo path swaps the 2B out for the describer) and never reach another model.
        let model: String
        let prefix: [Int]
        let adapter: URL?
    }

    final class CacheSnapshot: @unchecked Sendable {
        let layers: [any KVCache]
        init(_ layers: [any KVCache]) { self.layers = layers }
    }

    /// PROTOTYPE: keep each role's saved prefix when the model is unloaded, for its reload (the photo path
    /// swaps the 2B out for the describer). Off by default: unloading then frees everything.
    nonisolated(unsafe) public static var keepSnapshotsAcrossReload = false

    /// GPU buffer cache MLX may keep between calls; small on the phone so freed memory goes back to iOS.
    public init(cacheLimitBytes: Int = 64 << 20) {
        Memory.cacheLimit = cacheLimitBytes
    }

    // MARK: - Loading

    public func load(_ files: ModelFiles) async throws -> LoadReport {
        let start = ContinuousClock.now
        await unload()
        let directory = files.model
        guard FileManager.default.fileExists(atPath: directory.appending(path: "config.json").path) else {
            throw EngineError.fileMissing("\(directory.lastPathComponent)/config.json")
        }
        let loader = LocalTokenizerLoader()
        let loaded: ModelContainer
        do {
            loaded = files.vision
                ? try await VLMModelFactory.shared.loadContainer(from: directory, using: loader)
                : try await LLMModelFactory.shared.loadContainer(from: directory, using: loader)
        } catch {
            throw EngineError.loadFailed("\(directory.lastPathComponent): \(error)")
        }
        let vocabularyFile = directory.appending(path: "grammar-vocab.gguf")
        let vocabulary = !files.vision && FileManager.default.fileExists(atPath: vocabularyFile.path)
            && ProcessInfo.processInfo.environment["SUMMIT_MLX_GRAMMAR"] != "0"
            ? GrammarVocabulary(url: vocabularyFile) : nil
        set {
            $0.container = loaded; $0.modelName = directory.lastPathComponent; $0.grammarVocabulary = vocabulary
            $0.modelPath = directory.path
            $0.snapshots = $0.snapshots.filter { $0.key.model == directory.path }
        }
        return LoadReport(engine: kind, model: directory.lastPathComponent, milliseconds: millisecondsSince(start),
                          memory: snapshot())
    }

    public func unload() async {
        let old = get { ($0.container, $0.adapter) }
        if let container = old.0, let adapter = old.1 {
            await container.perform { context in context.model.unload(adapter: adapter.value) }
        }
        // PROTOTYPE: saved prefixes stay (they are small next to the weights) for a reload of the same model.
        let keep = Self.keepSnapshotsAcrossReload
            || ProcessInfo.processInfo.environment["SUMMIT_MLX_KEEP_SNAPSHOTS"] == "1"
        set {
            $0.container = nil; $0.adapter = nil; $0.modelName = ""; $0.grammarVocabulary = nil
            if !keep { $0.snapshots = [:] }
        }
        Memory.clearCache()
    }

    public func setAdapter(_ url: URL?) async throws {
        guard let container = get(\.container) else { throw EngineError.noModelLoaded }
        let current = get(\.adapter)
        guard current?.url != url else { return }
        // Build the new adapter before touching the model, so a bad file leaves the current one in place.
        let prepared: ModelAdapter? = try await container.perform { context in
            guard let url else { return nil }
            do { return try PEFTRemap.loadAdapter(at: url, for: context.model) } catch {
                throw EngineError.adapterFailed("\(url.lastPathComponent): \(error)")
            }
        }
        if let current {
            await container.perform { context in context.model.unload(adapter: current.value) }
            set { $0.adapter = nil }
        }
        guard let prepared, let url else { return }
        try await container.perform { context in
            do { try context.model.load(adapter: prepared) } catch {
                throw EngineError.adapterFailed("\(url.lastPathComponent): \(error)")
            }
        }
        set { $0.adapter = (url, prepared) }
    }

    // MARK: - Generation

    public func generate(_ request: EngineRequest) async throws -> EngineOutput {
        guard let container = get(\.container) else { throw EngineError.noModelLoaded }
        let parameters = GenerateParameters(maxTokens: request.maxTokens, temperature: 0)
        let stops = request.stop + [PromptBuilder.endOfTurn]
        let started = ContinuousClock.now
        let adapterURL = get { $0.adapter?.url }
        let modelPath = get(\.modelPath)
        let known = get { $0.snapshots }
        // PROTOTYPE: decode under the same grammar llama.cpp uses, when the vocabulary is there.
        let components: GenerationComponents
        if let constraint = request.constraint, let vocabulary = get(\.grammarVocabulary) {
            let gbnf = try GrammarBuilder.gbnf(for: constraint)
            guard vocabulary.accepts(gbnf) else { throw EngineError.badConstraint("llama.cpp rejected the grammar") }
            components = GenerationComponents(logitProcessorFactory: {
                GrammarLogitProcessor(vocabulary: vocabulary, state: GrammarState(vocabulary, gbnf: gbnf)!)
            })
        } else {
            components = GenerationComponents()
        }
        let result: (tokens: [Int], promptTokens: Int, prefill: Double, decode: Double, reused: Int,
                     newSnapshot: (SnapshotKey, CacheSnapshot)?) =
            try await container.perform(nonSendable: request.input) { context, input in
                let lmInput: LMInput
                var cache: [any KVCache]? = nil
                var reused = 0
                var newSnapshot: (SnapshotKey, CacheSnapshot)? = nil
                var promptCount = 0
                switch input {
                case .rendered(let prompt):
                    let ids = context.tokenizer.encode(text: prompt, addSpecialTokens: false)
                    promptCount = ids.count
                    var start = 0
                    if let prefixText = PromptBuilder.cacheablePrefix(of: prompt) {
                        let prefix = context.tokenizer.encode(text: prefixText, addSpecialTokens: false)
                        if ids.starts(with: prefix), prefix.count < ids.count {
                            let key = SnapshotKey(model: modelPath, prefix: prefix, adapter: adapterURL)
                            if let saved = known[key] {
                                cache = saved.layers.map { $0.copy() }
                                reused = prefix.count
                            } else {
                                let fresh = try context.model.newCache(parameters: parameters)
                                Self.fill(fresh, with: prefix, model: context.model)
                                newSnapshot = (key, CacheSnapshot(fresh.map { $0.copy() }))
                                cache = fresh
                            }
                            start = prefix.count
                        }
                    }
                    lmInput = LMInput(tokens: MLXArray(ids[start...].map(Int32.init)))
                case .vision(let system, let user, let image):
                    // Same picture as llama.cpp gets: HEIC, EXIF orientation, 1024 px.
                    let ciImage = CIImage(cgImage: try ImagePreparation.cgImage(from: image))
                    var chat: [Chat.Message] = []
                    if let system { chat.append(.system(system)) }
                    chat.append(.user(user, images: [.ciImage(ciImage)]))
                    let userInput = UserInput(chat: chat, additionalContext: ["enable_thinking": false])
                    lmInput = try await context.processor.prepare(input: userInput)
                    promptCount = lmInput.text.tokens.size
                }
                var tokens: [Int] = []
                var prefill = 0.0, decode = 0.0
                let (stream, task) = try generateTokensTask(input: lmInput, cache: cache, parameters: parameters,
                                                            context: context, components: components)
                defer { task.cancel() }
                tokenLoop: for await event in stream {
                    switch event {
                    case .token(let t):
                        tokens.append(t)
                        if stops.count > 1, Self.endsWithStop(tokens, stops: stops, tokenizer: context.tokenizer) {
                            break tokenLoop
                        }
                    case .info(let info):
                        prefill = info.promptTime
                        decode = info.generateTime
                    }
                }
                task.cancel()
                await task.value  // generation has fully stopped before the model is used again
                return (tokens, promptCount, prefill, decode, reused, newSnapshot)
            }
        if let (key, snapshot) = result.newSnapshot { set { $0.snapshots[key] = snapshot } }
        var text = await container.tokenizer.decode(tokenIds: result.tokens, skipSpecialTokens: true)
        for stop in stops { if let r = text.range(of: stop) { text = String(text[..<r.lowerBound]) } }
        let total = millisecondsSince(started)
        let prefillMs = max(0, total - Int(result.decode * 1000))
        let decodeMs = result.decode > 0 ? Int(result.decode * 1000) : max(0, total - prefillMs)
        let metrics = GenerationMetrics(engine: kind.rawValue, promptTokens: result.promptTokens,
                                        generatedTokens: result.tokens.count, prefillMilliseconds: prefillMs,
                                        decodeMilliseconds: decodeMs, memory: snapshot(),
                                        reusedPromptTokens: result.reused)
        return EngineOutput(text: text, metrics: metrics)
    }

    /// Runs the model over `tokens` into `cache` in 512-token chunks (no output kept).
    static func fill(_ cache: [any KVCache], with tokens: [Int], model: any MLXLMCommon.LanguageModel) {
        var offset = 0
        while offset < tokens.count {
            let end = min(tokens.count, offset + 512)
            let chunk = MLXArray(tokens[offset..<end].map(Int32.init))[.newAxis]
            _ = model(LMInput.Text(tokens: chunk), cache: cache, state: nil)
            eval(cache)
            offset = end
        }
    }

    private static func endsWithStop(_ tokens: [Int], stops: [String], tokenizer: any MLXLMCommon.Tokenizer) -> Bool {
        let tail = tokenizer.decode(tokenIds: Array(tokens.suffix(8)), skipSpecialTokens: false)
        return stops.contains { tail.hasSuffix($0) }
    }

    // MARK: - Memory

    public func memory() async -> MemorySnapshot { snapshot() }

    private func snapshot() -> MemorySnapshot {
        .process(engineBytes: Memory.activeMemory, enginePeakBytes: Memory.peakMemory)
    }

    // MARK: - State

    private func get<T>(_ read: (MLXEngine) -> T) -> T {
        lock.lock(); defer { lock.unlock() }
        return read(self)
    }

    private func set(_ write: (MLXEngine) -> Void) {
        lock.lock(); defer { lock.unlock() }
        write(self)
    }
}

/// Loads the tokenizer from the model folder only (never the network): swift-transformers' `AutoTokenizer`,
/// bridged to mlx-swift-lm's `Tokenizer` protocol (the same bridge as mlx-swift-lm's macros, without the macro
/// package and its swift-syntax build).
struct LocalTokenizerLoader: MLXLMCommon.TokenizerLoader {
    func load(from directory: URL) async throws -> any MLXLMCommon.Tokenizer {
        TokenizerBridge(try await AutoTokenizer.from(modelFolder: directory))
    }
}

struct TokenizerBridge: MLXLMCommon.Tokenizer {
    let upstream: any Tokenizers.Tokenizer
    init(_ upstream: any Tokenizers.Tokenizer) { self.upstream = upstream }

    func encode(text: String, addSpecialTokens: Bool) -> [Int] {
        upstream.encode(text: text, addSpecialTokens: addSpecialTokens)
    }
    func decode(tokenIds: [Int], skipSpecialTokens: Bool) -> String {
        upstream.decode(tokens: tokenIds, skipSpecialTokens: skipSpecialTokens)
    }
    func convertTokenToId(_ token: String) -> Int? { upstream.convertTokenToId(token) }
    func convertIdToToken(_ id: Int) -> String? { upstream.convertIdToToken(id) }
    var bosToken: String? { upstream.bosToken }
    var eosToken: String? { upstream.eosToken }
    var unknownToken: String? { upstream.unknownToken }

    func applyChatTemplate(messages: [[String: any Sendable]], tools: [[String: any Sendable]]?,
                           additionalContext: [String: any Sendable]?) throws -> [Int] {
        do {
            return try upstream.applyChatTemplate(messages: messages, tools: tools, additionalContext: additionalContext)
        } catch Tokenizers.TokenizerError.missingChatTemplate {
            throw MLXLMCommon.TokenizerError.missingChatTemplate
        }
    }
}
