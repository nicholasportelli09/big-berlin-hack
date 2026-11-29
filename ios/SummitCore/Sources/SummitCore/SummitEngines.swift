import Foundation
import SummitInference
import SummitLlama
import SummitMLX
import SummitVision

/// Builds the configured inference engine. The app writes
///
///     let models = try SummitEngines.makeManager(configFile: bundle.url(forResource: "summit-models", ...)!,
///                                                modelsDirectory: appSupport.appending(path: "models"))
///     let router = TaskRouter(model: models, systemPrompt: ...)
///
/// and never names an engine. `summit-models.json` -> `engine`, or `SUMMIT_ENGINE=mlx|llama.cpp`, picks one.
public enum SummitEngines {
    public static func makeEngine(_ kind: EngineKind, llama: LlamaSettings = LlamaSettings()) -> InferenceEngine {
        switch kind {
        case .llamaCpp: return LlamaEngine(settings: llama)
        case .mlx: return MLXEngine()
        }
    }

    public static func makeManager(config: ModelConfig, modelsDirectory: URL, engine: EngineKind? = nil,
                                   environment: [String: String] = ProcessInfo.processInfo.environment,
                                   llama: LlamaSettings = LlamaSettings()) throws -> ModelManager {
        try config.validate()
        let kind = engine ?? config.selectedEngine(environment: environment)
        let store = ModelStore(directory: modelsDirectory, config: config)
        return ModelManager(engineKind: kind, config: config, store: store,
                            makeEngine: { makeEngine(kind, llama: llama) })
    }

    public static func makeManager(configFile: URL, modelsDirectory: URL, engine: EngineKind? = nil,
                                   environment: [String: String] = ProcessInfo.processInfo.environment)
        throws -> ModelManager {
        try makeManager(config: try ModelConfig.load(from: configFile), modelsDirectory: modelsDirectory,
                        engine: engine, environment: environment)
    }
}

/// The vision describer as the `ImageDescriber` the app's vision module expects, on whichever engine runs.
public struct ManagerDescriber: ImageDescriber {
    public let manager: ModelManager
    public let instruction: String

    /// - Parameter instruction: `shared/prompts/vision_describer.txt`.
    public init(manager: ModelManager, instruction: String) {
        self.manager = manager
        self.instruction = instruction
    }

    public func describe(_ image: Data) async throws -> String {
        try await manager.describe(image: image, instruction: instruction).text
    }
}

/// The yes/no photo check as the camera's describer (`photo_check: yesno_strict` or `yesno_default`): the vision
/// model answers the pack's 9 questions about the photo, the calibration picks one class, and that class's fixed
/// describer lines go to the vision interpreter. When the engine cannot answer (MLX, or the check failed), the
/// free describer (`fallback`) runs instead and the trace says so.
public struct YesNoDescriber: ImageDescriber {
    public let manager: ModelManager
    public let check: YesNoPhotoCheck
    /// The operating point in `calibration.json` ("strict" or "default").
    public let point: String
    public let fallback: ImageDescriber

    public init(manager: ModelManager, check: YesNoPhotoCheck, point: String, fallback: ImageDescriber) {
        self.manager = manager; self.check = check; self.point = point; self.fallback = fallback
    }

    public func describe(_ image: Data) async throws -> String {
        try await describeWithNote(image).text
    }

    public func describeWithNote(_ image: Data) async throws -> DescribedPhoto {
        let decision: YesNoPhotoCheck.Decision
        let output: YesNoOutput
        do {
            output = try await manager.answerYesNo(check.request(image: image))
            decision = try check.decide(answers: output.answers, point: point)
        } catch {
            if error is CancellationError || Task.isCancelled { throw error }
            let text = try await fallback.describe(image)
            return DescribedPhoto(text: text, note: "yes/no check failed (\(error)); the describer answered")
        }
        let timing = "image \(output.imageMilliseconds) ms (\(output.imageTokens) tokens), "
            + "questions \(output.questionMilliseconds.map(String.init).joined(separator: "/")) ms, "
            + "total \(output.totalMilliseconds) ms"
        return DescribedPhoto(text: check.description(of: decision.hazard),
                              note: "\(check.summary(decision)); \(timing)")
    }
}
