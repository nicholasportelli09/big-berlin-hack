import CoreGraphics
import CryptoKit
import Foundation

#if canImport(llama)
import llama
#elseif canImport(CLlamaLocal)
import CLlamaLocal
#endif

#if canImport(llama) || canImport(CLlamaLocal)
final class LlamaBackend: SummitBackend {
    private static let initialize: Void = {
        ggml_backend_load_all()
        llama_backend_init()
    }()

    private let directory: URL
    private let stack: SummitModelStack
    private var base: LlamaModel?
    private var merged: (path: String, model: LlamaModel)?
    private var describer: LlamaModel?
    private var adapters: [String: OpaquePointer] = [:]
    private var projector: OpaquePointer?
    private var loaded = false
    private let cachePrefixes: Bool
    private let stateDirectory: URL?
    let runtime = "llama.cpp / Metal"

    init(directory: URL, stack: SummitModelStack, cachePrefixes: Bool = true, stateDirectory: URL? = nil) {
        self.directory = directory
        self.stack = stack
        self.cachePrefixes = cachePrefixes
        self.stateDirectory = cachePrefixes ? stateDirectory : nil
    }

    deinit {
        if let projector { mtmd_free(projector) }
        // The model owns its adapters and releases them after its context.
    }

    func load(includeVision: Bool) throws {
        if !loaded {
            _ = Self.initialize
            guard llama_supports_gpu_offload() else {
                throw SummitEngineError.modelLoad("GPU backend is unavailable")
            }
            if let path = stack.base {
                try requireFile(path)
                let model = try LlamaModel(url: url(path), identity: fileIdentity(path), stateDirectory: stateDirectory)
                for (role, file) in (stack.adapters ?? [:]).sorted(by: { $0.key < $1.key }) {
                    try requireFile(file)
                    guard let adapter = llama_adapter_lora_init(model.model, url(file).path) else {
                        throw SummitEngineError.adapterLoad(file)
                    }
                    adapters[role] = adapter
                }
                base = model
            } else {
                _ = try mergedModel(for: "router")
            }
            loaded = true
        }
        if includeVision { _ = try visionModel() }
    }

    func generate(_ request: GenerationRequest) throws -> GenerationResult {
        let start = SummitClock.now
        let model: LlamaModel
        let selectedAdapter: OpaquePointer?
        let activeProjector: OpaquePointer?
        let source: String
        var didLoad = false

        if request.image != nil {
            didLoad = projector == nil
            (model, activeProjector) = try visionModel()
            selectedAdapter = nil
            source = "describer"
        } else if let path = stack.merged?[request.role] {
            didLoad = merged?.path != path
            model = try mergedModel(for: request.role)
            selectedAdapter = nil
            activeProjector = nil
            source = "merged"
        } else if let base {
            model = base
            selectedAdapter = adapters[request.role]
            activeProjector = nil
            source = selectedAdapter == nil ? "base" : "adapter"
        } else {
            throw SummitEngineError.modelLoad("no model configured for \(request.role)")
        }
        let loadMs = didLoad ? SummitClock.ms(since: start) : 0

        try model.prepare(adapter: selectedAdapter, role: request.role)
        let marker = activeProjector.flatMap { mtmd_get_marker($0).map(String.init(cString:)) }
        let prompt = QwenPrompt.render(
            system: request.system, user: request.user, tools: request.tools, mediaMarker: marker
        )
        let prefillStart = SummitClock.now
        let position: llama_pos
        var reused = 0
        if let image = request.image, let activeProjector, marker != nil {
            position = try model.prefill(prompt, image: image, projector: activeProjector, reserve: request.maxTokens)
        } else if request.image != nil {
            throw SummitEngineError.projectionLoad("missing image marker")
        } else {
            // Each role keeps one adapter and one system prompt, so its prompt prefix can be reused.
            let prefix = cachePrefixes ? QwenPrompt.prefix(system: request.system, tools: request.tools) : nil
            (position, reused) = try model.prefill(
                prompt, prefix: prefix, cacheKey: cacheKey(source: source, role: request.role), reserve: request.maxTokens
            )
        }
        let prefillMs = SummitClock.ms(since: prefillStart)
        var result = try model.complete(
            from: position, limit: request.maxTokens, startedAt: start, loadMs: loadMs, source: source
        )
        result.promptTokens = Int(position)
        result.reusedPromptTokens = reused
        result.prefillMs = prefillMs
        return result
    }

