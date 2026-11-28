import Foundation
import SummitContract

/// Turns an `OutputConstraint` into a GBNF grammar (llama.cpp's constrained decoding), so the model can only
/// write a valid label list, valid Qwen3.5 tool calls with enum values from `shared/tools.json`, or JSON.
///
/// The tool-call shape is the one the model's chat template renders (and the adapters were trained on):
///
///     <tool_call>\n<function=NAME>\n<parameter=KEY>\nVALUE\n</parameter>\n...</function>\n</tool_call>
///
/// with `\n` before each further call. Parameters may come in any order and the grammar does not count required
/// ones: `ToolSchema.validate` still checks every call after decoding. Booleans are accepted as `true`/`True`
/// (Jinja's `string` filter writes Python's `True`).
public enum GrammarBuilder {
    public static func gbnf(for constraint: OutputConstraint) throws -> String {
        switch constraint {
        case .labels(let labels, let maxCount):
            guard !labels.isEmpty, maxCount >= 1 else { throw EngineError.badConstraint("no labels") }
            let label = labels.map(literal).joined(separator: " | ")
            return "root ::= label" + String(repeating: " (\" \" label)?", count: maxCount - 1) + "\nlabel ::= \(label)\n"
        case .toolCalls(let tools, let maxCalls, let reply):
            return try toolCalls(tools, maxCalls: maxCalls, reply: reply)
        case .json(let schema):
            var rules: [String] = []
            let root = try jsonRule(schema, name: "root-value", rules: &rules)
            return (["root ::= \(root)"] + rules + jsonBasics).joined(separator: "\n") + "\n"
        }
    }

    // MARK: - Tool calls

    static func toolCalls(_ tools: [ToolSchema.Tool], maxCalls: Int, reply: String?) throws -> String {
        guard !tools.isEmpty, maxCalls >= 1 else { throw EngineError.badConstraint("no tools") }
        var rules: [String] = []
        let calls = "call" + String(repeating: " (\"\\n\" call)?", count: maxCalls - 1)
        rules.append("root ::= " + ([calls] + (reply.map { [literal($0)] } ?? [])).joined(separator: " | "))
        rules.append("call ::= " + tools.map { "call-\(ruleName($0.name))" }.joined(separator: " | "))
        for tool in tools {
            let t = ruleName(tool.name)
            let params = tool.parameterOrder.map { "param-\(t)-\(ruleName($0))" }
            let body = params.isEmpty ? "" : " (" + params.joined(separator: " | ") + ")*"
            rules.append("call-\(t) ::= \(literal("<tool_call>\n<function=\(tool.name)>\n"))\(body) "
                         + literal("</function>\n</tool_call>"))
            for key in tool.parameterOrder {
                guard let param = tool.parameters[key] else { continue }
                rules.append("param-\(t)-\(ruleName(key)) ::= \(literal("<parameter=\(key)>\n")) "
                             + "\(valueRule(param)) \(literal("\n</parameter>\n"))")
            }
        }
        return (rules + ["text ::= [^<\\n]+", "int ::= \"-\"? [0-9]+",
                         "number ::= \"-\"? [0-9]+ (\".\" [0-9]+)?"]).joined(separator: "\n") + "\n"
    }

    static func valueRule(_ p: ToolSchema.Parameter) -> String {
        if let allowed = p.allowed, !allowed.isEmpty {
            return "(" + allowed.map { v -> String in
                switch v {
                case .string(let s): return literal(s)
                default: return literal(v.pythonStyleJSON())
                }
            }.joined(separator: " | ") + ")"
        }
        switch p.kind {
        case .boolean: return "(\"true\" | \"false\" | \"True\" | \"False\")"
        case .integer: return "int"
        case .number: return "number"
        case .string, .array, .object: return "text"
        }
    }

    // MARK: - JSON (small JSON Schema subset)

    static func jsonRule(_ schema: JSONValue, name: String, rules: inout [String]) throws -> String {
        if let allowed = schema["enum"]?.arrayValue {
            return "(" + allowed.map { literal($0.pythonStyleJSON()) }.joined(separator: " | ") + ")"
        }
        switch schema["type"]?.stringValue ?? "object" {
        case "string": return "string"
        case "integer": return "int"
        case "number": return "number"
        case "boolean": return "(\"true\" | \"false\")"
        case "array":
            let item = try jsonRule(schema["items"] ?? .object([]), name: name + "-item", rules: &rules)
            rules.append("\(name) ::= \"[\" ws (\(item) (ws \",\" ws \(item))*)? ws \"]\"")
            return name
        case "object":
            let props = schema["properties"]?.objectValue ?? []
            let required = Set(schema["required"]?.arrayValue?.compactMap(\.stringValue) ?? props.map(\.key))
            // Required properties first (in schema order), then the optional ones, each optional one carrying
            // its own leading comma, so leaving any of them out never leaves a stray comma.
            let ordered = props.filter { required.contains($0.key) } + props.filter { !required.contains($0.key) }
            var pairs: [String] = []
            for member in ordered {
                let value = try jsonRule(member.value, name: "\(name)-\(ruleName(member.key))", rules: &rules)
                pairs.append("\(literal("\"\(member.key)\"")) ws \":\" ws \(value) ws")
            }
            let requiredCount = ordered.filter { required.contains($0.key) }.count
            var parts: [String] = []
            if requiredCount > 0 {
                parts.append(pairs[0])
                for i in 1..<pairs.count { parts.append(i < requiredCount ? "\",\" ws \(pairs[i])" : "(\",\" ws \(pairs[i]))?") }
            } else if !pairs.isEmpty {
                // All optional: whichever comes first has no comma.
                let starts = pairs.indices.map { k in
                    ([pairs[k]] + pairs[(k + 1)...].map { "(\",\" ws \($0))?" }).joined(separator: " ")
                }
                parts.append("(" + starts.joined(separator: " | ") + ")?")
            }
            rules.append("\(name) ::= \"{\" ws \(parts.joined(separator: " ")) \"}\"")
            return name
        default:
            throw EngineError.badConstraint("JSON type \(schema["type"]?.stringValue ?? "?")")
        }
    }

    static let jsonBasics = [
        "string ::= \"\\\"\" [^\"\\\\\\n]* \"\\\"\"",
        "int ::= \"-\"? [0-9]+",
        "number ::= \"-\"? [0-9]+ (\".\" [0-9]+)?",
        "ws ::= [ \\t\\n]*",
    ]

    // MARK: - Text

    /// A GBNF string literal (quotes, backslashes and newlines escaped).
    static func literal(_ s: String) -> String {
        var out = "\""
        for c in s.unicodeScalars {
            switch c {
            case "\"": out += "\\\""
            case "\\": out += "\\\\"
            case "\n": out += "\\n"
            case "\t": out += "\\t"
            case "\r": out += "\\r"
            default: out.unicodeScalars.append(c)
            }
        }
        return out + "\""
    }

    /// GBNF rule names: letters, digits and dashes.
    static func ruleName(_ s: String) -> String {
        String(s.unicodeScalars.map { CharacterSet.alphanumerics.contains($0) && $0.isASCII ? Character($0) : "-" })
    }
}
