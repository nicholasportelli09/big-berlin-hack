import Foundation

/// A JSON value that keeps object key order.
///
/// Key order matters: the prompt the fine-tuned models were trained on prints each tool exactly as written in
/// `shared/tools.json` (Jinja `tojson`), so the tool list we render on the phone must keep the same order.
/// Foundation's `JSONSerialization` does not, hence this small parser.
public enum JSONValue: Sendable, Equatable, Hashable {
    case null
    case bool(Bool)
    case int(Int)
    case double(Double)
    case string(String)
    case array([JSONValue])
    case object([JSONMember])

    public subscript(key: String) -> JSONValue? {
        guard case .object(let members) = self else { return nil }
        return members.first { $0.key == key }?.value
    }

    public var stringValue: String? { if case .string(let s) = self { return s }; return nil }
    public var boolValue: Bool? { if case .bool(let b) = self { return b }; return nil }
    public var intValue: Int? { if case .int(let i) = self { return i }; return nil }
    public var arrayValue: [JSONValue]? { if case .array(let a) = self { return a }; return nil }
    public var objectValue: [JSONMember]? { if case .object(let o) = self { return o }; return nil }
}

public struct JSONMember: Sendable, Equatable, Hashable {
    public let key: String
    public let value: JSONValue
    public init(_ key: String, _ value: JSONValue) { self.key = key; self.value = value }
}

public enum JSONError: Error, Equatable {
    case unexpectedEnd
    case unexpectedCharacter(Character, offset: Int)
    case invalidNumber(String)
    case invalidEscape(offset: Int)
    case trailingContent(offset: Int)
}

// MARK: - Parsing

extension JSONValue {
    public static func parse(_ text: String) throws -> JSONValue {
        var parser = JSONParser(Array(text.unicodeScalars))
        let value = try parser.parseValue()
        parser.skipWhitespace()
        if parser.index < parser.scalars.count { throw JSONError.trailingContent(offset: parser.index) }
        return value
    }

    public static func parse(contentsOf url: URL) throws -> JSONValue {
        try parse(String(contentsOf: url, encoding: .utf8))
    }
}

private struct JSONParser {
    let scalars: [Unicode.Scalar]
    var index = 0

    init(_ scalars: [Unicode.Scalar]) { self.scalars = scalars }

    mutating func skipWhitespace() {
        while index < scalars.count, [" ", "\n", "\r", "\t"].contains(scalars[index]) { index += 1 }
    }

    mutating func peek() throws -> Unicode.Scalar {
        skipWhitespace()
        guard index < scalars.count else { throw JSONError.unexpectedEnd }
        return scalars[index]
    }

    mutating func expect(_ literal: String) throws {
        for s in literal.unicodeScalars {
            guard index < scalars.count else { throw JSONError.unexpectedEnd }
            guard scalars[index] == s else { throw JSONError.unexpectedCharacter(Character(scalars[index]), offset: index) }
            index += 1
        }
    }

    mutating func parseValue() throws -> JSONValue {
        switch try peek() {
        case "{": return try parseObject()
        case "[": return try parseArray()
        case "\"": return .string(try parseString())
        case "t": try expect("true"); return .bool(true)
        case "f": try expect("false"); return .bool(false)
        case "n": try expect("null"); return .null
        default: return try parseNumber()
        }
    }

    mutating func parseObject() throws -> JSONValue {
        index += 1
        var members: [JSONMember] = []
        if try peek() == "}" { index += 1; return .object(members) }
        while true {
            guard try peek() == "\"" else { throw JSONError.unexpectedCharacter(Character(scalars[index]), offset: index) }
            let key = try parseString()
            guard try peek() == ":" else { throw JSONError.unexpectedCharacter(Character(scalars[index]), offset: index) }
            index += 1
            members.append(JSONMember(key, try parseValue()))
            let next = try peek()
            index += 1
            if next == "}" { return .object(members) }
            guard next == "," else { throw JSONError.unexpectedCharacter(Character(next), offset: index - 1) }
        }
    }

    mutating func parseArray() throws -> JSONValue {
        index += 1
        var items: [JSONValue] = []
        if try peek() == "]" { index += 1; return .array(items) }
        while true {
            items.append(try parseValue())
            let next = try peek()
            index += 1
            if next == "]" { return .array(items) }
            guard next == "," else { throw JSONError.unexpectedCharacter(Character(next), offset: index - 1) }
        }
    }