    func warmPrefix(_ request: GenerationRequest) throws {
        guard cachePrefixes, request.image == nil else { return }
        let model: LlamaModel
        let adapter: OpaquePointer?
        let source: String
        if let path = stack.merged?[request.role] {
            guard merged?.path == path, let open = merged?.model else { return }  // never load a merged GGUF to warm it
            (model, adapter, source) = (open, nil, "merged")
        } else if let base {
            adapter = adapters[request.role]
            (model, source) = (base, adapter == nil ? "base" : "adapter")
        } else {
            return
        }
        try model.prepare(adapter: adapter, role: request.role)
        try model.cachePrefix(
            QwenPrompt.prefix(system: request.system, tools: request.tools),
            cacheKey: cacheKey(source: source, role: request.role)
        )
    }

    var cachedStateBytes: Int {
        [base, merged?.model, describer].compactMap { $0 }.reduce(0) { $0 + $1.cachedPrefixBytes }
    }

    private func mergedModel(for role: String) throws -> LlamaModel {
        guard let path = stack.merged?[role] else {
            throw SummitEngineError.modelLoad("no merged GGUF configured for \(role)")
        }
        if let merged, merged.path == path { return merged.model }
        merged = nil
        try requireFile(path)
        let model = try LlamaModel(url: url(path), identity: fileIdentity(path), stateDirectory: stateDirectory)
        merged = (path, model)
        return model
    }

    private func visionModel() throws -> (LlamaModel, OpaquePointer) {
        guard let vision = stack.vision else { throw SummitEngineError.projectionLoad("no projector configured") }
        let configuredVisionModel = vision.model.map { url($0).resolvingSymlinksInPath().standardizedFileURL }
        let configuredBase = stack.base.map { url($0).resolvingSymlinksInPath().standardizedFileURL }
        let externalModel = configuredVisionModel != nil && configuredVisionModel != configuredBase
        if let projector, let model = externalModel ? describer : base { return (model, projector) }

        let model: LlamaModel
        if externalModel, let path = vision.model {
            try requireFile(path)
            model = try LlamaModel(url: url(path), identity: fileIdentity(path), stateDirectory: nil)
        } else if let base {
            model = base
        } else {
            throw SummitEngineError.projectionLoad("no model configured for the projector")
        }
        try requireFile(vision.projector)
        var parameters = mtmd_context_params_default()
        parameters.use_gpu = true
        parameters.print_timings = false
        parameters.n_threads = LlamaModel.threads
        // Bound the dynamic image embedding to fit alongside text within the context.
        parameters.image_max_tokens = 768
        guard let projector = mtmd_init_from_file(url(vision.projector).path, model.model, parameters) else {
            throw SummitEngineError.projectionLoad(vision.projector)
        }
        guard mtmd_support_vision(projector) else {
            mtmd_free(projector)
            throw SummitEngineError.projectionLoad(vision.projector)
        }
        if externalModel { describer = model }
        self.projector = projector
        return (model, projector)
    }

    private func url(_ path: String) -> URL { directory.appendingPathComponent(path) }

    /// A cached state belongs to one role on one set of weights: the adapter or merged file is part of its key.
    private func cacheKey(source: String, role: String) -> String {
        switch source {
        case "adapter": "adapter:\(role):\(stack.adapters?[role].map(fileIdentity) ?? "")"
        case "merged": "merged:\(role):\(stack.merged?[role].map(fileIdentity) ?? "")"
        default: "\(source):\(role)"
        }
    }

