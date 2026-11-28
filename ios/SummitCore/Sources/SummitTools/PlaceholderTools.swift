import Foundation
import SummitContract

/// Stands in for a tool until its module is built, and says who owns it. The orchestrator turns the error into
/// "That part of the app is not ready yet." Each agent replaces its row by registering a real handler.
public struct PlaceholderTools: ToolHandler {
    public let toolNames: [String]
    public let owner: String

    public init(_ toolNames: [String], owner: String) {
        self.toolNames = toolNames
        self.owner = owner
    }

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        throw ToolError.notImplemented(tool: call.name, owner: owner)
    }

    /// Who builds what (backend plan, 28 Nov). Any schema tool not listed falls to "unassigned".
    static let owners: [(String, [String])] = [
        ("Agent 3: GPS, terrain, SLF", ["get_my_position", "get_terrain_info", "get_avalanche_forecast"]),
        ("Agent 4: knowledge, emergency", ["get_hazard_advice", "get_first_aid", "get_gear_fix", "get_alpine_info",
                                           "create_emergency_report"]),
        ("Agent 5: vision", ["assess_hazards", "analyze_camera"]),
    ]

    public static func all(schema: ToolSchema) -> [ToolHandler] {
        let assigned = Set(owners.flatMap(\.1))
        let rest = schema.tools.map(\.name).filter { !assigned.contains($0) }
        return owners.map { PlaceholderTools($0.1, owner: $0.0) } + [PlaceholderTools(rest, owner: "unassigned")]
    }
}
