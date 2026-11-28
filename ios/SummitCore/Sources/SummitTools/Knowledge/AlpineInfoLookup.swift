import Foundation
import SummitContract

/// `get_alpine_info(topic)`: general mountain knowledge, each topic answered from one stored entry.
///
/// | topic | entry |
/// |---|---|
/// | `level_1_low` ... `level_5_very_high` | `avalanche_danger_levels[topic]` |
/// | `new_snow`, `wind_slab`, `persistent_weak_layers`, `wet_snow`, `gliding_snow` | `avalanche_problems[topic]` |
/// | `aspects_elevations`, `slope_angle`, `bulletin_times`, `remote_triggering`, `avalanche_sizes` | `avalanche_concepts[topic]` |
/// | `alpine_distress_signal`, `helicopter_signals` | `emergency[topic]` |
/// | `rescue_numbers` | `emergency.numbers` (1414, 112, 144), digits spoken one by one |
/// | `avalanche_transceiver` | `gear_fixes.avalanche_gear.not_working` (battery, phone distance, the group check) |
/// | `glacier_travel_gear` | `hazards.crevasse` (rope up, prusik loop, crevasse rescue gear) |
/// | `other`, anything else | the fixed honest sentence |
///
/// This is general meaning, never today's conditions: today's bulletin is `get_avalanche_forecast`.
enum AlpineInfoLookup {
    enum Source: Equatable {
        case entry(ContentPacks.Pack, id: String, kind: String)
        case gearFix(item: String, problem: String)
        case rescueNumbers
        case none
    }

    static let problemTopics: Set = ["new_snow", "wind_slab", "persistent_weak_layers", "wet_snow", "gliding_snow"]
    static let conceptTopics: Set = ["aspects_elevations", "slope_angle", "bulletin_times", "remote_triggering",
                                     "avalanche_sizes"]
    static let emergencyTopics: Set = ["alpine_distress_signal", "helicopter_signals"]

    static func source(for topic: String) -> Source {
        if topic.hasPrefix("level_") { return .entry(.dangerLevels, id: topic, kind: "avalanche_level") }
        if problemTopics.contains(topic) { return .entry(.avalancheProblems, id: topic, kind: "avalanche_problem") }
        if conceptTopics.contains(topic) { return .entry(.avalancheConcepts, id: topic, kind: "avalanche_concept") }
        if emergencyTopics.contains(topic) { return .entry(.emergency, id: topic, kind: "emergency") }
        switch topic {
        case "rescue_numbers": return .rescueNumbers
        case "avalanche_transceiver": return .gearFix(item: "avalanche_gear", problem: "not_working")
        case "glacier_travel_gear": return .entry(.hazards, id: "crevasse", kind: "hazard")
        default: return .none
        }
    }

    static func answer(topic: String?, packs: ContentPacks) throws -> ToolOutput {
        guard let topic else { return KnowledgeText.honestOutput }
        switch source(for: topic) {
        case .entry(let pack, let id, let kind):
            guard let entry = try packs.entry(pack, id: id) else { return KnowledgeText.honestOutput }
            // Levels and concepts keep their explanation in `key_facts`, problems in `recognise` and
            // `where_when`; the standard card shows none of them, so they are added to its lines.
            let extra = KnowledgeText.strings(entry, "key_facts") + KnowledgeText.strings(entry, "recognise")
                + KnowledgeText.whereWhenLines(entry)
            return KnowledgeTools.answer(kind: kind, entry: entry, extraSteps: extra)
        case .gearFix(let item, let problem):
            return try GearFixLookup.answer(item: item, problem: problem, packs: packs)
        case .rescueNumbers:
            return try rescueNumbers(packs: packs)
        case .none:
            return KnowledgeText.honestOutput
        }
    }

    /// The numbers to read aloud, in this order (SCHEMA rule 4: Rega 1414, 112, 144).
    static let spokenNumbers = ["1414", "112", "144"]

    /// `emergency.json` `numbers`: the three Swiss numbers spoken digit by digit with their stored names; the
    /// card lists every stored row with its stored use.
    static func rescueNumbers(packs: ContentPacks) throws -> ToolOutput {
        let pack = try packs.pack(.emergency)
        let rows = pack["numbers"]?.arrayValue ?? []
        let spokenRows = spokenNumbers.compactMap { number in rows.first { $0["number"]?.stringValue == number } }
        guard !spokenRows.isEmpty else { return KnowledgeText.honestOutput }

        // Spoken digit by digit ("1 4 1 4"); the screen keeps the normal form ("1414"), SCHEMA rule 6.
        func line(_ row: JSONValue, spoken: Bool) -> String {
            let name = speakableName(row["name"]?.stringValue ?? "")
            let number = row["number"]?.stringValue ?? ""
            return "\(name): \(spoken ? Spoken.digits(number) : number)."
        }
        let spoken = spokenRows.map { line($0, spoken: true) }.joined(separator: " ")
        let screen = spokenRows.map { line($0, spoken: false) }.joined(separator: " ")
        let steps = rows.compactMap { row -> String? in
            guard let number = row["number"]?.stringValue, let name = row["name"]?.stringValue else { return nil }
            // `use_for` and `notes` (emergency README: the Italian-network caveat near Zermatt lives in `notes`).
            let details = [row["use_for"]?.stringValue, row["notes"]?.stringValue].compactMap { $0 }
            return KnowledgeText.join(["\(number), \(name)."] + details)
        }
        var seen = Set<String>()
        let sources = rows.flatMap { $0["sources"]?.arrayValue ?? [] }.compactMap { s -> String? in
            let line = [s["publisher"]?.stringValue, s["title"]?.stringValue].compactMap { $0 }.joined(separator: ": ")
            return seen.insert(line).inserted ? line : nil
        }
        let title = "Rescue numbers"
        let card = KnowledgeText.checked(InfoCard(kind: "rescue_numbers", title: title, summary: screen, steps: steps,
                                                  sources: sources))
        return ToolOutput(spoken: spoken, actions: [.card(card)])
    }

    /// "Rega (Swiss Air-Rescue)" -> "Rega, Swiss Air-Rescue"; "Ambulance / medical emergency" -> "Ambulance or
    /// medical emergency". Only punctuation changes, so the voice reads the stored name smoothly.
    static func speakableName(_ name: String) -> String {
        name.replacingOccurrences(of: " / ", with: " or ")
            .replacingOccurrences(of: " (", with: ", ")
            .replacingOccurrences(of: ")", with: "")
    }
}
