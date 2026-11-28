import Foundation
import SummitContract

/// Reads what a specialist model wrote. Qwen3.5 writes tool calls as
///
///     <tool_call>
///     <function=set_layer>
///     <parameter=layer>
///     slope
///     </parameter>
///     <parameter=visible>
///     true
///     </parameter>
///     </function>
///     </tool_call>
///
/// and may write a plain sentence instead (the fixed "I can help with ..." reply). JSON inside `<tool_call>`
/// (`{"name": ..., "arguments": {...}}`, the older Qwen format) is accepted too.
public enum ToolCallParser {
    public struct RawCall: Sendable, Equatable {
        public let name: String
        public let arguments: [RawArgument]
    }

    public struct RawArgument: Sendable, Equatable {
        public let key: String
        public let text: String
    }

    public struct Output: Sendable, Equatable {
        public let calls: [RawCall]
        /// Any text outside the tool calls (after removing `<think>` blocks), trimmed.
        public let text: String
    }

    public enum ParseError: Error, Equatable {
        case unclosedToolCall
        case noFunction(String)
        case badJSONCall(String)
    }

    public static func parse(_ output: String) throws -> Output {
        var rest = stripThinking(output.replacingOccurrences(of: PromptBuilder.endOfTurn, with: ""))
        var calls: [RawCall] = []
        var text = ""
        while let open = rest.range(of: "<tool_call>") {
            text += rest[..<open.lowerBound]
            guard let close = rest.range(of: "</tool_call>", range: open.upperBound..<rest.endIndex) else {
                throw ParseError.unclosedToolCall
            }
            calls.append(try parseBlock(String(rest[open.upperBound..<close.lowerBound])))
            rest = String(rest[close.upperBound...])
        }
        text += rest
        return Output(calls: calls, text: text.trimmingCharacters(in: .whitespacesAndNewlines))
    }

    static func stripThinking(_ s: String) -> String {
        var out = s
        while let open = out.range(of: "<think>") {
            if let close = out.range(of: "</think>", range: open.upperBound..<out.endIndex) {
                out.removeSubrange(open.lowerBound..<close.upperBound)
            } else {
                out.removeSubrange(open.lowerBound...)
            }
        }
        return out.replacingOccurrences(of: "</think>", with: "")
    }

    static func parseBlock(_ block: String) throws -> RawCall {
        let body = block.trimmingCharacters(in: .whitespacesAndNewlines)
        if body.hasPrefix("{") { return try parseJSONBlock(body) }
        guard let fnOpen = body.range(of: "<function=") else { throw ParseError.noFunction(body) }
        guard let nameEnd = body.range(of: ">", range: fnOpen.upperBound..<body.endIndex) else {
            throw ParseError.noFunction(body)
        }
        let name = body[fnOpen.upperBound..<nameEnd.lowerBound].trimmingCharacters(in: .whitespaces)
        var args: [RawArgument] = []
        var cursor = nameEnd.upperBound
        while let pOpen = body.range(of: "<parameter=", range: cursor..<body.endIndex) {
            guard let keyEnd = body.range(of: ">", range: pOpen.upperBound..<body.endIndex) else { break }
            let key = body[pOpen.upperBound..<keyEnd.lowerBound].trimmingCharacters(in: .whitespaces)
            // A missing </parameter> ends the value at the next parameter or at </function>.
            let limit = [body.range(of: "</parameter>", range: keyEnd.upperBound..<body.endIndex),
                         body.range(of: "<parameter=", range: keyEnd.upperBound..<body.endIndex),
                         body.range(of: "</function>", range: keyEnd.upperBound..<body.endIndex)]
                .compactMap { $0 }.min { $0.lowerBound < $1.lowerBound }
            let valueEnd = limit?.lowerBound ?? body.endIndex
            args.append(RawArgument(key: key, text: trimValue(String(body[keyEnd.upperBound..<valueEnd]))))
            if let l = limit {
                // Step past </parameter>; stop before a following <parameter= or </function>.
                cursor = body[l] == "</parameter>" ? l.upperBound : l.lowerBound
            } else {
                cursor = body.endIndex
            }
        }
        return RawCall(name: name, arguments: args)
    }

    /// The template puts one newline after `<parameter=x>` and one before `</parameter>`.
    static func trimValue(_ v: String) -> String {
        v.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    static func parseJSONBlock(_ body: String) throws -> RawCall {
        guard let json = try? JSONValue.parse(body), let name = json["name"]?.stringValue else {
            throw ParseError.badJSONCall(body)
        }
        var argsValue = json["arguments"] ?? .object([])
        if case .string(let s) = argsValue, let parsed = try? JSONValue.parse(s) { argsValue = parsed }
        let args = (argsValue.objectValue ?? []).map { m -> RawArgument in
            if case .string(let s) = m.value { return RawArgument(key: m.key, text: s) }
            return RawArgument(key: m.key, text: m.value.pythonStyleJSON())
        }
        return RawCall(name: name, arguments: args)
    }
}
