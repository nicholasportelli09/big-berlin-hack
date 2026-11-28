import Foundation
import SummitContract

/// Runs the router model and turns its answer into the specialists to run, in order (CONTRACT section 1).
public struct TaskRouter: Sendable {
    public let model: LanguageModel
    public let systemPrompt: String

    public init(model: LanguageModel, systemPrompt: String) {
        self.model = model
        self.systemPrompt = systemPrompt
    }

    public struct Decision: Sendable, Equatable {
        public let labels: [RouteLabel]
        public let raw: String
    }

    public func route(_ transcript: String) async throws -> Decision {
        let prompt = PromptBuilder.render(system: systemPrompt, user: transcript)
        let raw = try await model.generate(GenerationRequest(role: .router, prompt: prompt, maxTokens: 8))
        return Decision(labels: Self.labels(from: raw), raw: raw)
    }

    /// Rules: one label or two in the order said; an emergency is always alone; `none` only when nothing else
    /// was named; anything unreadable is `none`.
    public static func labels(from raw: String) -> [RouteLabel] {
        let text = ToolCallParser.stripThinking(raw).lowercased()
        let words = text.split { !$0.isLetter && $0 != "_" }.map(String.init)
        var labels: [RouteLabel] = []
        for word in words {
            guard let label = RouteLabel(rawValue: word), !labels.contains(label) else { continue }
            labels.append(label)
        }
        if labels.contains(.emergency) { return [.emergency] }
        let real = labels.filter { $0 != .none }
        if real.isEmpty { return [.none] }
        return Array(real.prefix(2))
    }
}
