import Foundation
import SummitContract

/// One text generation: a fully rendered prompt for one model role.
public struct GenerationRequest: Sendable, Equatable {
    public let role: ModelRole
    public let prompt: String
    public let maxTokens: Int
    public let stop: [String]
    /// Optional GBNF grammar that forces the output shape (labels, or valid tool calls). Built by the engine lane.
    public let grammar: String?

    public init(role: ModelRole, prompt: String, maxTokens: Int = 160, stop: [String] = [PromptBuilder.endOfTurn],
                grammar: String? = nil) {
        self.role = role; self.prompt = prompt; self.maxTokens = maxTokens; self.stop = stop; self.grammar = grammar
    }
}

/// Anything that can answer a `GenerationRequest`: the real llama.cpp model manager on the phone, or
/// `ScriptedModel` in tests and UI previews.
public protocol LanguageModel: Sendable {
    func generate(_ request: GenerationRequest) async throws -> String
}

public enum InferenceError: Error, Equatable, CustomStringConvertible {
    case notImplemented(String)
    case modelFileMissing(String)
    case loadFailed(String)
    case generationFailed(String)

    public var description: String {
        switch self {
        case .notImplemented(let what): return "not implemented yet: \(what)"
        case .modelFileMissing(let f): return "model file missing: \(f)"
        case .loadFailed(let m): return "model load failed: \(m)"
        case .generationFailed(let m): return "generation failed: \(m)"
        }
    }
}
