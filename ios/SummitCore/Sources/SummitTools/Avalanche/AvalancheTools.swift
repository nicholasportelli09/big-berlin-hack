import Foundation
import SummitContract

/// `get_avalanche_forecast`: the terrain page draws the bulletin on the map, the backend speaks it. The spoken
/// summary follows `avalanche/README.md` (every level and problem, "as of" time, expired bulletins said as
/// expired, the Italian side said as not covered); the page's own sentence does not, so the app speaks this one.
public struct AvalancheTools: ToolHandler {
    public let toolNames = ["get_avalanche_forecast"]
    public let store: BulletinStore

    public init(store: BulletinStore) { self.store = store }

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        let place = call["place"]?.stringValue ?? PlaceIndex.myPosition
        let lookup = try await store.lookup(place: place, context: context)
        let spoken = try store.spokenSummary(lookup)
        var card = InfoCard(kind: "avalanche", title: "Avalanche bulletin", summary: spoken,
                            sources: ["WSL Institute for Snow and Avalanche Research SLF: avalanche bulletin"])
        if case .forecast(let f) = lookup {
            card = InfoCard(kind: "avalanche", title: "Avalanche bulletin, \(f.regionName)", summary: spoken,
                            steps: f.isCurrent ? [] : ["This bulletin is not current."],
                            sources: ["WSL Institute for Snow and Avalanche Research SLF: avalanche bulletin \(f.bulletinID ?? "")"
                                .trimmingCharacters(in: .whitespaces)],
                            asOf: f.issuedAt)
        }
        return ToolOutput(spoken: spoken, actions: [.map(call), .card(card)])
    }
}
