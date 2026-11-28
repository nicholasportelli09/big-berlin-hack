import Foundation
import SummitContract

/// Runs one specialist: renders its prompt with only its tools, generates, parses, and checks every call against
/// the schema and the specialist's allowed tools and call count. The model's output never reaches a tool unchecked.
public struct SpecialistRunner: Sendable {
    public let model: LanguageModel
    public let schema: ToolSchema
    /// The fixed sentence a specialist may answer instead of a call (`specialists.json` -> none.reply).
    public let fixedReply: String?

    public init(model: LanguageModel, schema: ToolSchema, fixedReply: String? = Wording.cannotHelp) {
        self.model = model
        self.schema = schema
        self.fixedReply = fixedReply
    }

    public enum Outcome: Sendable, Equatable {
        /// Checked calls, in the order the model wrote them.
        case calls([ToolCall])
        /// No call: the model gave the fixed reply (or other text, which the orchestrator does not speak).
        case reply(String)
        /// The output broke the format or the schema.
        case invalid(reason: String)
    }

    public struct Result: Sendable, Equatable {
        public let outcome: Outcome
        public let raw: String
        public let metrics: GenerationMetrics?
    }

    public func run(_ spec: SpecialistSpec, systemPrompt: String, input: String) async throws -> Result {
        let prompt = PromptBuilder.render(system: systemPrompt, user: input,
                                          tools: try schema.definitions(for: spec.tools))
        let constraint = OutputConstraint.toolCalls(try schema.tools(named: spec.tools), maxCalls: spec.maxCalls,
                                                    orReply: fixedReply)
        let result = try await model.generate(GenerationRequest(role: spec.role, prompt: prompt,
                                                                constraint: constraint))
        return Result(outcome: check(result.text, spec: spec), raw: result.text, metrics: result.metrics)
    }

    public func check(_ raw: String, spec: SpecialistSpec) -> Outcome {
        let parsed: ToolCallParser.Output
        do { parsed = try ToolCallParser.parse(raw) } catch { return .invalid(reason: "unparseable: \(error)") }
        if parsed.calls.isEmpty { return .reply(parsed.text) }
        if parsed.calls.count > spec.maxCalls {
            return .invalid(reason: "\(parsed.calls.count) calls, \(spec.role.rawValue) allows \(spec.maxCalls)")
        }
        var calls: [ToolCall] = []
        for raw in parsed.calls {
            guard spec.tools.contains(raw.name) else {
                return .invalid(reason: SchemaError.toolNotAllowed(tool: raw.name, specialist: spec.role.rawValue)
                    .description)
            }
            do {
                calls.append(try schema.typedCall(name: raw.name,
                                                  rawArguments: raw.arguments.map { ($0.key, $0.text) }))
            } catch {
                return .invalid(reason: "\(error)")
            }
        }
        return .calls(calls)
    }
}
