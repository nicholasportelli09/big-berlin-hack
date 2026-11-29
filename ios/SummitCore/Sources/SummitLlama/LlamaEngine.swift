import Accelerate
import Foundation
import SummitInference
import llama

/// llama.cpp settings. Defaults suit the iPhone 16 Pro and the Mac; override in tests.
public struct LlamaSettings: Sendable, Equatable {
    /// The knowledge prompt is about 3.5k tokens, plus the answer.
    public var contextLength: UInt32 = 4096
    public var batchSize: UInt32 = 512
    /// -1 = every layer on the GPU (Metal).
    public var gpuLayers: Int32 = -1
    public var threads: Int32 = Int32(max(2, min(6, ProcessInfo.processInfo.activeProcessorCount - 2)))
    /// Memory for saved prompt-prefix states (one per role in use; about 40 MB for the knowledge prompt).
    public var snapshotBudgetBytes: Int = 256 << 20
    /// Image tokens at most per photo (the photo is also scaled to 1024 px first, about 770 tokens).
    public var visionMaxImageTokens: Int32 = 1024

    public init() {}
}

/// Engine 1: llama.cpp with GGUF models, runtime LoRA adapters, GBNF-constrained decoding and vision through
/// mtmd (the model's `mmproj` file). Same llama.cpp build (b12816) on the Mac and the iPhone.
public final class LlamaEngine: InferenceEngine, @unchecked Sendable {
    public let kind = EngineKind.llamaCpp
    public let capabilities = EngineCapabilities(vision: true, runtimeAdapters: true, constrainedDecoding: true)
    public let settings: LlamaSettings

    // All llama.cpp state is touched only on `queue`.
    private let queue = DispatchQueue(label: "summit.llama", qos: .userInitiated)
    private var model: OpaquePointer?
    private var context: OpaquePointer?
    private var vision: OpaquePointer?           // mtmd_context
    private var adapters: [URL: OpaquePointer] = [:]
    private var currentAdapter: URL?
    private var modelName = ""
    /// Model state after each role's constant prompt prefix, keyed by prefix tokens and adapter.
    private var snapshots: [SnapshotKey: [UInt8]] = [:]
    private var snapshotOrder: [SnapshotKey] = []

    struct SnapshotKey: Hashable {
        let prefix: [llama_token]
        let adapter: URL?
    }

    public init(settings: LlamaSettings = LlamaSettings()) {
        self.settings = settings
        Self.initialiseBackend
    }

    deinit {
        freeAll()
    }

    private static let initialiseBackend: Void = {
        llama_backend_init()
        // Keep llama.cpp's own logging quiet; errors still surface as thrown errors.
        llama_log_set({ level, text, _ in
            if level == GGML_LOG_LEVEL_ERROR, let text { FileHandle.standardError.write(Data(String(cString: text).utf8)) }
        }, nil)
    }()

    // MARK: - InferenceEngine

    public func load(_ files: ModelFiles) async throws -> LoadReport {
        try await onQueue { try self.loadSync(files) }
    }

    public func unload() async {
        await onQueueVoid { self.freeAll() }
    }

    public func setAdapter(_ adapter: URL?) async throws {
        try await onQueue { try self.setAdapterSync(adapter) }
    }

    public func generate(_ request: EngineRequest) async throws -> EngineOutput {
        try await onQueue { try self.generateSync(request) }
    }

    public func memory() async -> MemorySnapshot {
        await onQueueValue { self.memorySync() }
    }

    public func answerYesNo(_ request: YesNoRequest) async throws -> YesNoOutput {
        try await onQueue { try self.answerYesNoSync(request) }
    }

    // MARK: - Loading