    /// Name, size and modification time: a replaced model or adapter file gets new cached states.
    private func fileIdentity(_ path: String) -> String {
        let file = url(path).resolvingSymlinksInPath()
        let values = try? file.resourceValues(forKeys: [.fileSizeKey, .contentModificationDateKey])
        let modified = values?.contentModificationDate?.timeIntervalSince1970 ?? 0
        return "\(path):\(values?.fileSize ?? 0):\(modified)"
    }

    private func requireFile(_ path: String) throws {
        let file = url(path).resolvingSymlinksInPath()
        guard let values = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
              values.isRegularFile == true, (values.fileSize ?? 0) > 0
        else { throw SummitEngineError.missingFile(path) }
    }
}

private final class LlamaModel {
    static let threads = Int32(max(1, min(4, ProcessInfo.processInfo.activeProcessorCount - 1)))
    private static let batchSize: Int32 = 512
    let model: OpaquePointer
    private let context: OpaquePointer
    private let vocab: OpaquePointer
    private let identity: String
    private let stateDirectory: URL?

    init(url: URL, identity: String, stateDirectory: URL?) throws {
        self.identity = identity
        self.stateDirectory = stateDirectory
        var modelParams = llama_model_default_params()
        modelParams.n_gpu_layers = .max
        guard let model = llama_model_load_from_file(url.path, modelParams) else {
            throw SummitEngineError.modelLoad(url.lastPathComponent)
        }

        var contextParams = llama_context_default_params()
        contextParams.n_ctx = 4096
        contextParams.n_batch = UInt32(Self.batchSize)
        contextParams.n_ubatch = UInt32(Self.batchSize)
        contextParams.n_threads = Self.threads
        contextParams.n_threads_batch = Self.threads
        guard let vocab = llama_model_get_vocab(model),
              let context = llama_init_from_model(model, contextParams)
        else {
            llama_model_free(model)
            throw SummitEngineError.modelLoad(url.lastPathComponent)
        }
        self.model = model
        self.context = context
        self.vocab = vocab
    }

    deinit {
        llama_free(context)
        llama_model_free(model)
    }

    func prepare(adapter: OpaquePointer?, role: String) throws {
        llama_memory_clear(llama_get_memory(context), true)
        let status: Int32
        if let adapter {
            var next: OpaquePointer? = adapter
            var scale: Float = 1
            status = llama_set_adapters_lora(context, &next, 1, &scale)
        } else {
            status = llama_set_adapters_lora(context, nil, 0, nil)
        }
        guard status == 0 else { throw SummitEngineError.adapterLoad(role) }
    }

    /// A role's state after its prefix. With a state directory the bytes are a slice of the memory-mapped
    /// state file, so they do not add to the app's memory footprint.
    private struct CachedPrefix {
        let tokens: [llama_token]
        let state: Data
    }

    /// Model state after a role's system turn, by role: restoring it skips most of every prompt.
    private var prefixes: [String: CachedPrefix] = [:]

    /// Fills the context with the prompt and returns its length and how many leading tokens came from the
    /// cache. The cache is used only when the prompt's tokens start with the prefix's own tokens, so the
    /// model reads the same tokens either way.
    func prefill(_ prompt: String, prefix: String?, cacheKey: String, reserve: Int) throws -> (llama_pos, Int) {
        let tokens = try tokenize(prompt)
        guard tokens.count + reserve <= Int(llama_n_ctx(context)) else {
            throw SummitEngineError.inference("prompt exceeds the context window")
        }
        let memory = llama_get_memory(context)
        if let prefix {
            let head = try tokenize(prefix)
            if head.count < tokens.count, tokens.starts(with: head) {
                if let cached = cachedPrefix(cacheKey, tokens: head) {
                    llama_memory_clear(memory, true)
                    let read = cached.state.withUnsafeBytes { buffer in
                        llama_state_seq_set_data(
                            context, buffer.bindMemory(to: UInt8.self).baseAddress, buffer.count, 0
                        )
                    }
                    if read == cached.state.count {
                        try decode(tokens, from: head.count)
                        return (llama_pos(tokens.count), head.count)
                    }
                    prefixes[cacheKey] = nil
                }
                llama_memory_clear(memory, true)
                try decode(head, from: 0)
                keepState(of: head, as: cacheKey)
                try decode(tokens, from: head.count)
                return (llama_pos(tokens.count), 0)
            }
        }
        llama_memory_clear(memory, true)
        try decode(tokens, from: 0)
        return (llama_pos(tokens.count), 0)
    }

