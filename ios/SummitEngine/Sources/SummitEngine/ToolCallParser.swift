import Foundation

enum ToolCallParser {
    static func parse(_ output: String, role: String, contract: SummitContract) throws -> [ToolCall] {
        let text = output.trimmingCharacters(in: .whitespacesAndNewlines)
        if text == SummitContract.noneReply && (role == "controller" || role == "knowledge") { return [] }
        let allowed = try contract.allowedTools(for: role)
        let calls: [ToolCall]?
        if text.hasPrefix("<tool_call>") {
            calls = taggedCalls(text, tools: allowed.definitions)
        } else {
            calls = jsonCalls(text)
        }
        guard let calls, !calls.isEmpty, calls.count <= allowed.limit,
              calls.allSatisfy({ validate($0, tools: allowed.definitions) })
        else { throw SummitEngineError.invalidToolReply(role) }
        return calls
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

    private static func taggedCalls(_ output: String, tools: [String: ToolDefinition]) -> [ToolCall]? {
        var text = output
        var calls: [ToolCall] = []
        while !text.isEmpty {
            guard let block = text.prefixMatch(of: #/<tool_call>\s*([\s\S]*?)\s*</tool_call>/#) else { return nil }
            if let function = block.1.wholeMatch(of: #/<function=([a-z_]+)>\s*([\s\S]*?)\s*</function>/#) {
                let name = String(function.1)
                guard let properties = tools[name]?.function.parameters.properties,
                      let arguments = taggedArguments(String(function.2), properties: properties)
                else { return nil }
                calls.append(ToolCall(name: name, arguments: arguments))
            } else {
                guard let json = jsonCalls(String(block.1)), json.count == 1 else { return nil }
                calls.append(contentsOf: json)
            }
            text = text.dropFirst(block.0.count).trimmingCharacters(in: .whitespacesAndNewlines)
        }
        return calls
    }

    private static func taggedArguments(
        _ body: String, properties: [String: ToolDefinition.Property]
    ) -> [String: JSONValue]? {
        var text = body
        var arguments: [String: JSONValue] = [:]
        while !text.isEmpty {
            guard let field = text.prefixMatch(of: #/<parameter=([a-z_]+)>\s*([\s\S]*?)\s*</parameter>/#)
            else { return nil }
            let key = String(field.1)
            guard arguments[key] == nil,
                  let value = properties[key]?.decodeParameter(String(field.2))
            else { return nil }
            arguments[key] = value
            text = text.dropFirst(field.0.count).trimmingCharacters(in: .whitespacesAndNewlines)
        }
        return arguments
    }

    private static func jsonCalls(_ text: String) -> [ToolCall]? {
        guard let value = try? JSONDecoder().decode(JSONValue.self, from: Data(text.utf8)) else { return nil }
        let values: [JSONValue]
        switch value {
        case .array(let list): values = list
        case .object(let wrapper) where wrapper["tool_calls"] != nil:
            guard case .array(let list) = wrapper["tool_calls"] else { return nil }
            values = list
        default: values = [value]
        }
        var calls: [ToolCall] = []
        for element in values {
            guard case .object(let envelope) = element else { return nil }
            let call: [String: JSONValue]
            if let wrapped = envelope["function"] {
                guard case .object(let function) = wrapped else { return nil }
                call = function
            } else {
                call = envelope
            }
            guard case .string(let name) = call["name"], var arguments = call["arguments"] else { return nil }
            if case .string(let raw) = arguments {
                guard let object = try? JSONDecoder().decode(JSONValue.self, from: Data(raw.utf8)) else { return nil }
                arguments = object
            }
            guard case .object(let object) = arguments else { return nil }
            calls.append(ToolCall(name: name, arguments: object))
        }
        return calls
    }
}
