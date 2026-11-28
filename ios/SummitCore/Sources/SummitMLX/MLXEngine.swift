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
        Memory.peakMemory = 0
        let loader = LocalTokenizerLoader()
        let loaded: ModelContainer
        do {
            loaded = files.vision
                ? try await VLMModelFactory.shared.loadContainer(from: directory, using: loader)
                : try await LLMModelFactory.shared.loadContainer(from: directory, using: loader)
        } catch {
            throw EngineError.loadFailed("\(directory.lastPathComponent): \(error)")
        }
        set { $0.container = loaded; $0.modelName = directory.lastPathComponent }
        return LoadReport(engine: kind, model: directory.lastPathComponent, milliseconds: millisecondsSince(start),
                          memory: snapshot())
    }

    public func unload() async {
        let old = get { ($0.container, $0.adapter) }
        if let container = old.0, let adapter = old.1 {
            await container.perform { context in context.model.unload(adapter: adapter.value) }
        }
        set { $0.container = nil; $0.adapter = nil; $0.modelName = "" }
        Memory.clearCache()
    }

    public func setAdapter(_ url: URL?) async throws {
        guard let container = get(\.container) else { throw EngineError.noModelLoaded }
        let current = get(\.adapter)
        guard current?.url != url else { return }
        let newAdapter: ModelAdapter? = try await container.perform { context in
            if let current { context.model.unload(adapter: current.value) }
            guard let url else { return nil }
            do {
                let adapter = try PEFTRemap.loadAdapter(at: url, for: context.model)
                try context.model.load(adapter: adapter)
                return adapter
            } catch {
                throw EngineError.adapterFailed("\(url.lastPathComponent): \(error)")
            }
        }
        set { $0.adapter = newAdapter.map { (url!, $0) } }
    }

    // MARK: - Generation

    public func generate(_ request: EngineRequest) async throws -> EngineOutput {
        guard let container = get(\.container) else { throw EngineError.noModelLoaded }
        let parameters = GenerateParameters(maxTokens: request.maxTokens, temperature: 0)
        let stops = request.stop + [PromptBuilder.endOfTurn]
        let started = ContinuousClock.now
        let result: (tokens: [Int], promptTokens: Int, prefill: Double, decode: Double) =
            try await container.perform(nonSendable: request.input) { context, input in
                let lmInput: LMInput
                switch input {
                case .rendered(let prompt):
                    let ids = context.tokenizer.encode(text: prompt, addSpecialTokens: false)
                    lmInput = LMInput(tokens: MLXArray(ids.map(Int32.init)))
                case .vision(let system, let user, let image):
                    guard let ciImage = CIImage(data: image) else {
                        throw EngineError.generationFailed("could not decode the image")
                    }
                    var chat: [Chat.Message] = []
                    if let system { chat.append(.system(system)) }
                    chat.append(.user(user, images: [.ciImage(ciImage)]))
                    let userInput = UserInput(chat: chat, additionalContext: ["enable_thinking": false])
                    lmInput = try await context.processor.prepare(input: userInput)
                }
                let promptCount = lmInput.text.tokens.size
                var tokens: [Int] = []
                var prefill = 0.0, decode = 0.0
                tokenLoop: for await event in try generateTokens(input: lmInput, parameters: parameters, context: context) {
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
                return (tokens, promptCount, prefill, decode)
            }
        var text = await container.tokenizer.decode(tokenIds: result.tokens, skipSpecialTokens: true)
        for stop in stops { if let r = text.range(of: stop) { text = String(text[..<r.lowerBound]) } }
        let total = millisecondsSince(started)
        let prefillMs = Int(result.prefill * 1000)
        let decodeMs = result.decode > 0 ? Int(result.decode * 1000) : max(0, total - prefillMs)
        let metrics = GenerationMetrics(engine: kind.rawValue, promptTokens: result.promptTokens,
                                        generatedTokens: result.tokens.count, prefillMilliseconds: prefillMs,
                                        decodeMilliseconds: decodeMs, memory: snapshot())
        return EngineOutput(text: text, metrics: metrics)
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
