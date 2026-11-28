import Foundation
import SummitContract

/// What every tool gets: data files, the position, and the time (bulletin validity is checked against `now`).
public struct ToolContext: Sendable {
    public let resources: SummitResources
    public let location: LocationProvider
    public let now: @Sendable () -> Date

    public init(resources: SummitResources, location: LocationProvider, now: @escaping @Sendable () -> Date = { Date() }) {
        self.resources = resources; self.location = location; self.now = now
    }
}

/// What a tool returns: a sentence to speak (stored or measured text, never model text) and app actions.
public struct ToolOutput: Sendable, Equatable {
    public let spoken: String
    public let actions: [AppAction]

    public init(spoken: String = "", actions: [AppAction] = []) {
        self.spoken = spoken
        self.actions = actions
    }
}

public enum ToolError: Error, Equatable, CustomStringConvertible {
    case noHandler(String)
    case notImplemented(tool: String, owner: String)
    case dataMissing(String)
    case failed(String)

    public var description: String {
        switch self {
        case .noHandler(let t): return "no handler for \(t)"
        case .notImplemented(let t, let o): return "\(t) not built yet (\(o))"
        case .dataMissing(let f): return "data missing: \(f)"
        case .failed(let m): return m
        }
    }
}

/// One module's tools. A handler may serve several tool names.
public protocol ToolHandler: Sendable {
    var toolNames: [String] { get }
    func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput
}

/// Sends each checked call to the handler that owns its name.
public struct ToolRegistry: Sendable {
    private let handlers: [String: ToolHandler]

    /// Later handlers replace earlier ones for the same tool name, so a real module overrides a placeholder.
    public init(_ handlers: [ToolHandler]) {
        var map: [String: ToolHandler] = [:]
        for handler in handlers { for name in handler.toolNames { map[name] = handler } }
        self.handlers = map
    }

    public var toolNames: Set<String> { Set(handlers.keys) }

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        guard let handler = handlers[call.name] else { throw ToolError.noHandler(call.name) }
        return try await handler.run(call, context: context)
    }

    /// Every tool in the schema with a placeholder for those no module has built yet, then the real modules.
    public static func standard(schema: ToolSchema, real: [ToolHandler]) -> ToolRegistry {
        ToolRegistry(PlaceholderTools.all(schema: schema) + [MapTools()] + real)
    }
}