    var cachedPrefixBytes: Int { prefixes.values.reduce(0) { $0 + $1.state.count } }

    /// Decodes a prefix and keeps its state, unless the same prefix is already kept.
    func cachePrefix(_ prefix: String, cacheKey: String) throws {
        let head = try tokenize(prefix)
        if cachedPrefix(cacheKey, tokens: head) != nil { return }
        llama_memory_clear(llama_get_memory(context), true)
        try decode(head, from: 0)
        keepState(of: head, as: cacheKey)
    }

    private func keepState(of tokens: [llama_token], as cacheKey: String) {
        let size = llama_state_seq_get_size(context, 0)
        var state = [UInt8](repeating: 0, count: size)
        let written = state.withUnsafeMutableBufferPointer { buffer in
            llama_state_seq_get_data(context, buffer.baseAddress, size, 0)
        }
        guard size > 0, written == size else { return }
        let cached = CachedPrefix(tokens: tokens, state: Data(state))
        prefixes[cacheKey] = persist(cached, as: cacheKey) ?? cached
    }

    // MARK: Prefix states on disk

    /// Bumped with the llama.cpp build: its state format and numbers belong to one runtime.
    private static let stateFormat = "SummitEngine prompt state 1, llama.cpp b12359"

    /// The kept state for these exact tokens, from memory or from the state directory.
    private func cachedPrefix(_ cacheKey: String, tokens: [llama_token]) -> CachedPrefix? {
        if let cached = prefixes[cacheKey], cached.tokens == tokens { return cached }
        guard let file = stateFile(cacheKey), let data = try? Data(contentsOf: file, options: .alwaysMapped),
              let cached = Self.decodeState(data), cached.tokens == tokens
        else { return nil }
        prefixes[cacheKey] = cached
        return cached
    }

    private func stateFile(_ cacheKey: String) -> URL? {
        guard let stateDirectory else { return nil }
        let digest = SHA256.hash(data: Data("\(Self.stateFormat)\n\(identity)\n\(cacheKey)".utf8))
        return stateDirectory.appendingPathComponent(digest.map { String(format: "%02x", $0) }.joined() + ".state")
    }

    /// Writes the state file and returns the state mapped from it, or nil without a state directory.
    private func persist(_ cached: CachedPrefix, as cacheKey: String) -> CachedPrefix? {
        guard let file = stateFile(cacheKey) else { return nil }
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        guard (try? Self.encodeState(cached).write(to: file, options: .atomic)) != nil,
              let mapped = try? Data(contentsOf: file, options: .alwaysMapped)
        else { return nil }
        return Self.decodeState(mapped)
    }

    // "SUMMITPC", UInt32 token count, Int32 tokens, UInt64 state size, state bytes; little-endian.
    private static func encodeState(_ cached: CachedPrefix) -> Data {
        var data = Data("SUMMITPC".utf8)
        withUnsafeBytes(of: UInt32(cached.tokens.count).littleEndian) { data.append(contentsOf: $0) }
        for token in cached.tokens { withUnsafeBytes(of: token.littleEndian) { data.append(contentsOf: $0) } }
        withUnsafeBytes(of: UInt64(cached.state.count).littleEndian) { data.append(contentsOf: $0) }
        data.append(contentsOf: cached.state)
        return data
    }