    private func loadSync(_ files: ModelFiles) throws -> LoadReport {
        let start = ContinuousClock.now
        freeAll()
        guard FileManager.default.fileExists(atPath: files.model.path) else {
            throw EngineError.fileMissing(files.model.lastPathComponent)
        }
        var mp = llama_model_default_params()
        mp.n_gpu_layers = settings.gpuLayers
        guard let m = llama_model_load_from_file(files.model.path, mp) else {
            throw EngineError.loadFailed(files.model.lastPathComponent)
        }
        model = m
        var cp = llama_context_default_params()
        cp.n_ctx = settings.contextLength
        cp.n_batch = settings.batchSize
        cp.n_ubatch = settings.batchSize
        cp.n_threads = settings.threads
        cp.n_threads_batch = settings.threads
        guard let c = llama_init_from_model(m, cp) else {
            freeAll()
            throw EngineError.loadFailed("context for \(files.model.lastPathComponent)")
        }
        context = c
        if let projector = files.projector {
            guard FileManager.default.fileExists(atPath: projector.path) else {
                freeAll()
                throw EngineError.fileMissing(projector.lastPathComponent)
            }
            var vp = mtmd_context_params_default()
            vp.use_gpu = settings.gpuLayers != 0
            vp.print_timings = false
            vp.n_threads = settings.threads
            // A hard cap well inside the context, behind the 1024 px downscale in ImagePreparation.
            vp.image_max_tokens = settings.visionMaxImageTokens
            guard let v = mtmd_init_from_file(projector.path, m, vp) else {
                freeAll()
                throw EngineError.loadFailed(projector.lastPathComponent)
            }
            vision = v
        }
        modelName = files.model.lastPathComponent
        return LoadReport(engine: kind, model: modelName, milliseconds: millisecondsSince(start), memory: memorySync())
    }

    private func setAdapterSync(_ url: URL?) throws {
        guard let model, let context else { throw EngineError.noModelLoaded }
        guard url != currentAdapter else { return }
        if let url {
            let adapter: OpaquePointer
            if let cachedAdapter = adapters[url] {
                adapter = cachedAdapter
            } else {
                guard let loaded = llama_adapter_lora_init(model, url.path) else {
                    throw EngineError.adapterFailed(url.lastPathComponent)
                }
                adapters[url] = loaded
                adapter = loaded
            }
            var list: [OpaquePointer?] = [adapter]
            var scales: [Float] = [1.0]
            guard llama_set_adapters_lora(context, &list, 1, &scales) == 0 else {
                throw EngineError.adapterFailed(url.lastPathComponent)
            }
        } else {
            _ = llama_set_adapters_lora(context, nil, 0, nil)
        }
        currentAdapter = url
        clearCache()  // snapshots are keyed by adapter, so they stay valid
    }

    private func freeAll() {
        if let vision { mtmd_free(vision) }
        for (_, a) in adapters { llama_adapter_lora_free(a) }
        if let context { llama_free(context) }
        if let model { llama_model_free(model) }
        vision = nil; adapters = [:]; context = nil; model = nil
        currentAdapter = nil; snapshots = [:]; snapshotOrder = []; modelName = ""
    }

    // MARK: - Generation

