import Foundation

/// The sourced emergency pack (`Content/emergency.json`): numbers, Rega's call script and the cards to show for
/// each incident type. Nothing here is written by a model.
struct EmergencyPack: Decodable {
    struct Number: Decodable {
        let number: String
        let name: String
    }

    struct CallScript: Decodable { let template: String }

    let numbers: [Number]
    let rescue_call_script: CallScript
    let suggested_cards_for_incident_type: [String: [String]]
    let suggested_cards_when_call_fails: [String]
    let disclaimer: String
    let entries: [LocalContent.Entry]

    static let bundled: EmergencyPack? = Bundle.main.url(forResource: "emergency", withExtension: "json", subdirectory: "Content")
        .flatMap { try? Data(contentsOf: $0) }
        .flatMap { try? JSONDecoder().decode(EmergencyPack.self, from: $0) }

    func cards(for incident: String) -> [LocalContent.Entry] {
        (suggested_cards_for_incident_type[incident] ?? suggested_cards_for_incident_type["other"] ?? [])
            .compactMap(card)
    }

    var cardsWhenCallFails: [LocalContent.Entry] { suggested_cards_when_call_fails.compactMap(card) }

    private func card(_ id: String) -> LocalContent.Entry? { entries.first { $0.id == id } }
}

/// Rega's call script filled from the report and the position. A sentence whose value is unknown is left out,
/// as the pack asks. `spoken` reads every number digit by digit for the dispatcher.
struct CallScript {
    let shown: String
    let spoken: String

    init(template: String, report: RescueReport, position: PositionFix?, nearest: String?) {
        var values: [String: String] = [:]
        if let position {
            values["lat"] = String(format: "%.5f", position.lat)
            values["lon"] = String(format: "%.5f", position.lon)
            if let grid = position.lv95 {
                values["lv95_e"] = Spoken.grid(grid[0])
                values["lv95_n"] = Spoken.grid(grid[1])
            }
            values["accuracy_m"] = position.accuracy.map { String(Int($0.rounded())) }
            values["fix_time"] = position.capturedAt.map { Spoken.clock($0) }
            values["altitude_m"] = position.elevation.map { String(Int($0.rounded())) }
        }
        values["nearest_place"] = nearest
        values["what_happened"] = report.incident_type == "other" ? nil : report.incidentLabel.lowercased()
        values["conscious"] = report.conscious.map { $0 ? "yes" : "no" }
        values["breathing"] = report.breathing.map { $0 ? "yes" : "no" }
        values["people_count"] = report.peopleLine
        values["injuries"] = report.injuryLabel?.lowercased()

        let numeric: Set = ["lat", "lon", "lv95_e", "lv95_n", "accuracy_m", "altitude_m"]
        var shown: [String] = []
        var spoken: [String] = []
        for sentence in template.components(separatedBy: ". ") {
            let names = sentence.components(separatedBy: "{").dropFirst()
                .compactMap { $0.split(separator: "}", maxSplits: 1, omittingEmptySubsequences: false).first.map(String.init) }
            guard names.allSatisfy({ values[$0] != nil }) else { continue }
            var display = sentence
            var voice = sentence
            for name in names {
                let value = values[name]!
                display = display.replacingOccurrences(of: "{\(name)}", with: value)
                voice = voice.replacingOccurrences(of: "{\(name)}", with: numeric.contains(name) ? Spoken.digits(value) : value)
            }
            shown.append(display.hasSuffix(".") ? display : display + ".")
            spoken.append(voice.hasSuffix(".") ? voice : voice + ".")
        }
        self.shown = shown.joined(separator: " ")
        self.spoken = spoken.joined(separator: " ")
    }
}

/// How numbers are written and read out.
enum Spoken {
    /// "2620781" -> "2 620 781", the way swisstopo prints LV95.
    static func grid(_ value: Int) -> String {
        "\(value / 1_000_000) \(String(format: "%03d", value / 1_000 % 1_000)) \(String(format: "%03d", value % 1_000))"
    }

    /// "45.99080" -> "4 5 point 9 9 0 8 0": unambiguous over a phone line.
    static func digits(_ text: String) -> String {
        text.map { character -> String in
            switch character {
            case ".": "point"
            case " ": ","
            case "-": "minus"
            default: String(character)
            }
        }
        .joined(separator: " ")
        .replacingOccurrences(of: " ,", with: ",")
    }

    static func clock(_ date: Date) -> String {
        date.formatted(Date.FormatStyle(date: .omitted, time: .shortened).locale(Locale(identifier: "en_GB")))
    }

    static func compassWord(_ heading: Double) -> String {
        let words = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]
        return words[Int((heading.truncatingRemainder(dividingBy: 360) + 382.5) / 45) % 8]
    }
}

/// Named places of the bundled map (`TerrainData/places.json`), for "near ..." in answers and the call script.
struct Place: Decodable {
    let name: String
    let lat: Double
    let lon: Double
    let kind: String
    let elevation_m: Double?

    static let bundled: [Place] = Bundle.main.url(forResource: "places", withExtension: "json", subdirectory: "TerrainData")
        .flatMap { try? Data(contentsOf: $0) }
        .flatMap { try? JSONDecoder().decode([Place].self, from: $0) } ?? []

    static func nearest(to position: PositionFix) -> (place: Place, metres: Double)? {
        bundled.map { place in
            let north = (place.lat - position.lat) * 111_195
            let east = (place.lon - position.lon) * 111_195 * cos(position.lat * .pi / 180)
            return (place, (north * north + east * east).squareRoot())
        }
        .min { $0.1 < $1.1 }
    }
}

/// The report as CONTRACT section 4 defines it, saved on the phone so it can be sent when signal returns.
struct RescueRecord: Encodable {
    let created_at: String
    let lat: Double?
    let lon: Double?
    let elevation_m: Double?
    let accuracy_m: Double?
    let lv95: [Int]?
    let incident_type: String
    let casualties: Int?
    let group_size: Int?
    let injury: String?
    let conscious: Bool?
    let breathing: Bool?
    let transcript: String

    init(_ report: RescueReport, position: PositionFix?) {
        created_at = report.created_at
        lat = position?.lat
        lon = position?.lon
        elevation_m = position?.elevation
        accuracy_m = position?.accuracy
        lv95 = position?.lv95
        incident_type = report.incident_type
        casualties = report.casualties
        group_size = report.group_size
        injury = report.injury
        conscious = report.conscious
        breathing = report.breathing
        transcript = report.transcript
    }

    /// Writes Application Support/RescueReports/<created_at>.json and returns when it was saved.
    func save() throws -> Date {
        let folder = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask,
                                                 appropriateFor: nil, create: true)
            .appendingPathComponent("RescueReports", isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        let name = created_at.replacingOccurrences(of: ":", with: "-") + ".json"
        try encoder.encode(self).write(to: folder.appendingPathComponent(name), options: .atomic)
        return .now
    }
}
