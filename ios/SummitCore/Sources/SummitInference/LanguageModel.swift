import Foundation
import SummitContract

/// One text generation for one model role. `ModelManager` turns it into an `EngineRequest` for whichever engine
/// is configured; `ScriptedModel` answers it in tests.
public struct GenerationRequest: Sendable, Equatable {
    public let role: ModelRole
    public let prompt: String
    public let maxTokens: Int
    public let stop: [String]
    public let constraint: OutputConstraint?

    public init(role: ModelRole, prompt: String, maxTokens: Int = 160, stop: [String] = [],
                constraint: OutputConstraint? = nil) {
        self.role = role; self.prompt = prompt; self.maxTokens = maxTokens; self.stop = stop
        self.constraint = constraint
    }
}

public struct GenerationResult: Sendable, Equatable {
    public let text: String
    /// nil for fakes.
    public let metrics: GenerationMetrics?

    public init(text: String, metrics: GenerationMetrics? = nil) {
        self.text = text
        self.metrics = metrics
    }
}

/// What the router and specialists talk to. Implemented by `ModelManager` (either engine) and `ScriptedModel`.
public protocol LanguageModel: Sendable {
    func generate(_ request: GenerationRequest) async throws -> GenerationResult
}