    private func generateSync(_ request: EngineRequest) throws -> EngineOutput {
        guard let model, let context else { throw EngineError.noModelLoaded }
        let vocab = llama_model_get_vocab(model)
        let grammar = try makeGrammar(vocab: vocab, constraint: request.constraint)
        defer { if let grammar { llama_sampler_free(grammar) } }

        let prefillStart = ContinuousClock.now
        let promptTokens: Int
        var reused = 0
        switch request.input {
        case .rendered(let prompt):
            let tokens = try tokenize(prompt, vocab: vocab)
            guard tokens.count + request.maxTokens < Int(llama_n_ctx(context)) else {
                throw EngineError.generationFailed("prompt of \(tokens.count) tokens does not fit the context")
            }
            reused = try prefill(tokens, prefixCount: try prefixTokenCount(prompt, tokens: tokens, vocab: vocab),
                                 context: context)
            promptTokens = tokens.count
        case .vision(let system, let user, let image):
            promptTokens = try prefillVision(system: system, user: user, image: image, maxTokens: request.maxTokens,
                                             context: context)
        }
        llama_synchronize(context)  // Metal runs decode asynchronously; stop the clock when the GPU is done
        let prefillMs = millisecondsSince(prefillStart)

        let decodeStart = ContinuousClock.now
        let vocabSize = Int(llama_vocab_n_tokens(vocab))
        var bytes: [UInt8] = []
        var generated = 0
        let stops = request.stop + [PromptBuilder.endOfTurn]
        while generated < request.maxTokens {
            guard let logits = llama_get_logits_ith(context, -1) else {
                throw EngineError.generationFailed("no logits")
            }
            let token = Self.pick(logits: logits, vocabSize: vocabSize, grammar: grammar)
            guard token >= 0 else { throw EngineError.generationFailed("the grammar allows no token") }
            if let grammar { llama_sampler_accept(grammar, token) }
            if llama_vocab_is_eog(vocab, token) { break }
            bytes += piece(token, vocab: vocab)
            generated += 1
            let soFar = String(decoding: bytes, as: UTF8.self)
            if let stop = stops.first(where: { soFar.hasSuffix($0) }) {
                bytes = Array(soFar.dropLast(stop.count).utf8)
                break
            }
            var one = [token]
            guard llama_decode(context, llama_batch_get_one(&one, 1)) == 0 else {
                throw EngineError.generationFailed("decode failed at token \(generated)")
            }
        }
        llama_synchronize(context)
        let metrics = GenerationMetrics(engine: kind.rawValue, promptTokens: promptTokens, generatedTokens: generated,
                                        prefillMilliseconds: prefillMs,
                                        decodeMilliseconds: millisecondsSince(decodeStart), memory: memorySync(),
                                        reusedPromptTokens: reused)
        return EngineOutput(text: String(decoding: bytes, as: UTF8.self), metrics: metrics)
    }

    private func makeGrammar(vocab: OpaquePointer?, constraint: OutputConstraint?) throws
        -> UnsafeMutablePointer<llama_sampler>? {
        guard let constraint else { return nil }
        let gbnf = try GrammarBuilder.gbnf(for: constraint)
        guard let grammar = llama_sampler_init_grammar(vocab, gbnf, "root") else {
            throw EngineError.badConstraint("llama.cpp rejected the grammar")
        }
        return grammar
    }

    /// Greedy decoding with the grammar checked lazily, as llama.cpp's own tools do: take the most likely token,
    /// check only that one against the grammar, and fall back to filtering the whole vocabulary (248k tokens)
    /// only when it is rejected. Returns -1 when the grammar allows nothing.
    static func pick(logits: UnsafeMutablePointer<Float>, vocabSize: Int,
                     grammar: UnsafeMutablePointer<llama_sampler>?) -> llama_token {
        var best = 0
        for i in 1..<vocabSize where logits[i] > logits[best] { best = i }
        guard let grammar else { return llama_token(best) }
        var one = llama_token_data(id: llama_token(best), logit: logits[best], p: 0)
        let allowed: Bool = withUnsafeMutablePointer(to: &one) { pointer in
            var array = llama_token_data_array(data: pointer, size: 1, selected: -1, sorted: false)
            llama_sampler_apply(grammar, &array)
            return pointer.pointee.logit.isFinite
        }
        if allowed { return llama_token(best) }
        var all = (0..<vocabSize).map { llama_token_data(id: llama_token($0), logit: logits[$0], p: 0) }
        return all.withUnsafeMutableBufferPointer { buffer -> llama_token in
            var array = llama_token_data_array(data: buffer.baseAddress, size: vocabSize, selected: -1, sorted: false)
            llama_sampler_apply(grammar, &array)
            var choice: llama_token = -1
            var bestLogit = -Float.infinity
            for i in 0..<array.size where array.data[i].logit > bestLogit {
                bestLogit = array.data[i].logit
                choice = array.data[i].id
            }
            return choice
        }
    }

