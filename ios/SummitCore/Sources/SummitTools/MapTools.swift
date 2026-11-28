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
