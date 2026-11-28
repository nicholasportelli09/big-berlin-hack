import Foundation
import SummitContract

/// `assess_hazards(hazard, level, action, reroute_to?)`: the vision interpreter's call on a photo description.
///
/// The terrain page answers it (it marks the hazard 150 m ahead, reroutes on go_around / turn_back with a
/// `reroute_to`, and speaks the result), so nothing is spoken here. The backend adds the hazard's stored card from
/// `hazards/hazards.json` for the SwiftUI screen. With hazard `none` or level `none_seen` the card says
/// `Wording.noHazardRecognised`: never an all-clear.
public struct HazardTools: ToolHandler {
    public let toolNames = ["assess_hazards"]

    /// How far ahead of the user the hazard is marked, as the page does (`markHazard`, distance_m 150).
    public static let markerDistanceM = 150.0
    public static let cardKind = "hazard"
    public static let noHazardTitle = "No hazard recognised"
    /// Hazard ids that have no pack entry fall back to the pack's general entry.
    static let fallbackEntryID = "other"

    /// What the card says to do, the page's words (`ACTION_WORDS` in terrain/src/summit.js).
    static let actionWords = [
        "continue_with_care": "Continue with care.",
        "go_around": "Go around it.",
        "turn_back": "Turn back.",
        "wait": "Wait.",
    ]
    /// The page's words for an action outside the enum (`ACTION_WORDS[action] || 'Take care'`).
    static let unknownActionWords = "Take care."
    /// Label for the pack's `photo_cannot_show` lines (hazards/README.md: show them next to every vision result).
    static let photoCannotShowLabel = "A photo cannot show: "

    public init() {}

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        let assessment = HazardAssessment(call)
        let card = try Self.card(for: assessment, packs: context.data.packs)
        return ToolOutput(spoken: Wording.check(""), actions: [.map(call), .card(card)])
    }

    /// The point the hazard is marked at: `markerDistanceM` ahead of the user along the compass heading.
    /// nil without a heading (the page then uses its own last heading).
    public func markerPoint(from position: Position) -> (lat: Double, lon: Double)? {
        guard let heading = position.headingDeg, heading.isFinite else { return nil }
        return Geo.destination(from: (position.latitude, position.longitude), bearingDeg: heading,
                               distanceM: Self.markerDistanceM)
    }

    /// Whether the app should reroute after this call, and to where. `goal` is where the user is heading (used
    /// for go_around), `cameFrom` where they came from (used for turn_back); both as in the interpreter input.
    public func reroute(for call: ToolCall, cameFrom: String?, goal: String? = nil) -> RerouteDecision {
        RerouteDecision(HazardAssessment(call), cameFrom: cameFrom, goal: goal)
    }

    // MARK: Cards

    static func card(for assessment: HazardAssessment, packs: ContentPacks) throws -> InfoCard {
        if assessment.isNoHazard { return noHazardCard(packs: packs) }
        let entry = try packs.entry(.hazards, id: assessment.hazard)
            ?? packs.entry(.hazards, id: fallbackEntryID)
        guard let entry else {
            throw ToolError.dataMissing("\(ContentPacks.Pack.hazards.rawValue) entry \(assessment.hazard)")
        }
        let stored = ContentPacks.card(kind: cardKind, entry: entry)
        let action = actionWords[assessment.action] ?? unknownActionWords
        let cannotShow = (entry["photo_cannot_show"]?.arrayValue ?? []).compactMap(\.stringValue)
            .map { photoCannotShowLabel + $0 }
        let uncertainty = entry["uncertainty"]?.stringValue.map { [$0] } ?? []
        return checked(InfoCard(kind: cardKind, title: stored.title, summary: stored.summary,
                                steps: [action] + stored.steps + cannotShow + uncertainty, sources: stored.sources))
    }

    /// The fixed no-hazard card: the camera can miss things, and the pack's disclaimer (no app or photo can show
    /// that terrain is free of hazards) when the pack is there.
    static func noHazardCard(packs: ContentPacks) -> InfoCard {
        let disclaimer = (try? packs.pack(.hazards))?["disclaimer"]?.stringValue
        return checked(InfoCard(kind: cardKind, title: noHazardTitle, summary: Wording.noHazardRecognised,
                                steps: disclaimer.map { [$0] } ?? []))
    }

    /// Shown text follows the wording rules too: a summary that breaks them is replaced, such steps are dropped.
    static func checked(_ card: InfoCard) -> InfoCard {
        InfoCard(kind: card.kind, title: Wording.check(card.title), summary: Wording.check(card.summary),
                 steps: card.steps.filter { Wording.violations(in: $0).isEmpty }, sources: card.sources,
                 asOf: card.asOf)
    }
}

/// The arguments of one `assess_hazards` call, with the page's defaults (hazard none, level none_seen,
/// action continue_with_care).
struct HazardAssessment: Sendable, Equatable {
    let hazard: String
    let level: String
    let action: String
    let rerouteTo: String?

    init(_ call: ToolCall) {
        hazard = Self.value(call["hazard"]) ?? "none"
        level = Self.value(call["level"]) ?? "none_seen"
        action = Self.value(call["action"]) ?? "continue_with_care"
        rerouteTo = Self.value(call["reroute_to"])
    }

    /// As the page: nothing is marked and no card is read when the hazard is none or the level none_seen.
    var isNoHazard: Bool { hazard == "none" || level == "none_seen" }
    var leavesTheLine: Bool { action == "go_around" || action == "turn_back" }

    private static func value(_ json: JSONValue?) -> String? {
        guard let text = json?.stringValue?.trimmingCharacters(in: .whitespaces), !text.isEmpty else { return nil }
        return text
    }
}

/// What the app does about the route after `assess_hazards`.
public struct RerouteDecision: Sendable, Equatable {
    /// go_around or turn_back on a real hazard.
    public let shouldReroute: Bool
    /// `reroute_to`; else the goal for go_around or the place the user came from for turn_back; else nil.
    public let destination: String?
    /// The page already traces the new route itself (it does so when the call carries `reroute_to`).
    public let pageTracesIt: Bool

    init(_ assessment: HazardAssessment, cameFrom: String?, goal: String?) {
        shouldReroute = !assessment.isNoHazard && assessment.leavesTheLine
        // go_around keeps heading for the goal; turn_back goes back where the user came from (tools.json reroute_to).
        let fallback = Self.placeName(assessment.action == "go_around" ? goal : cameFrom)
        destination = shouldReroute ? (assessment.rerouteTo ?? fallback) : nil
        pageTracesIt = shouldReroute && assessment.rerouteTo != nil
    }

    /// A trimmed place name a route can end at: not empty, not "none", not the user's own position.
    private static func placeName(_ value: String?) -> String? {
        guard let name = value?.trimmingCharacters(in: .whitespacesAndNewlines), !name.isEmpty,
              name.lowercased() != "none", name != PlaceIndex.myPosition else { return nil }
        return name
    }

    /// The `trace_route` call the app sends when the page does not reroute by itself (no `reroute_to`, but a
    /// goal or a place the user came from): around the marked hazard, from the user's position. nil otherwise.
    public var traceRouteCall: ToolCall? {
        guard shouldReroute, !pageTracesIt, let destination else { return nil }
        return ToolCall(name: "trace_route", arguments: [
            JSONMember("to", .string(destination)),
            JSONMember("avoid_marked_hazards", .bool(true)),
        ])
    }
}
