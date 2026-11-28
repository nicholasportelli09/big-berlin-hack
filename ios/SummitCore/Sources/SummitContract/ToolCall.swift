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
}
