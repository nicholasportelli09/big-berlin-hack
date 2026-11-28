import Foundation

extension JSONValue {
    var string: String? {
        if case .string(let value) = self { return value }
        return nil
    }

    var int: Int? {
        if case .number(let value) = self { return Int(exactly: value) }
        return nil
    }

    var bool: Bool? {
        if case .bool(let value) = self { return value }
        return nil
    }
}

enum AppCopy {
    static let fallback = "I can help with the map, the avalanche bulletin, terrain and emergencies."

    static func approved(_ text: String?) -> String? {
        guard let text, !text.isEmpty,
              text.range(of: #"\b(?:safe|safely|safety)\b"#, options: [.regularExpression, .caseInsensitive]) == nil else { return nil }
        return text
    }
}

struct ContentAnswer {
    let title: String
    let text: String
    let source: URL?

    init(_ title: String, _ text: String, source: URL? = nil) {
        self.title = AppCopy.approved(title) ?? "Offline reference"
        self.text = AppCopy.approved(text) ?? "Open the original reference for details."
        self.source = source
    }
}

struct LocalContent {
    struct Source: Decodable {
        let url: URL?
    }

    struct Entry: Decodable {
        let id: String
        let title: String
        let spoken_summary: String?
        let steps: [String]?
        let sources: [Source]?
        let problems: [String: GearProblem]?

        var answer: ContentAnswer {
            let copy = AppCopy.approved(spoken_summary)
                ?? steps?.compactMap(AppCopy.approved).prefix(3).joined(separator: " ")
                ?? ""
            return ContentAnswer(title, copy.isEmpty ? "Open the original reference for details." : copy,
                                 source: sources?.first?.url)
        }
    }

    struct GearProblem: Decodable {
        let spoken_summary: String?
        let steps: [String]?
        let sources: [Source]?

        func answer(title: String) -> ContentAnswer {
            let copy = AppCopy.approved(spoken_summary)
                ?? steps?.compactMap(AppCopy.approved).prefix(3).joined(separator: " ")
                ?? "Open the original reference for details."
            return ContentAnswer(title, copy, source: sources?.first?.url)
        }
    }

    private struct Pack: Decodable { let entries: [Entry] }
    private let packs: [String: [Entry]]

    init() {
        let names = ["hazards", "first_aid", "gear_fixes", "avalanche_concepts", "avalanche_danger_levels", "avalanche_problems", "emergency"]
        packs = Dictionary(uniqueKeysWithValues: names.map { name in
            let entries = Bundle.main.url(forResource: name, withExtension: "json", subdirectory: "Content")
                .flatMap { try? Data(contentsOf: $0) }
                .flatMap { try? JSONDecoder().decode(Pack.self, from: $0) }?.entries
            return (name, entries ?? [])
        })
    }

    func hazard(_ id: String) -> Entry? {
        packs["hazards"]?.first { $0.id == id }
    }

    func lookup(_ call: ToolCall) -> ContentAnswer? {
        let args = call.arguments
        switch call.name {
        case "get_hazard_advice": return args["hazard"]?.string.flatMap(hazard)?.answer
        case "get_first_aid": return entry(args["condition"]?.string, in: ["first_aid"])?.answer
        case "get_gear_fix":
            guard let item = entry(args["item"]?.string, in: ["gear_fixes"]), let problems = item.problems else { return nil }
            if let problem = args["problem"]?.string, let match = problems[problem] {
                return match.answer(title: item.title)
            }
            let topics = problems.keys.sorted().map { $0.replacingOccurrences(of: "_", with: " ").capitalized }
            return ContentAnswer(item.title, topics.joined(separator: " · "))
        case "get_alpine_info":
            if args["topic"]?.string == "rescue_numbers" {
                return ContentAnswer("Rescue numbers", "In Valais, call 144 for rescue. Rega is 1414. The European emergency number is 112.",
                                     source: URL(string: "https://www.rega.ch/en/our-missions/this-is-how-rega-helps/alerting-rega"))
            }
            return entry(args["topic"]?.string, in: ["avalanche_concepts", "avalanche_danger_levels", "avalanche_problems", "emergency", "hazards"])?.answer
        default: return nil
        }
    }

    private func entry(_ id: String?, in names: [String]) -> Entry? {
        guard let id else { return nil }
        return names.lazy.compactMap { name in packs[name]?.first { $0.id == id } }.first
    }
}

struct AvalancheBulletin: Decodable {
    let publicationTime: Date
    let validTime: Validity
    let dangerRatings: [Rating]
    let avalancheProblems: [Problem]

    struct Validity: Decodable { let endTime: Date }
    struct Rating: Decodable { let mainValue: String }
    struct Problem: Decodable {
        let problemType: String
        let aspects: [String]?
        let elevation: Elevation?
        struct Elevation: Decodable { let lowerBound: String? }
    }
    private struct File: Decodable { let bulletin: AvalancheBulletin }

    static func bundled() -> AvalancheBulletin? {
        guard let url = Bundle.main.url(forResource: "slf_zermatt", withExtension: "json", subdirectory: "TerrainData"),
              let data = try? Data(contentsOf: url) else { return nil }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try? decoder.decode(File.self, from: data).bulletin
    }

    var level: Int? {
        ["low", "moderate", "considerable", "high", "very_high"].firstIndex(of: dangerRatings.first?.mainValue ?? "").map { $0 + 1 }
    }
    var levelName: String { dangerRatings.first?.mainValue.replacingOccurrences(of: "_", with: " ").capitalized ?? "Unavailable" }
    var expired: Bool { validTime.endTime < .now }

    var issueLine: String { "SLF · Issued \(Self.swissDate(publicationTime))" }

    /// Used when the map page cannot answer: level, problems, elevations and aspects, with the issue time.
    var spokenSummary: String {
        var parts = ["Avalanche danger \(level.map(String.init) ?? "unknown"), \(levelName.lowercased())."]
        parts.append("SLF bulletin issued \(Self.swissDate(publicationTime)).")
        for problem in avalancheProblems {
            var line = problem.problemType.replacingOccurrences(of: "_", with: " ").capitalized
            if let lower = problem.elevation?.lowerBound { line += " above \(lower) metres" }
            if let aspects = problem.aspects, !aspects.isEmpty { line += " on \(aspects.joined(separator: ", ")) slopes" }
            parts.append(line + ".")
        }
        if expired { parts.append("This bulletin is out of date.") }
        return parts.joined(separator: " ")
    }
    var validityLine: String { "Valid until \(Self.swissDate(validTime.endTime))" }

    static func swissDate(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_CH")
        formatter.timeZone = TimeZone(identifier: "Europe/Zurich")
        formatter.dateFormat = "d MMM, HH:mm"
        return formatter.string(from: date)
    }
}
