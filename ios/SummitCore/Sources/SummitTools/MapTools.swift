import Foundation
import SummitContract

/// Map commands go straight to the terrain page (`window.summit.apply`), which moves the camera, toggles layers,
/// draws routes and computes `trace_route` paths on the height grid (CONTRACT section 2). The page answers with an
/// optional `say` sentence that the app speaks, so nothing is spoken here.
public struct MapTools: ToolHandler {
    public let toolNames = ["fly_to", "set_layer", "set_view", "show_route", "trace_route"]

    public init() {}

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        ToolOutput(actions: [.map(call)])
    }
}

/// Tools the terrain page answers and speaks by itself (`get_terrain_info` reads the height grid under the map,
/// `analyze_camera` opens the camera screen): passed through unchanged.
public struct PageTools: ToolHandler {
    public let toolNames: [String]
    public init(_ toolNames: [String] = ["get_terrain_info", "analyze_camera"]) { self.toolNames = toolNames }
    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        ToolOutput(actions: [.map(call)])
    }
}
