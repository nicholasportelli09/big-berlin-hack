import Foundation
import SummitContract

/// The one object the router, the specialists and the app talk to, whichever engine is configured.
///
/// - Text roles (router, controller, emergency, knowledge, vision interpreter) share one base model; each role's
///   LoRA adapter is switched in per request, or a role runs its own merged model if the config says so.
///   A role whose adapter is not on the device yet runs the plain base model.
/// - The vision describer runs in a second engine instance, loaded when a photo comes and unloadable after.
/// - Requests run strictly one at a time.
public actor ModelManager: LanguageModel {
    public nonisolated let engineKind: EngineKind
    private let config: ModelConfig
    private let store: ModelStore
    private let makeEngine: @Sendable () throws -> InferenceEngine

    private var textEngine: InferenceEngine?
    private var visionEngine: InferenceEngine?
    private var loadedText: String?          // artifact id of the loaded text model
    private var activeAdapter: URL??          // .none = never set
    private var loadedVision = false
    private var tail: Task<Void, Never>?
    public private(set) var loads: [LoadReport] = []
    public private(set) var history: [RoleMetrics] = []

    public struct RoleMetrics: Sendable, Equatable {
        public let role: ModelRole
        public let model: String
        public let adapter: String?
        public let metrics: GenerationMetrics
    }

    /// - Parameter makeEngine: builds a fresh engine of `engineKind` (called once for text, once for vision).
    public init(engineKind: EngineKind, config: ModelConfig, store: ModelStore,
                makeEngine: @escaping @Sendable () throws -> InferenceEngine) {
        self.engineKind = engineKind; self.config = config; self.store = store; self.makeEngine = makeEngine
    }

    // MARK: - What each role runs

    public struct Plan: Sendable, Equatable {
        public let modelID: String
        public let files: ModelFiles
        public let adapter: URL?
    }

    public func plan(for role: ModelRole) throws -> Plan {
        let models = try config.models(for: engineKind)
        let roleModel = models.roles[role.rawValue]
        let modelID = roleModel?.model ?? models.textBase
        guard try store.status(of: modelID) == .present else { throw StoreError.missing(modelID) }
        var adapter: URL?
        if roleModel?.model == nil, let adapterID = roleModel?.adapter, try store.status(of: adapterID) == .present {
            adapter = try store.url(of: adapterID)
        }
        return Plan(modelID: modelID, files: ModelFiles(model: try store.url(of: modelID)), adapter: adapter)
    }

    /// Roles that currently run a trained adapter or their own model (debug screen, pitch).
    public func trainedRoles() -> [ModelRole] {
        ModelRole.allCases.filter { role in
            guard let plan = try? plan(for: role) else { return false }
            return plan.adapter != nil || plan.modelID != (try? config.models(for: engineKind).textBase)
        }
    }

    // MARK: - Text

    public func generate(_ request: GenerationRequest) async throws -> GenerationResult {
        try await serialised { try await self.runText(request) }
    }

    private func runText(_ request: GenerationRequest) async throws -> GenerationResult {
        guard request.role != .visionDescriber else {
            throw EngineError.unsupported("the describer takes an image; use describe(image:instruction:)")
        }
        let plan = try plan(for: request.role)
        let engine = try textEngineInstance()
        if loadedText != plan.modelID {
            // Engines free the old model before loading; on failure nothing is loaded, so say so.
            loadedText = nil
            activeAdapter = .none
            loads.append(try await engine.load(plan.files))
            loadedText = plan.modelID
        }
        if activeAdapter != .some(plan.adapter) {
            // Unknown until the switch succeeds, so a failed switch is retried instead of trusted.
            activeAdapter = .none
            try await engine.setAdapter(plan.adapter)
            activeAdapter = .some(plan.adapter)
        }
        let output = try await engine.generate(EngineRequest(input: .rendered(request.prompt),
                                                             maxTokens: request.maxTokens, stop: request.stop,
                                                             constraint: request.constraint))
        record(RoleMetrics(role: request.role, model: plan.modelID, adapter: plan.adapter?.lastPathComponent,
                           metrics: output.metrics))
        return GenerationResult(text: output.text, metrics: output.metrics)
    }

    // MARK: - Vision

    /// Runs the vision describer on a photo. Loads it on first use and keeps it loaded until `unloadVision()`
    /// (call that when the camera screen closes; on MLX the describer counts fully against the app's memory).
    public func describe(image: Data, instruction: String, maxTokens: Int = 120) async throws -> GenerationResult {
        try await serialised { try await self.runVision(image: image, instruction: instruction, maxTokens: maxTokens) }
    }

    private func runVision(image: Data, instruction: String, maxTokens: Int) async throws -> GenerationResult {
        let (engine, vision) = try await loadedVisionEngine()
        let output = try await engine.generate(EngineRequest(
            input: .vision(system: nil, user: instruction, image: image), maxTokens: maxTokens))
        record(RoleMetrics(role: .visionDescriber, model: vision.model, adapter: nil, metrics: output.metrics))
        return GenerationResult(text: output.text, metrics: output.metrics)
    }

    /// The yes/no photo check on the vision model (`YesNoPhotoCheck`), loaded and kept like `describe`'s.
    public func answerYesNo(_ request: YesNoRequest) async throws -> YesNoOutput {
        try await serialised { try await self.loadedVisionEngine().engine.answerYesNo(request) }
    }

    /// How the camera turns a photo into the interpreter's photo line (`summit-models.json` ->
    /// `engines.<engine>.vision.photo_check`, or `SUMMIT_PHOTO_CHECK`).
    public nonisolated func photoCheck(environment: [String: String] = ProcessInfo.processInfo.environment)
        -> PhotoCheck {
        config.photoCheck(for: engineKind, environment: environment)
    }

    /// The vision engine with the describer model loaded (loads it on first use).
    private func loadedVisionEngine() async throws -> (engine: InferenceEngine, vision: ModelConfig.VisionModel) {
        guard let vision = try config.models(for: engineKind).vision else {
            throw EngineError.unsupported("no vision model configured for \(engineKind.rawValue)")
        }
        let engine = try visionEngineInstance()
        guard engine.capabilities.vision else { throw EngineError.unsupported("vision on \(engineKind.rawValue)") }
        if !loadedVision {
            try Task.checkCancellation()
            for id in [vision.model] + [vision.projector].compactMap({ $0 }) {
                guard try store.status(of: id) == .present else { throw StoreError.missing(id) }
            }
            let files = ModelFiles(model: try store.url(of: vision.model),
                                   projector: try vision.projector.map { try store.url(of: $0) }, vision: true)
            loads.append(try await engine.load(files))
            loadedVision = true
        }
        return (engine, vision)
    }

    /// Loads the describer (and its projector) now, so the first photo does not wait for it: the app calls this
    /// when the camera screen opens, while the user frames the shot. Same memory as the first photo's own load,
    /// only earlier; `unloadVision()` frees it as before. Failures are left to the photo itself to report.
    public func loadVision() async {
        _ = try? await serialised { _ = try await self.loadedVisionEngine() }
    }

    // MARK: - Unloading and status

    public func unloadVision() async {
        _ = try? await serialised { await self.doUnloadVision() }
    }

    public func unloadAll() async {
        _ = try? await serialised { await self.doUnloadAll() }
    }

    private func doUnloadVision() async {
        await visionEngine?.unload()
        loadedVision = false
    }

    private func doUnloadAll() async {
        await textEngine?.unload()
        await visionEngine?.unload()
        loadedText = nil
        activeAdapter = .none
        loadedVision = false
    }

    public struct Status: Sendable, Equatable {
        public let engine: EngineKind
        public let loadedText: String?
        public let activeAdapter: String?
        public let visionLoaded: Bool
        public let memory: MemorySnapshot
    }

    public func status() async -> Status {
        let textMemory = await textEngine?.memory()
        let visionMemory = await visionEngine?.memory()
        let process = MemorySnapshot.process()
        // MLX reports process-wide counters from every engine instance: take one, do not add them twice.
        let shared = engineKind == .mlx
        let engineBytes = shared ? max(textMemory?.engineBytes ?? 0, visionMemory?.engineBytes ?? 0)
            : (textMemory?.engineBytes ?? 0) + (visionMemory?.engineBytes ?? 0)
        let enginePeak = shared ? max(textMemory?.enginePeakBytes ?? 0, visionMemory?.enginePeakBytes ?? 0)
            : (textMemory?.enginePeakBytes ?? 0) + (visionMemory?.enginePeakBytes ?? 0)
        return Status(engine: engineKind, loadedText: loadedText,
                      activeAdapter: (activeAdapter ?? nil)?.lastPathComponent, visionLoaded: loadedVision,
                      memory: MemorySnapshot(engineBytes: engineBytes, enginePeakBytes: enginePeak,
                                             processFootprint: process.processFootprint,
                                             processPeakFootprint: process.processPeakFootprint))
    }

    // MARK: - Helpers

    private func textEngineInstance() throws -> InferenceEngine {
        if let textEngine { return textEngine }
        let engine = try makeEngine()
        textEngine = engine
        return engine
    }

    private func visionEngineInstance() throws -> InferenceEngine {
        if let visionEngine { return visionEngine }
        let engine = try makeEngine()
        visionEngine = engine
        return engine
    }

    private func record(_ m: RoleMetrics) {
        history.append(m)
        if history.count > 200 { history.removeFirst(history.count - 200) }
    }

    /// One job at a time. An actor alone is not enough: while one job awaits the engine, another could enter and
    /// switch the adapter under it.
    private func serialised<T: Sendable>(_ job: @escaping @Sendable () async throws -> T) async throws -> T {
        let previous = tail
        let task = Task { () async throws -> T in
            await previous?.value
            try Task.checkCancellation()  // a request cancelled while queued never starts
            return try await job()
        }
        tail = Task { _ = try? await task.value }
        return try await withTaskCancellationHandler {
            try await task.value
        } onCancel: {
            task.cancel()
        }
    }
}