    /// Reads the prompt. Every role's prompt starts with the same long text (system prompt + tool list, up to
    /// `<|im_start|>user\n`), so the model state after that part is saved once per (prefix, adapter) and restored
    /// for the next request of that role: only the user's sentence is read again. Qwen3.5's recurrent layers
    /// cannot rewind a cache, but a saved state restores exactly.
    /// Returns how many prompt tokens came from a snapshot.
    private func prefill(_ tokens: [llama_token], prefixCount: Int, context: OpaquePointer) throws -> Int {
        clearCache()
        let key = SnapshotKey(prefix: Array(tokens.prefix(prefixCount)), adapter: currentAdapter)
        var start = 0
        var fromSnapshot = false
        if prefixCount > 0, prefixCount < tokens.count {
            if let state = snapshots[key] {
                let restored = state.withUnsafeBufferPointer {
                    llama_state_seq_set_data(context, $0.baseAddress, $0.count, 0)
                }
                if restored == state.count {
                    start = prefixCount
                    fromSnapshot = true
                    snapshotOrder.removeAll { $0 == key }
                    snapshotOrder.append(key)
                } else {
                    clearCache()
                }
            } else {
                try decode(Array(tokens.prefix(prefixCount)), context: context)
                saveSnapshot(key, context: context)
                start = prefixCount
            }
        }
        try decode(Array(tokens[start...]), context: context)
        return fromSnapshot ? prefixCount : 0
    }

    private func decode(_ tokens: [llama_token], context: OpaquePointer) throws {
        var rest = tokens
        var offset = 0
        while offset < rest.count {
            let n = min(Int(settings.batchSize), rest.count - offset)
            let result = rest.withUnsafeMutableBufferPointer { buffer in
                llama_decode(context, llama_batch_get_one(buffer.baseAddress! + offset, Int32(n)))
            }
            guard result == 0 else { throw EngineError.generationFailed("prefill failed (\(result))") }
            offset += n
        }
    }

    private func saveSnapshot(_ key: SnapshotKey, context: OpaquePointer) {
        let size = llama_state_seq_get_size(context, 0)
        guard size > 0, size <= settings.snapshotBudgetBytes else { return }
        var data = [UInt8](repeating: 0, count: size)
        let written = data.withUnsafeMutableBufferPointer { llama_state_seq_get_data(context, $0.baseAddress, size, 0) }
        guard written == size else { return }
        snapshots[key] = data
        snapshotOrder.append(key)
        // Keep the total under budget, dropping the least recently used.
        while snapshots.values.reduce(0, { $0 + $1.count }) > settings.snapshotBudgetBytes, let old = snapshotOrder.first {
            snapshotOrder.removeFirst()
            snapshots[old] = nil
        }
    }

    /// Where the per-role constant part of a rendered prompt ends (after the last `<|im_start|>user\n`), in
    /// tokens. 0 when it cannot be split cleanly.
    private func prefixTokenCount(_ prompt: String, tokens: [llama_token], vocab: OpaquePointer?) throws -> Int {
        guard let prefixText = PromptBuilder.cacheablePrefix(of: prompt) else { return 0 }
        let prefix = try tokenize(prefixText, vocab: vocab)
        return tokens.starts(with: prefix) ? prefix.count : 0
    }

