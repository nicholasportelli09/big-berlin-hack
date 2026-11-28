import Foundation

/// Reads Qwen3.5 tool calls the way llama-server b12359 does (common/parsers/qwen3-coder.cpp): any text before
/// the first `<tool_call>` is the model's optional reasoning, the calls are `<function=…>` blocks with
/// `<parameter=…>` values, and nothing after the last call counts. Only the app-facing `parse` validates.
enum ToolCallParser {
    /// Validated calls for the app: known tools of the role, schema types and enums, the call limit, and the
    /// contract's cross-field rules. The fixed sentence means no call for the controller and knowledge.
    static func parse(_ output: String, role: String, contract: SummitContract) throws -> [ToolCall] {
        let text = output.trimmingCharacters(in: .whitespacesAndNewlines)
        if text == SummitContract.noneReply && (role == "controller" || role == "knowledge") { return [] }
        let allowed = try contract.allowedTools(for: role)
        guard let calls = extract(text, tools: allowed.definitions), !calls.isEmpty, calls.count <= allowed.limit,
              calls.allSatisfy({ validate($0, tools: allowed.definitions) })
        else { throw SummitEngineError.invalidToolReply(role) }
        return calls
    }

    /// Every call the model wrote, unvalidated, like llama-server's tool_calls: nil when there is no call.
    /// Values are typed by the role's schema where it names the parameter (booleans and numbers).
    static func extract(_ output: String, tools: [String: ToolDefinition]) -> [ToolCall]? {
        guard let start = output.range(of: "<tool_call>") else { return nil }
        var text = Substring(output[start.lowerBound...])
        var calls: [ToolCall] = []
        while let block = text.prefixMatch(of: #/<tool_call>\s*<function=([A-Za-z0-9_.-]+)>\s*([\s\S]*?)\s*</function>\s*</tool_call>/#) {
            let name = String(block.1)
            guard let arguments = arguments(String(block.2), properties: tools[name]?.function.parameters.properties)
            else { return calls.isEmpty ? nil : calls }
            calls.append(ToolCall(name: name, arguments: arguments))
            text = text[block.range.upperBound...].drop { $0.isWhitespace }
        }
        return calls.isEmpty ? nil : calls
    }

    private static func validate(_ call: ToolCall, tools: [String: ToolDefinition]) -> Bool {
        guard let parameters = tools[call.name]?.function.parameters,
              parameters.required.allSatisfy({ call.arguments[$0] != nil }),
              call.arguments.allSatisfy({ parameters.properties[$0.key]?.accepts($0.value) == true })
        else { return false }

        if call.name == "create_emergency_report" {
            let casualties = count(call.arguments["casualties"])
            let groupSize = count(call.arguments["group_size"])
            if let casualties, casualties < 0 { return false }
            if let groupSize, groupSize < 1 { return false }
        }
        if call.name == "assess_hazards" {
            let reportsNone = call.arguments["hazard"] == .string("none")
            guard reportsNone == (call.arguments["level"] == .string("none_seen")) else { return false }
            if call.arguments["reroute_to"] != nil {
                return call.arguments["action"] == .string("go_around")
                    || call.arguments["action"] == .string("turn_back")
            }
        }
        return true
    }

    private static func count(_ value: JSONValue?) -> Int? {
        guard case .number(let number) = value else { return nil }
        return Int(exactly: number)
    }

    /// The `<parameter=name>value</parameter>` list of one call. A repeated parameter makes the call unreadable.
    private static func arguments(
        _ body: String, properties: [String: ToolDefinition.Property]?
    ) -> [String: JSONValue]? {
        var text = Substring(body)
        var arguments: [String: JSONValue] = [:]
        while !text.isEmpty {
            guard let field = text.prefixMatch(of: #/<parameter=([A-Za-z0-9_.-]+)>\s*([\s\S]*?)\s*</parameter>/#)
            else { return nil }
            let key = String(field.1)
            let raw = String(field.2)
            guard arguments[key] == nil else { return nil }
            arguments[key] = properties?[key]?.decodeParameter(raw) ?? .string(raw)
            text = text[field.range.upperBound...].drop { $0.isWhitespace }
        }
        return arguments
    }
}