    mutating func parseString() throws -> String {
        index += 1  // opening quote
        var out = String.UnicodeScalarView()
        while index < scalars.count {
            let s = scalars[index]
            index += 1
            switch s {
            case "\"": return String(out)
            case "\\": out.append(try parseEscape())
            default: out.append(s)
            }
        }
        throw JSONError.unexpectedEnd
    }

    mutating func parseEscape() throws -> Unicode.Scalar {
        guard index < scalars.count else { throw JSONError.unexpectedEnd }
        let e = scalars[index]
        index += 1
        switch e {
        case "\"": return "\""
        case "\\": return "\\"
        case "/": return "/"
        case "b": return "\u{08}"
        case "f": return "\u{0C}"
        case "n": return "\n"
        case "r": return "\r"
        case "t": return "\t"
        case "u":
            let high = try parseHex4()
            if (0xD800...0xDBFF).contains(high) {
                try expect("\\u")
                let low = try parseHex4()
                let combined = 0x10000 + ((high - 0xD800) << 10) + (low - 0xDC00)
                guard let scalar = Unicode.Scalar(combined) else { throw JSONError.invalidEscape(offset: index) }
                return scalar
            }
            guard let scalar = Unicode.Scalar(high) else { throw JSONError.invalidEscape(offset: index) }
            return scalar
        default: throw JSONError.invalidEscape(offset: index - 1)
        }
    }

    mutating func parseHex4() throws -> UInt32 {
        guard index + 4 <= scalars.count else { throw JSONError.unexpectedEnd }
        let hex = String(String.UnicodeScalarView(scalars[index..<index + 4]))
        guard let value = UInt32(hex, radix: 16) else { throw JSONError.invalidEscape(offset: index) }
        index += 4
        return value
    }

    mutating func parseNumber() throws -> JSONValue {
        let start = index
        while index < scalars.count, "+-0123456789.eE".unicodeScalars.contains(scalars[index]) { index += 1 }
        let text = String(String.UnicodeScalarView(scalars[start..<index]))
        if text.isEmpty {
            guard start < scalars.count else { throw JSONError.unexpectedEnd }
            throw JSONError.unexpectedCharacter(Character(scalars[start]), offset: start)
        }
        if let i = Int(text) { return .int(i) }
        if let d = Double(text) { return .double(d) }
        throw JSONError.invalidNumber(text)
    }
}

// MARK: - Serialising

extension JSONValue {
    /// Same text as Python's `json.dumps(value, ensure_ascii=False)` and Jinja's `tojson` in the model's chat
    /// template: `", "` and `": "` separators, non-ASCII left as is.
    public func pythonStyleJSON() -> String {
        var out = ""
        write(into: &out)
        return out
    }

    private func write(into out: inout String) {
        switch self {
        case .null: out += "null"
        case .bool(let b): out += b ? "true" : "false"
        case .int(let i): out += String(i)
        case .double(let d): out += Self.format(d)
        case .string(let s): Self.writeString(s, into: &out)
        case .array(let items):
            out += "["
            for (i, item) in items.enumerated() {
                if i > 0 { out += ", " }
                item.write(into: &out)
            }
            out += "]"
        case .object(let members):
            out += "{"
            for (i, m) in members.enumerated() {
                if i > 0 { out += ", " }
                Self.writeString(m.key, into: &out)
                out += ": "
                m.value.write(into: &out)
            }
            out += "}"
        }
    }

    private static func format(_ d: Double) -> String {
        if d == d.rounded(), abs(d) < 1e16 { return String(format: "%.1f", d) }
        return String(d)
    }

    private static func writeString(_ s: String, into out: inout String) {
        out += "\""
        for scalar in s.unicodeScalars {
            switch scalar {
            case "\"": out += "\\\""
            case "\\": out += "\\\\"
            case "\n": out += "\\n"
            case "\r": out += "\\r"
            case "\t": out += "\\t"
            case "\u{08}": out += "\\b"
            case "\u{0C}": out += "\\f"
            default:
                if scalar.value < 0x20 {
                    out += String(format: "\\u%04x", scalar.value)
                } else {
                    out.unicodeScalars.append(scalar)
                }
            }
        }
        out += "\""
    }
}