    /// The describer prompt in the model's chat format with mtmd's media marker where the image goes; mtmd adds
    /// `<|vision_start|>` / `<|vision_end|>` and the image embeddings itself.
    private func prefillVision(system: String?, user: String, image: Data, maxTokens: Int,
                               context: OpaquePointer) throws -> Int {
        guard let vision else { throw EngineError.unsupported("vision: no projector loaded") }
        clearCache()
        let marker = String(cString: mtmd_default_marker())
        var prompt = ""
        if let system { prompt += "<|im_start|>system\n\(system)<|im_end|>\n" }
        prompt += "<|im_start|>user\n\(marker)\(user)<|im_end|>\n" + PromptBuilder.assistantStart

        // Decoded in Swift (HEIC, EXIF orientation, downscale), not by llama.cpp's stb_image (JPEG/PNG only).
        let picture = try ImagePreparation.rgb(try ImagePreparation.cgImage(from: image))
        guard let bitmap = picture.pixels.withUnsafeBufferPointer({
            mtmd_bitmap_init(UInt32(picture.width), UInt32(picture.height), $0.baseAddress)
        }) else { throw EngineError.generationFailed("could not make the image bitmap") }
        defer { mtmd_bitmap_free(bitmap) }
        guard let chunks = mtmd_input_chunks_init() else { throw EngineError.generationFailed("chunks") }
        defer { mtmd_input_chunks_free(chunks) }
        let tokenized: Int32 = prompt.withCString { cText in
            var text = mtmd_input_text(text: cText, text_len: strlen(cText), add_special: false, parse_special: true)
            var bitmaps: [OpaquePointer?] = [bitmap]
            return mtmd_tokenize(vision, chunks, &text, &bitmaps, 1)
        }
        guard tokenized == 0 else { throw EngineError.generationFailed("mtmd_tokenize failed (\(tokenized))") }
        let needed = Int(mtmd_helper_get_n_tokens(chunks))
        guard needed + maxTokens < Int(llama_n_ctx(context)) else {
            throw EngineError.generationFailed("image prompt of \(needed) tokens does not fit the context")
        }
        var nPast: llama_pos = 0
        let result = mtmd_helper_eval_chunks(vision, context, chunks, 0, 0, Int32(settings.batchSize), true, &nPast)
        guard result == 0 else { throw EngineError.generationFailed("image prefill failed (\(result))") }
        return Int(mtmd_helper_get_n_tokens(chunks))
    }

    // MARK: - Yes/no photo check

