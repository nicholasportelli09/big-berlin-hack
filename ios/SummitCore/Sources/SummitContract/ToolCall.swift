import Foundation

/// One tool call, as in CONTRACT section 1: `{"name": "set_layer", "arguments": {"layer": "slope", "visible": true}}`.
/// Arguments keep the order the model wrote them in.
public struct ToolCall: Sendable, Equatable, Hashable {
    public let name: String
    public let arguments: [JSONMember]

    public init(name: String, arguments: [JSONMember] = []) {
        self.name = name
        self.arguments = arguments
    }

    public subscript(argument: String) -> JSONValue? {
        arguments.first { $0.key == argument }?.value
    }

    /// The JSON the terrain page's `window.summit.apply(cmd)` takes.
    public var json: JSONValue {
        .object([JSONMember("name", .string(name)), JSONMember("arguments", .object(arguments))])
    }

    /// The arguments as the app's own `ToolCall.arguments` holds them (plain Swift values that WebKit can pass to
    /// the page). A repeated name keeps its last value.
    public var pageArguments: [String: Any] {
        Dictionary(arguments.map { ($0.key, $0.value.foundation) }, uniquingKeysWith: { _, last in last })
    }
}

extension JSONValue {
    /// Plain Swift values: String, Int, Double, Bool, NSNull, arrays and dictionaries of them.
    public var foundation: Any {
        switch self {
        case .null: return NSNull()
        case .bool(let b): return b
        case .int(let i): return i
        case .double(let d): return d
        case .string(let s): return s
        case .array(let a): return a.map(\.foundation)
        case .object(let o): return Dictionary(o.map { ($0.key, $0.value.foundation) }, uniquingKeysWith: { _, last in last })
        }
    }
}
