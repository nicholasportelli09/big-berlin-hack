import CoreGraphics
import Foundation

/// Scripted replies for the Simulator and the stage demo: the launch film's commands and a fixed camera result.
/// The app uses it when no on-device models are found, or with `-summit-scripted` (see EngineSelection).
struct DemoEngine: AppEngine {
    func load() async throws {}

    func handle(transcript: String) async throws -> EngineTurn {
        let text = transcript.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: .current)
        let places = ["Hörnli hut", "Monte Rosa hut", "Klein Matterhorn", "Matterhorn", "Zermatt", "Gornergrat",
                      "Breithorn", "Schwarzsee", "Theodul pass", "Riffelsee", "Trockener Steg", "Furi",
                      "Riffelberg", "Rotenboden", "Gandegg hut", "Furggsattel", "Kleiner Pollux", "Rothorn"]
        let place = places.first { text.contains($0.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: .current)) }
        let routes = ["Hörnli ridge", "Breithorn normal route", "Monte Rosa hut trail", "Gornergrat to Riffelsee"]
        let matchingRoute = routes.first { text.contains($0.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: .current)) }
        var calls: [ToolCall] = []
        var labels: [String] = []

        func add(_ label: String, _ name: String, _ arguments: [String: JSONValue] = [:]) {
            if !labels.contains(label) { labels.append(label) }
            calls.append(ToolCall(name: name, arguments: arguments))
        }

        if text.contains("emergency") || text.contains("fell") || text.contains("broke his leg") {
            var arguments: [String: JSONValue] = ["incident_type": .string(text.contains("fell") ? "fall" : "other")]
            if text.contains("leg") { arguments["injury"] = .string("leg") }
            if text.contains("my friend") { arguments["casualties"] = .number(1) }
            if text.contains("two people") || text.contains("two of us") { arguments["group_size"] = .number(2) }
            if text.contains("conscious") { arguments["conscious"] = .bool(!text.contains("unconscious") && !text.contains("not conscious")) }
            if text.contains("breathing") { arguments["breathing"] = .bool(!text.contains("not breathing")) }
            add("emergency", "create_emergency_report", arguments)
        } else {
            for clause in text.components(separatedBy: " and ") {
                if ["camera", "photo", "look at", "have a look", "does this look", "does that look"].contains(where: clause.contains) {
                    if !labels.contains("vision") { labels.append("vision") }
                } else if clause.contains("avalanche") && (clause.contains("danger") || clause.contains("forecast") || clause.contains("bulletin")) {
                    add("knowledge", "get_avalanche_forecast", ["place": .string(place ?? "my_position")])
                } else if let matchingRoute, clause.contains("route") || clause.contains("trail") || clause.contains("ridge") {
                    add("controller", "show_route", ["route": .string(matchingRoute)])
                } else if let place, clause.contains("route") || clause.contains("detour") || clause.contains("go around") || clause.contains("way to") {
                    var arguments: [String: JSONValue] = ["to": .string(place), "avoid_marked_hazards": .bool(clause.contains("around"))]
                    let limits: [(String, Double)] = [("twenty-five", 25), ("twenty five", 25), ("25", 25), ("thirty-five", 35),
                                                      ("thirty five", 35), ("35", 35), ("thirty", 30), ("30", 30)]
                    if let limit = limits.first(where: { clause.contains($0.0) }) { arguments["max_slope_deg"] = .number(limit.1) }
                    add("controller", "trace_route", arguments)
                } else if let layer = ["slope", "avalanche", "topo", "routes", "satellite"].first(where: clause.contains),
                          clause.contains("show") || clause.contains("hide") || clause.contains("layer") {
                    add("controller", "set_layer", ["layer": .string(layer), "visible": .bool(!clause.contains("hide"))])
                } else if clause.contains("zoom in") || clause.contains("zoom out") || clause.contains("top down") || clause.contains("first person") || clause.contains("overview") {
                    let mode = ["zoom in", "zoom out", "top down", "first person", "overview"].first(where: clause.contains) ?? "overview"
                    add("controller", "set_view", ["mode": .string(mode.replacingOccurrences(of: " ", with: "_"))])
                } else if ["coordinates", "where am i", "where are we", "heading", "facing", "direction"].contains(where: clause.contains) {
                    let heading = ["heading", "facing", "direction"].contains(where: clause.contains)
                    let info = heading ? "heading" : clause.contains("coordinates") ? "coordinates" : "location"
                    add("knowledge", "get_my_position", ["info": .string(info)])
                } else if clause.contains("elevation") || clause.contains("steep") || clause.contains("altitude") {
                    add("knowledge", "get_terrain_info", ["place": .string(place ?? "my_position")])
                } else if let place { add("controller", "fly_to", ["place": .string(place)]) }
                else if clause.contains("rescue numbers") { add("knowledge", "get_alpine_info", ["topic": .string("rescue_numbers")]) }
                else if clause.contains("crevasse") { add("knowledge", "get_hazard_advice", ["hazard": .string("crevasse")]) }
                else if clause.contains("hypothermia") { add("knowledge", "get_first_aid", ["condition": .string("hypothermia")]) }
            }
        }

        let empty = labels.isEmpty
        return EngineTurn(
            labels: empty ? ["none"] : labels,
            calls: calls,
            text: empty ? "I can help with the map, the avalanche bulletin, terrain and emergencies." : nil
        )
    }

    func assessHazard(image: CGImage) async throws -> HazardAssessment {
        // The film holds the "Checking photo offline" beat longer, closer to the on-device describer's time.
        try await Task.sleep(for: .milliseconds(DemoSettings.film ? 4000 : 2000))
        return HazardAssessment(
            hazard: "crevasse",
            confidence: "medium",
            seen: "Possible hidden crevasse · snow bridge"
        )
    }
}
