import Foundation
import SummitContract

/// `get_avalanche_forecast`: the terrain page draws the bulletin on the map, the backend speaks it, in the short form of
/// `avalanche/README.md` (source and issue time first, every rating and problem; expired bulletins said as expired, the
/// Italian side said as not covered). The card carries the long form (the app does not show cards yet; its bulletin
/// panel shows the SLF's own text). The page's own sentence follows neither, so the app speaks this one.
public struct AvalancheTools: ToolHandler {
    public let toolNames = ["get_avalanche_forecast"]
    public let store: BulletinStore

    public init(store: BulletinStore) { self.store = store }

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        let place = call["place"]?.stringValue ?? PlaceIndex.myPosition
        let lookup = try await store.lookup(place: place, context: context)
        let spoken = try store.spokenBrief(lookup, now: context.now())
        let full = try store.spokenSummary(lookup)
        var card = InfoCard(kind: "avalanche", title: "Avalanche bulletin", summary: full,
                            sources: ["WSL Institute for Snow and Avalanche Research SLF: avalanche bulletin"])
        if case .forecast(let f) = lookup {
            card = InfoCard(kind: "avalanche", title: "Avalanche bulletin, \(f.regionName)", summary: full,
                            steps: f.isCurrent ? [] : ["This bulletin is not current."],
                            sources: ["WSL Institute for Snow and Avalanche Research SLF: avalanche bulletin \(f.bulletinID ?? "")"
                                .trimmingCharacters(in: .whitespaces)],
                            asOf: f.issuedAt)
        }
        return ToolOutput(spoken: spoken, actions: [.map(call), .card(card)])
    }
}