    private static func decodeState(_ data: Data) -> CachedPrefix? {
        var offset = 0
        func read<T: FixedWidthInteger>(_: T.Type) -> T? {
            let size = MemoryLayout<T>.size
            guard offset + size <= data.count else { return nil }
            var value = T.zero
            withUnsafeMutableBytes(of: &value) { data.copyBytes(to: $0, from: offset..<offset + size) }
            offset += size
            return T(littleEndian: value)
        }
        guard data.prefix(8) == Data("SUMMITPC".utf8) else { return nil }
        offset = 8
        guard let count = read(UInt32.self), Int(count) <= 1_000_000 else { return nil }
        var tokens: [llama_token] = []
        tokens.reserveCapacity(Int(count))
        for _ in 0..<count {
            guard let token = read(Int32.self) else { return nil }
            tokens.append(token)
        }
        guard let size = read(UInt64.self), offset + Int(size) == data.count else { return nil }
        // A slice keeps the mapping instead of copying the bytes.
        return CachedPrefix(tokens: tokens, state: data[(data.startIndex + offset)...])
    }

    private func tokenize(_ text: String) throws -> [llama_token] {
        guard let length = Int32(exactly: text.utf8.count), length > 0, length <= 1_000_000 else {
            throw SummitEngineError.inference("prompt length is out of range")
        }
        return try text.withCString { pointer in
            let needed = llama_tokenize(vocab, pointer, length, nil, 0, true, true)
            guard needed < 0, needed != .min else { throw SummitEngineError.inference("could not tokenize prompt") }
            var tokens = [llama_token](repeating: 0, count: Int(-needed))
            let count = llama_tokenize(vocab, pointer, length, &tokens, -needed, true, true)
            guard count > 0 else { throw SummitEngineError.inference("could not tokenize prompt") }
            return Array(tokens.prefix(Int(count)))
        }
    }

    /// Decodes tokens[start...] after what the context already holds, in batches.
    private func decode(_ tokens: [llama_token], from start: Int) throws {
        var pending = Array(tokens[start...])
        try pending.withUnsafeMutableBufferPointer { buffer in
            guard let base = buffer.baseAddress else { throw SummitEngineError.inference("empty prompt") }
            for offset in stride(from: 0, to: buffer.count, by: Int(Self.batchSize)) {
                try Task.checkCancellation()
                let count = Int32(min(Int(Self.batchSize), buffer.count - offset))
                try decode(llama_batch_get_one(base.advanced(by: offset), count))
            }
        }
    }

    func prefill(_ prompt: String, image: CGImage, projector: OpaquePointer, reserve: Int) throws -> llama_pos {
        let (rgb, width, height) = try Self.pixels(from: image)
        guard let bitmap = rgb.withUnsafeBufferPointer({ mtmd_bitmap_init(width, height, $0.baseAddress) }) else {
            throw SummitEngineError.inference("could not create a photo input")
        }
        defer { mtmd_bitmap_free(bitmap) }

        guard let chunks = mtmd_input_chunks_init() else {
            throw SummitEngineError.inference("could not allocate photo tokens")
        }
        defer { mtmd_input_chunks_free(chunks) }

        let status = prompt.withCString { text in
            var input = mtmd_input_text(text: text, text_len: prompt.utf8.count, add_special: true, parse_special: true)
            var pointer: OpaquePointer? = bitmap
            return mtmd_tokenize(projector, chunks, &input, &pointer, 1)
        }
        guard status == 0 else { throw SummitEngineError.inference("could not tokenize photo (\(status))") }
        guard mtmd_helper_get_n_tokens(chunks) + reserve <= Int(llama_n_ctx(context)) else {
            throw SummitEngineError.inference("photo exceeds the context window")
        }
        try Task.checkCancellation()

        var next: llama_pos = 0
        let outcome = mtmd_helper_eval_chunks(projector, context, chunks, 0, 0, Self.batchSize, true, &next)
        guard outcome == 0 else { throw SummitEngineError.inference("could not encode photo (\(outcome))") }
        return next
    }

