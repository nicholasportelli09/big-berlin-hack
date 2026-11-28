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
    public static func makeEngine(_ kind: EngineKind, llama: LlamaSettings = LlamaSettings(),
                                  keepSnapshotsOnUnload: Bool = false) -> InferenceEngine {
        switch kind {
        case .llamaCpp: return LlamaEngine(settings: llama)
        case .mlx: return MLXEngine(keepSnapshotsOnUnload: keepSnapshotsOnUnload)
        }
    }

    public static func makeManager(config: ModelConfig, modelsDirectory: URL, engine: EngineKind? = nil,
                                   environment: [String: String] = ProcessInfo.processInfo.environment,
                                   llama: LlamaSettings = LlamaSettings()) throws -> ModelManager {
        try config.validate()
        let kind = engine ?? config.selectedEngine(environment: environment)
        let store = ModelStore(directory: modelsDirectory, config: config)
        // With the describer swapped in for photos, the text model is unloaded and reloaded around each one.
        let swap = (try? config.models(for: kind).vision?.swapWithText) == true
        return ModelManager(engineKind: kind, config: config, store: store,
                            makeEngine: { makeEngine(kind, llama: llama, keepSnapshotsOnUnload: swap) })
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
