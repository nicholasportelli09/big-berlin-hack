import Foundation

/// The tool list from `shared/tools.json` (the single source of truth, shared with the model lane).
/// Used to render the tools into the prompt, to turn the model's raw parameter text into typed arguments, and to
/// reject any call that does not match the schema before it reaches a tool.
public struct ToolSchema: Sendable {
    public struct Tool: Sendable, Equatable {
        public let name: String
        /// The full `{"type": "function", "function": {...}}` entry, key order kept, for the prompt.
        public let definition: JSONValue
        public let parameters: [String: Parameter]
        public let parameterOrder: [String]
        public let required: [String]
    }

    public struct Parameter: Sendable, Equatable {
        public enum Kind: String, Sendable { case string, integer, number, boolean, array, object }
        public let kind: Kind
        public let allowed: [JSONValue]?
    }

    public let tools: [Tool]

    public init(json: JSONValue) throws {
        guard let entries = json.arrayValue else { throw SchemaError.malformed("tools.json is not an array") }
        tools = try entries.map(Self.tool(from:))
    }

    public init(contentsOf url: URL) throws {
        try self.init(json: JSONValue.parse(contentsOf: url))
    }

    public func tool(named name: String) -> Tool? { tools.first { $0.name == name } }

    /// The tools with these names, in this order (unknown names throw).
    public func tools(named names: [String]) throws -> [Tool] {
        try names.map { name in
            guard let tool = tool(named: name) else { throw SchemaError.unknownTool(name) }
            return tool
        }
    }

    /// The schema entries for these tools, in the order given (the order `shared/specialists.json` lists them).
    public func definitions(for names: [String]) throws -> [JSONValue] {
        try names.map { name in
            guard let tool = tool(named: name) else { throw SchemaError.unknownTool(name) }
            return tool.definition
        }
    }

    private static func tool(from entry: JSONValue) throws -> Tool {
        guard let function = entry["function"], let name = function["name"]?.stringValue else {
            throw SchemaError.malformed("tool entry without function.name")
        }
        let params = function["parameters"]
        var parameters: [String: Parameter] = [:]
        var order: [String] = []
        for member in params?["properties"]?.objectValue ?? [] {
            let raw = member.value["type"]?.stringValue ?? "string"
            guard let kind = Parameter.Kind(rawValue: raw) else {
                throw SchemaError.malformed("\(name).\(member.key): unsupported type \(raw)")
            }
            parameters[member.key] = Parameter(kind: kind, allowed: member.value["enum"]?.arrayValue)
            order.append(member.key)
        }
        let required = params?["required"]?.arrayValue?.compactMap(\.stringValue) ?? []
        return Tool(name: name, definition: entry, parameters: parameters, parameterOrder: order, required: required)
    }
}

public enum SchemaError: Error, Equatable, CustomStringConvertible {
    case malformed(String)
    case unknownTool(String)
    case toolNotAllowed(tool: String, specialist: String)
    case unknownArgument(tool: String, argument: String)
    case missingArgument(tool: String, argument: String)
    case wrongType(tool: String, argument: String, expected: String, got: String)
    case notInEnum(tool: String, argument: String, value: String)

    public var description: String {
        switch self {
        case .malformed(let m): return "malformed schema: \(m)"
        case .unknownTool(let t): return "unknown tool \(t)"
        case .toolNotAllowed(let t, let s): return "\(s) may not call \(t)"
        case .unknownArgument(let t, let a): return "\(t) has no argument \(a)"
        case .missingArgument(let t, let a): return "\(t) needs \(a)"
        case .wrongType(let t, let a, let e, let g): return "\(t).\(a) must be \(e), got \(g)"
        case .notInEnum(let t, let a, let v): return "\(t).\(a) = \(v) is not an allowed value"
        }
    }
}

// MARK: - Turning model output into checked calls

extension ToolSchema {
    /// Qwen3.5 writes each parameter as plain text (`<parameter=visible>\ntrue\n</parameter>`). This converts that
    /// text to the schema's type, then checks the whole call. Throws on anything that does not match.
    public func typedCall(name: String, rawArguments: [(key: String, text: String)]) throws -> ToolCall {
        guard let tool = tool(named: name) else { throw SchemaError.unknownTool(name) }
        let members = try rawArguments.map { arg -> JSONMember in
            guard let param = tool.parameters[arg.key] else {
                throw SchemaError.unknownArgument(tool: name, argument: arg.key)
            }
            return JSONMember(arg.key, try Self.convert(arg.text, to: param, tool: name, argument: arg.key))
        }
        let call = ToolCall(name: name, arguments: members)
        try validate(call)
        return call
    }

    /// Checks a call that already has typed arguments (for example from JSON output).
    public func validate(_ call: ToolCall) throws {
        guard let tool = tool(named: call.name) else { throw SchemaError.unknownTool(call.name) }
        var seen = Set<String>()
        for member in call.arguments {
            guard let param = tool.parameters[member.key] else {
                throw SchemaError.unknownArgument(tool: call.name, argument: member.key)
            }
            guard seen.insert(member.key).inserted else {
                throw SchemaError.malformed("\(call.name).\(member.key) given twice")
            }
            try Self.check(member.value, against: param, tool: call.name, argument: member.key)
        }
        for name in tool.required where !seen.contains(name) {
            throw SchemaError.missingArgument(tool: call.name, argument: name)
        }
    }

    private static func convert(_ text: String, to param: Parameter, tool: String, argument: String) throws -> JSONValue {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        func wrong() -> SchemaError {
            .wrongType(tool: tool, argument: argument, expected: param.kind.rawValue, got: t)
        }
        switch param.kind {
        case .string:
            // A model may quote a string value; the schema never has values that start and end with quotes.
            if t.count >= 2, t.hasPrefix("\""), t.hasSuffix("\""), case .string(let s)? = try? JSONValue.parse(t) {
                return .string(s)
            }
            return .string(t)
        case .integer:
            guard let i = Int(t) else { throw wrong() }
            return .int(i)
        case .number:
            if let i = Int(t) { return .int(i) }
            guard let d = Double(t) else { throw wrong() }
            return .double(d)
        case .boolean:
            switch t.lowercased() {
            case "true": return .bool(true)
            case "false": return .bool(false)
            default: throw wrong()
            }
        case .array, .object:
            guard let v = try? JSONValue.parse(t) else { throw wrong() }
            return v
        }
    }

    private static func check(_ value: JSONValue, against param: Parameter, tool: String, argument: String) throws {
        let ok: Bool
        switch (param.kind, value) {
        case (.string, .string), (.integer, .int), (.number, .int), (.number, .double),
             (.boolean, .bool), (.array, .array), (.object, .object): ok = true
        default: ok = false
        }
        guard ok else {
            throw SchemaError.wrongType(tool: tool, argument: argument, expected: param.kind.rawValue,
                                        got: value.pythonStyleJSON())
        }
        if let allowed = param.allowed, !allowed.contains(value) {
            throw SchemaError.notInEnum(tool: tool, argument: argument, value: value.pythonStyleJSON())
        }
    }
}