    /// Each question is the describer's prompt (`prefillVision`, no system prompt) with that question:
    /// `<|im_start|>user\n<image>question<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n`. The part up to
    /// and including the image is the same for every question, so it is read once and the model state after it is
    /// saved; each question restores that state (a saved state restores exactly, also for Qwen3.5's recurrent
    /// layers) and reads only its own text chunk, as mtmd tokenized it, at the same positions as a full prompt.
    private func answerYesNoSync(_ request: YesNoRequest) throws -> YesNoOutput {
        guard let model, let context else { throw EngineError.noModelLoaded }
        guard let vision else { throw EngineError.unsupported("vision: no projector loaded") }
        let start = ContinuousClock.now
        let vocab = llama_model_get_vocab(model)
        let vocabSize = Int(llama_vocab_n_tokens(vocab))
        let picture = try ImagePreparation.yesNoPicture(from: request.image, longestSide: request.longestSide,
                                                        jpegQuality: request.jpegQuality)
        guard let bitmap = picture.pixels.withUnsafeBufferPointer({
            mtmd_bitmap_init(UInt32(picture.width), UInt32(picture.height), $0.baseAddress)
        }) else { throw EngineError.generationFailed("could not make the image bitmap") }
        defer { mtmd_bitmap_free(bitmap) }
        let marker = String(cString: mtmd_default_marker())
        let batch = Int32(settings.batchSize)

        var answers: [[AnswerToken]] = []
        var questionMs: [Int] = []
        var imageMs = 0, imageTokens = 0
        var saved: [UInt8] = []
        var prefixChunks = 0
        var prefixEnd: llama_pos = 0
        defer { clearCache() }
        for (index, question) in request.questions.enumerated() {
            let questionStart = ContinuousClock.now
            let prompt = "<|im_start|>user\n\(marker)\(question)<|im_end|>\n" + PromptBuilder.assistantStart
            guard let chunks = mtmd_input_chunks_init() else { throw EngineError.generationFailed("chunks") }
            defer { mtmd_input_chunks_free(chunks) }
            let tokenized: Int32 = prompt.withCString { cText in
                var text = mtmd_input_text(text: cText, text_len: strlen(cText), add_special: false, parse_special: true)
                var bitmaps: [OpaquePointer?] = [bitmap]
                return mtmd_tokenize(vision, chunks, &text, &bitmaps, 1)
            }
            guard tokenized == 0 else { throw EngineError.generationFailed("mtmd_tokenize failed (\(tokenized))") }
            let count = mtmd_input_chunks_size(chunks)
            guard count >= 2, let last = mtmd_input_chunks_get(chunks, count - 1),
                  mtmd_input_chunk_get_type(last) == MTMD_INPUT_CHUNK_TYPE_TEXT else {
                throw EngineError.generationFailed("unexpected yes/no prompt layout (\(count) chunks)")
            }
            if index == 0 {
                guard Int(mtmd_helper_get_n_tokens(chunks)) + 1 < Int(llama_n_ctx(context)) else {
                    throw EngineError.generationFailed("image prompt does not fit the context")
                }
                clearCache()
                var nPast: llama_pos = 0
                for i in 0..<(count - 1) {
                    let chunk = mtmd_input_chunks_get(chunks, i)
                    if mtmd_input_chunk_get_type(chunk) == MTMD_INPUT_CHUNK_TYPE_IMAGE {
                        imageTokens += Int(mtmd_input_chunk_get_n_tokens(chunk))
                    }
                    let result = mtmd_helper_eval_chunk_single(vision, context, chunk, nPast, 0, batch, false, &nPast)
                    guard result == 0 else { throw EngineError.generationFailed("image prefill failed (\(result))") }
                }
                prefixChunks = count - 1
                prefixEnd = nPast
                let size = llama_state_seq_get_size(context, 0)
                saved = [UInt8](repeating: 0, count: size)
                let written = saved.withUnsafeMutableBufferPointer {
                    llama_state_seq_get_data(context, $0.baseAddress, size, 0)
                }
                guard size > 0, written == size else { throw EngineError.generationFailed("could not save the image state") }
                llama_synchronize(context)
                imageMs = millisecondsSince(questionStart)
            } else {
                guard count - 1 == prefixChunks else {
                    throw EngineError.generationFailed("the image part changed between questions")
                }
                clearCache()
                let restored = saved.withUnsafeBufferPointer {
                    llama_state_seq_set_data(context, $0.baseAddress, $0.count, 0)
                }
                guard restored == saved.count else { throw EngineError.generationFailed("could not restore the image state") }
            }
            let questionClock = ContinuousClock.now
            var nPast = prefixEnd
            let result = mtmd_helper_eval_chunk_single(vision, context, last, nPast, 0, batch, true, &nPast)
            guard result == 0 else { throw EngineError.generationFailed("question prefill failed (\(result))") }
            guard let logits = llama_get_logits_ith(context, -1) else { throw EngineError.generationFailed("no logits") }
            let top = Self.mostProbable(logits: logits, vocabSize: vocabSize, count: request.topCount)
            answers.append(top.map { AnswerToken(text: String(decoding: piece($0.token, vocab: vocab), as: UTF8.self),
                                                 probability: $0.probability) })
            questionMs.append(millisecondsSince(index == 0 ? questionClock : questionStart))
        }
        return YesNoOutput(answers: answers, imageTokens: imageTokens, imageMilliseconds: imageMs,
                           questionMilliseconds: questionMs, totalMilliseconds: millisecondsSince(start))
    }

