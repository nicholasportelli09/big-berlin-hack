import Foundation
import SummitContract

/// A fake model with canned answers, for tests and for the app team to build screens before llama.cpp runs.
/// Looks up `(role, transcript)`; anything not scripted answers `fallback` for that role.
public struct ScriptedModel: LanguageModel {
    public struct Key: Hashable, Sendable {
        public let role: ModelRole
        public let input: String
        public init(_ role: ModelRole, _ input: String) { self.role = role; self.input = input }
    }

    public let answers: [Key: String]
    public let fallback: [ModelRole: String]

    public init(answers: [Key: String], fallback: [ModelRole: String] = [.router: "none"]) {
        self.answers = answers
        self.fallback = fallback
    }

    public func generate(_ request: GenerationRequest) async throws -> String {
        let input = Self.userText(of: request.prompt)
        if let answer = answers[Key(request.role, input)] { return answer }
        if let answer = fallback[request.role] { return answer }
        return Wording.cannotHelp
    }

    /// The user turn inside a prompt from `PromptBuilder`.
    static func userText(of prompt: String) -> String {
        guard let start = prompt.range(of: "<|im_start|>user\n", options: .backwards),
              let end = prompt.range(of: PromptBuilder.endOfTurn, range: start.upperBound..<prompt.endIndex)
        else { return prompt }
        return String(prompt[start.upperBound..<end.lowerBound])
    }

    /// Helper for scripts: one call in Qwen3.5's format.
    public static func toolCall(_ name: String, _ args: [(String, String)] = []) -> String {
        var s = "<tool_call>\n<function=\(name)>\n"
        for (k, v) in args { s += "<parameter=\(k)>\n\(v)\n</parameter>\n" }
        return s + "</function>\n</tool_call>"
    }
}