    func complete(from position: llama_pos, limit: Int, startedAt: UInt64, loadMs: Double, source: String) throws
        -> GenerationResult {
        guard let sampler = llama_sampler_init_greedy() else {
            throw SummitEngineError.inference("could not create the sampler")
        }
        defer { llama_sampler_free(sampler) }

        var next = position
        var count = 0
        var first: UInt64?
        var last: UInt64?
        var output: [UInt8] = []
        var piece = [CChar](repeating: 0, count: 256)

        for index in 0..<limit {
            try Task.checkCancellation()
            var token = llama_sampler_sample(sampler, context, -1)
            if llama_vocab_is_eog(vocab, token) { break }

            let tokenAt = SummitClock.now
            if first == nil { first = tokenAt }
            last = tokenAt
            count += 1
            var length = llama_token_to_piece(vocab, token, &piece, Int32(piece.count), 0, true)
            if length < 0 {
                piece = [CChar](repeating: 0, count: Int(-length))
                length = llama_token_to_piece(vocab, token, &piece, Int32(piece.count), 0, true)
            }
            guard length >= 0 else { throw SummitEngineError.inference("could not decode a generated token") }
            output.append(contentsOf: piece.prefix(Int(length)).map(UInt8.init(bitPattern:)))
            if index + 1 == limit { break }

            try withUnsafeMutablePointer(to: &token) { tokenPointer in
                try withUnsafeMutablePointer(to: &next) { positionPointer in
                    var batch = llama_batch_get_one(tokenPointer, 1)
                    batch.pos = positionPointer
                    try decode(batch)
                }
            }
            next += 1
        }

        return GenerationResult(
            text: String(decoding: output, as: UTF8.self), modelSource: source, loadMs: loadMs,
            firstTokenMs: first.map { SummitClock.ms(since: startedAt, until: $0) },
            generatedTokens: count, decodeMs: first.flatMap { begin in
                last.map { SummitClock.ms(since: begin, until: $0) }
            } ?? 0
        )
    }

    private func decode(_ batch: llama_batch) throws {
        let result = llama_decode(context, batch)
        guard result == 0 else { throw SummitEngineError.inference("llama_decode returned \(result)") }
    }

    private static func pixels(from image: CGImage) throws -> ([UInt8], UInt32, UInt32) {
        guard image.width > 0, image.height > 0 else { throw SummitEngineError.inference("empty photo") }
        let scale = min(1.0, 1024.0 / Double(max(image.width, image.height)))
        let width = max(1, Int((Double(image.width) * scale).rounded()))
        let height = max(1, Int((Double(image.height) * scale).rounded()))
        var rgba = [UInt8](repeating: 0, count: width * height * 4)
        let drewImage = rgba.withUnsafeMutableBytes { pixels in
            guard let context = CGContext(
                data: pixels.baseAddress, width: width, height: height, bitsPerComponent: 8,
                bytesPerRow: width * 4, space: CGColorSpace(name: CGColorSpace.sRGB) ?? CGColorSpaceCreateDeviceRGB(),
                bitmapInfo: CGBitmapInfo.byteOrder32Big.rawValue | CGImageAlphaInfo.premultipliedLast.rawValue
            ) else { return false }
            context.interpolationQuality = .high
            context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
            return true
        }
        guard drewImage else { throw SummitEngineError.inference("could not draw the photo") }
        var rgb = [UInt8]()
        rgb.reserveCapacity(width * height * 3)
        for index in stride(from: 0, to: rgba.count, by: 4) {
            rgb.append(rgba[index])
            rgb.append(rgba[index + 1])
            rgb.append(rgba[index + 2])
        }
        return (rgb, UInt32(width), UInt32(height))
    }
}
#else
final class LlamaBackend: SummitBackend {
    let runtime = "unavailable"

    init(directory: URL, stack: SummitModelStack) {}

    func load(includeVision: Bool) throws { throw SummitEngineError.unavailableBackend }

    func generate(_ request: GenerationRequest) throws -> GenerationResult {
        throw SummitEngineError.unavailableBackend
    }
}
#endif