    /// The `count` most likely next tokens with their probabilities (softmax over the whole vocabulary, as
    /// llama-server's `top_logprobs`), most likely first.
    static func mostProbable(logits: UnsafePointer<Float>, vocabSize: Int, count: Int)
        -> [(token: llama_token, probability: Double)] {
        guard vocabSize > 0, count > 0 else { return [] }
        // Softmax denominator with Accelerate (the vocabulary is 248k tokens; fast in debug builds too).
        var top: Float = 0
        vDSP_maxv(logits, 1, &top, vDSP_Length(vocabSize))
        var shifted = [Float](repeating: 0, count: vocabSize)
        var minusTop = -top
        vDSP_vsadd(logits, 1, &minusTop, &shifted, 1, vDSP_Length(vocabSize))
        var n = Int32(vocabSize)
        var exps = [Float](repeating: 0, count: vocabSize)
        vvexpf(&exps, shifted, &n)
        var sum: Float = 0
        vDSP_sve(exps, 1, &sum, vDSP_Length(vocabSize))
        // The `count` largest logits, most likely first (the first index wins a tie).
        var best: [(index: Int, logit: Float)] = []
        best.reserveCapacity(count + 1)
        var floor = -Float.infinity
        var i = 0
        while i < vocabSize {
            let v = logits[i]
            if best.count < count || v > floor {
                let at = best.firstIndex { v > $0.logit } ?? best.count
                best.insert((i, v), at: at)
                if best.count > count { best.removeLast() }
                if best.count == count { floor = best[count - 1].logit }
            }
            i += 1
        }
        return best.map { (llama_token($0.index), Double(exps[$0.index]) / Double(sum)) }
    }

    private func clearCache() {
        if let context { llama_memory_clear(llama_get_memory(context), true) }
    }

    // MARK: - Tokens

    private func tokenize(_ text: String, vocab: OpaquePointer?) throws -> [llama_token] {
        let utf8Count = Int32(text.utf8.count)
        var tokens = [llama_token](repeating: 0, count: Int(utf8Count) + 8)
        var n = llama_tokenize(vocab, text, utf8Count, &tokens, Int32(tokens.count), false, true)
        if n < 0 {
            tokens = [llama_token](repeating: 0, count: Int(-n))
            n = llama_tokenize(vocab, text, utf8Count, &tokens, Int32(tokens.count), false, true)
        }
        guard n >= 0 else { throw EngineError.generationFailed("tokenize failed") }
        return Array(tokens.prefix(Int(n)))
    }

    private func piece(_ token: llama_token, vocab: OpaquePointer?) -> [UInt8] {
        var buffer = [CChar](repeating: 0, count: 64)
        var n = llama_token_to_piece(vocab, token, &buffer, Int32(buffer.count), 0, false)
        if n < 0 {
            buffer = [CChar](repeating: 0, count: Int(-n))
            n = llama_token_to_piece(vocab, token, &buffer, Int32(buffer.count), 0, false)
        }
        return buffer.prefix(Int(max(0, n))).map { UInt8(bitPattern: $0) }
    }

    // MARK: - Memory

    private func memorySync() -> MemorySnapshot {
        var engineBytes = 0
        if let model { engineBytes += Int(llama_model_size(model)) }
        if let context { engineBytes += llama_state_get_size(context) }
        engineBytes += snapshots.values.reduce(0) { $0 + $1.count }
        return .process(engineBytes: engineBytes)
    }

    // MARK: - Queue

    private func onQueue<T: Sendable>(_ work: @escaping @Sendable () throws -> T) async throws -> T {
        try await withCheckedThrowingContinuation { continuation in
            queue.async { continuation.resume(with: Result { try work() }) }
        }
    }

    private func onQueueValue<T: Sendable>(_ work: @escaping @Sendable () -> T) async -> T {
        await withCheckedContinuation { continuation in queue.async { continuation.resume(returning: work()) } }
    }

    private func onQueueVoid(_ work: @escaping @Sendable () -> Void) async {
        await onQueueValue(work)
    }
}
