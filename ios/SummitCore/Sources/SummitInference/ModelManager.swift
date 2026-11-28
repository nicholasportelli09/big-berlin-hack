import Foundation
import SummitContract

/// Which files make up each model role. All trained roles share one base GGUF; each adds a LoRA adapter once the
/// model lane delivers it. A role whose adapter file does not exist runs on the plain base model with its trained
/// system prompt (ARCHITECTURE: "works before training").
public struct ModelCatalog: Sendable, Equatable {
    public let baseModel: String
    public let adapters: [ModelRole: String]
    /// The vision describer is a separate model (Qwen3.5-0.8B + its image projector), loaded only for photos.
    public let describerModel: String
    public let describerProjector: String

    public init(baseModel: String = "Qwen3.5-2B-Q4_K_M.gguf",
                adapters: [ModelRole: String] = [.router: "router.gguf", .controller: "controller.gguf",
                                                 .emergency: "emergency.gguf", .knowledge: "knowledge.gguf",
                                                 .vision: "vision.gguf"],
                describerModel: String = "Qwen3.5-0.8B-Q8_0.gguf",
                describerProjector: String = "mmproj-Qwen3.5-0.8B.gguf") {
        self.baseModel = baseModel; self.adapters = adapters
        self.describerModel = describerModel; self.describerProjector = describerProjector
    }
}

/// The low-level engine: llama.cpp on the phone (`LlamaBackend`, Agent 1), or a fake in tests.
/// Calls are serialised by `ModelManager`, so a backend never sees two at once.
public protocol InferenceBackend: Sendable {
    func loadBase(at url: URL) async throws
    /// `nil` = no adapter (plain base model).
    func setAdapter(at url: URL?) async throws
    func complete(_ request: GenerationRequest) async throws -> String
    func unloadAll() async
}

/// Keeps one base model in memory and switches the LoRA adapter per request. This is the `LanguageModel` the
/// orchestrator talks to on the phone.
public actor ModelManager: LanguageModel {
    private let backend: InferenceBackend
    private let catalog: ModelCatalog
    private let modelsDirectory: URL
    private let fileExists: @Sendable (URL) -> Bool
    private var baseLoaded = false
    private var activeAdapter: URL?? = .none  // .none = never set; .some(nil) = base only
    /// Requests run strictly one after another. An actor alone is not enough: while one request awaits the
    /// backend, another could enter and switch the adapter under it.
    private var tail: Task<Void, Never>?

    public init(backend: InferenceBackend, catalog: ModelCatalog = ModelCatalog(), modelsDirectory: URL,
                fileExists: @escaping @Sendable (URL) -> Bool = { FileManager.default.fileExists(atPath: $0.path) }) {
        self.backend = backend; self.catalog = catalog
        self.modelsDirectory = modelsDirectory; self.fileExists = fileExists
    }

    /// The adapter file for a role, or nil when it is not delivered yet (then the base model runs).
    public func adapterURL(for role: ModelRole) -> URL? {
        guard let name = catalog.adapters[role] else { return nil }
        let url = modelsDirectory.appending(path: name)
        return fileExists(url) ? url : nil
    }

    /// Which roles currently run a trained adapter (for the debug screen and the pitch).
    public func trainedRoles() -> [ModelRole] {
        ModelRole.allCases.filter { adapterURL(for: $0) != nil }
    }

    public func generate(_ request: GenerationRequest) async throws -> String {
        let previous = tail
        let job = Task { () async throws -> String in
            await previous?.value
            return try await self.run(request)
        }
        tail = Task { _ = try? await job.value }
        return try await job.value
    }

    private func run(_ request: GenerationRequest) async throws -> String {
        guard request.role != .visionDescriber else {
            throw InferenceError.notImplemented("the describer runs through SummitVision, not the text model")
        }
        try await ensureBase()
        let adapter = adapterURL(for: request.role)
        if activeAdapter != .some(adapter) {
            try await backend.setAdapter(at: adapter)
            activeAdapter = .some(adapter)
        }
        return try await backend.complete(request)
    }

    public func unload() async {
        await backend.unloadAll()
        baseLoaded = false
        activeAdapter = .none
    }

    private func ensureBase() async throws {
        guard !baseLoaded else { return }
        let url = modelsDirectory.appending(path: catalog.baseModel)
        guard fileExists(url) else { throw InferenceError.modelFileMissing(url.lastPathComponent) }
        try await backend.loadBase(at: url)
        baseLoaded = true
    }
}
