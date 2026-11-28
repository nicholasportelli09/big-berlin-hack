import Foundation
import SummitContract

/// `create_emergency_report`: builds the CONTRACT section 4 rescue report from the checked call, the GPS fix (none
/// is fine), LV95, the nearest place and the user's own words, fills the stored rescue call script
/// (`emergency/emergency.json`), writes an SMS with the same facts and picks the cards (`first_aid.json`,
/// `emergency.json`). The terrain page shows the emergency screen and speaks, so nothing is spoken here.
public struct EmergencyTools: ToolHandler {
    public let toolNames = ["create_emergency_report"]
    /// A fix older than this is flagged in the readout ("This position may be out of date.").
    public static let oldFixSeconds: TimeInterval = 5 * 60
    /// "near <place>" only when a named place is this close: a fix outside the map box is never "near Zermatt".
    /// An app choice, not from a source.
    public static let nearestPlaceMaxM = 5_000.0

    public init() {}

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        let report = try await makeReport(call, context: context)
        return ToolOutput(spoken: "", actions: [.map(call), .emergency(report)])
    }

    public func makeReport(_ call: ToolCall, context: ToolContext) async throws -> EmergencyReport {
        let position = try? await context.location.current()
        let now = context.now()
        let nearest = position.flatMap { p in
            (try? context.data.places())?.nearest(to: (p.latitude, p.longitude))
                .flatMap { $0.distanceM <= Self.nearestPlaceMaxM ? $0.place.name : nil }
        }
        let lv95 = position.map { Geo.lv95(lat: $0.latitude, lon: $0.longitude) }
        let transcript = context.transcript ?? ""
        let facts = RescueFacts(call: call, position: position, nearestPlace: nearest, transcript: transcript, now: now,
                                data: context.data)
        let template = try Self.template(context.data.packs)
        let cards = try RescueCards.pick(facts, packs: context.data.packs)
        return EmergencyReport(call: call, createdAt: now, position: position, lv95: lv95.map { [$0.e, $0.n] },
                               nearestPlace: nearest, transcript: transcript,
                               readout: Wording.check(RescueScript.fill(template, facts, spoken: false)),
                               sms: RescueScript.sms(facts), cards: cards)
    }

    /// The readout for the voice: coordinates and LV95 digit by digit ("4 5 point 9 8 2 1 4", "2 6 1 7 0 4 9"),
    /// as the emergency pack's spoken format asks. The screen keeps `report.readout`.
    public func spokenReadout(for report: EmergencyReport, context: ToolContext) throws -> String {
        let facts = RescueFacts(call: report.call, position: report.position, nearestPlace: report.nearestPlace,
                                transcript: report.transcript, now: report.createdAt, data: context.data)
        return Wording.check(RescueScript.fill(try Self.template(context.data.packs), facts, spoken: true))
    }

    static func template(_ packs: ContentPacks) throws -> String {
        guard let t = try packs.pack(.emergency)["rescue_call_script"]?["template"]?.stringValue else {
            throw ToolError.dataMissing("emergency/emergency.json rescue_call_script.template")
        }
        return t
    }
}

// MARK: - Facts

/// Everything the script, the SMS and the cards say, from the call, the fix and the transcript only.
struct RescueFacts {
    let incident: String
    let casualties: Int?
    let groupSize: Int?
    let injury: String?
    let conscious: Bool?
    let breathing: Bool?
    let position: Position?
    let lv95: (e: Double, n: Double)?
    let altitudeM: Double?
    let nearestPlace: String?
    let transcriptWords: [String]
    let transcript: String
    let createdAt: Date
    let fixIsOld: Bool

    init(call: ToolCall, position: Position?, nearestPlace: String?, transcript: String, now: Date, data: RegionData) {
        incident = call["incident_type"]?.stringValue ?? "other"
        casualties = Self.int(call["casualties"]); groupSize = Self.int(call["group_size"])
        injury = call["injury"]?.stringValue
        conscious = Self.bool(call["conscious"]); breathing = Self.bool(call["breathing"])
        self.position = position
        self.nearestPlace = nearestPlace
        lv95 = position.map { Geo.lv95(lat: $0.latitude, lon: $0.longitude) }
        // GPS altitude, else the terrain grid's height at the fix (measured data).
        altitudeM = position.flatMap { p in p.elevationM ?? (try? data.grid())?.elevationM(lat: p.latitude, lon: p.longitude) }
        self.transcript = transcript
        transcriptWords = RescueText.words(transcript)
        createdAt = now
        fixIsOld = position.map { now.timeIntervalSince($0.timestamp) > EmergencyTools.oldFixSeconds } ?? false
    }

    /// Someone is hurt or ill: the conscious / breathing sentences stay even as "unknown".
    var anyoneHurt: Bool {
        (casualties ?? 0) > 0 || injury != nil || conscious != nil || breathing != nil
            || ["fall", "avalanche", "injury", "illness"].contains(incident)
    }

    var whatHappened: String {
        if incident == "fall", RescueText.contains(transcriptWords, any: RescueText.crevasseWords) {
            return "a fall into a crevasse"
        }
        return ["fall": "a fall", "avalanche": "an avalanche", "injury": "an injury", "illness": "illness",
                "lost": "we are lost", "stuck": "we are stuck and cannot move up or down",
                "weather": "trapped by the weather", "other": "other emergency"][incident] ?? "other emergency"
    }

    var peopleCount: String {
        switch (casualties, groupSize) {
        case let (c?, g?): return "\(c) hurt, \(g) in the group"
        case let (c?, nil): return "\(c) hurt"
        case let (nil, g?): return "\(g) in the group"
        default: return "unknown"
        }
    }

    var injuries: String {
        guard let injury else { return "unknown" }
        return ["head": "head injury", "back_or_neck": "possible back or neck injury", "arm": "arm injury",
                "leg": "leg injury", "chest": "chest injury or pain", "bleeding": "heavy bleeding",
                "hypothermia": "hypothermia", "buried": "buried in snow", "altitude_sickness": "altitude sickness",
                "other": "other injury"][injury] ?? "other injury"
    }

    static func yesNo(_ b: Bool?) -> String { b.map { $0 ? "yes" : "no" } ?? "unknown" }

    /// A head count: whole and not negative, else nil (Int(1e30) would trap; "-1 hurt" is not a fact).
    static func int(_ v: JSONValue?) -> Int? {
        let n: Int?
        switch v {
        case .int(let i)?: n = i
        case .double(let d)?: n = Int(exactly: d)
        case .string(let s)?: n = Int(s.trimmingCharacters(in: .whitespaces))
        default: n = nil
        }
        return n.flatMap { $0 >= 0 ? $0 : nil }
    }

    static func bool(_ v: JSONValue?) -> Bool? {
        switch v {
        case .bool(let b)?: return b
        case .string(let s)?: return ["true": true, "false": false][s.lowercased()]
        default: return nil
        }
    }
}

// MARK: - Script and SMS

enum RescueScript {
    static let noFix = "Position unknown: the phone has no GPS fix."
    static let oldFix = "This position may be out of date."

    /// Fills the stored template sentence by sentence, dropping the sentences whose facts are missing as the
    /// emergency pack's placeholder table says. Any placeholder left over becomes "unknown".
    static func fill(_ template: String, _ f: RescueFacts, spoken: Bool) -> String {
        var out: [String] = []
        var wroteNoFix = false
        var fixSentenceIndex: Int?
        var passedFixBlock = false
        for sentence in sentences(template) {
            let has = { (p: String) in sentence.contains("{\(p)}") }
            if has("lat") || has("lon") {
                guard f.position != nil else {
                    if !wroteNoFix { out.append(noFix); wroteNoFix = true }
                    continue
                }
            }
            if (has("lv95_e") || has("lv95_n")) && f.lv95 == nil { continue }
            if has("accuracy_m") && f.position?.accuracyM == nil { continue }
            if (has("conscious") || has("breathing")) && !f.anyoneHurt { continue }
            var t = sentence
            if f.altitudeM == nil { t = t.replacingOccurrences(of: "Altitude {altitude_m} metres", with: "Altitude unknown") }
            if f.nearestPlace == nil { t = t.replacingOccurrences(of: ", near {nearest_place}", with: "") }
            for (key, value) in values(f, spoken: spoken) { t = t.replacingOccurrences(of: "{\(key)}", with: value) }
            t = t.replacingOccurrences(of: #"\{[a-z0-9_]+\}"#, with: "unknown", options: .regularExpression)
            out.append(t)
            // The "out of date" line goes after the last sentence of the opening position block.
            let aboutTheFix = has("lat") || has("lv95_e") || has("accuracy_m")
            if aboutTheFix && !passedFixBlock { fixSentenceIndex = out.count - 1 }
            if !aboutTheFix && fixSentenceIndex != nil { passedFixBlock = true }
        }
        if f.fixIsOld, let i = fixSentenceIndex { out.insert(oldFix, at: i + 1) }
        return out.joined(separator: " ")
    }

    static func values(_ f: RescueFacts, spoken: Bool) -> [(String, String)] {
        var v: [(String, String)] = [
            ("what_happened", f.whatHappened), ("conscious", RescueFacts.yesNo(f.conscious)),
            ("breathing", RescueFacts.yesNo(f.breathing)), ("people_count", f.peopleCount),
            ("injuries", f.injuries), ("weather", "unknown"),
        ]
        if let p = f.position {
            v += [("lat", coordinate(p.latitude, spoken: spoken)), ("lon", coordinate(p.longitude, spoken: spoken)),
                  ("fix_time", clock(p.timestamp))]
            if let a = p.accuracyM { v.append(("accuracy_m", String(Int(a.rounded())))) }
        }
        if let g = f.lv95 { v += [("lv95_e", grid(g.e, spoken: spoken)), ("lv95_n", grid(g.n, spoken: spoken))] }
        if let alt = f.altitudeM { v.append(("altitude_m", String(Int(alt.rounded())))) }
        if let near = f.nearestPlace { v.append(("nearest_place", near)) }
        return v
    }

    /// The same facts as a text message. The user's words are quoted verbatim at the end (CONTRACT section 4).
    static func sms(_ f: RescueFacts) -> String {
        var lines = ["Emergency in the mountains. What happened: \(f.whatHappened)."]
        if let p = f.position {
            var fix = "Position: \(coordinate(p.latitude, spoken: false)) N, \(coordinate(p.longitude, spoken: false)) E (WGS84)"
            if let a = p.accuracyM { fix += ", accuracy about \(Int(a.rounded())) m" }
            lines.append(fix + ", fixed at \(clock(p.timestamp)).")
            if f.fixIsOld { lines.append(oldFix) }
            if let g = f.lv95 { lines.append("Swiss grid LV95: E \(Geo.swissGrouped(g.e)), N \(Geo.swissGrouped(g.n)).") }
            let alt = f.altitudeM.map { "Altitude \(Int($0.rounded())) m" } ?? "Altitude unknown"
            lines.append(alt + (f.nearestPlace.map { ", near \($0)." } ?? "."))
        } else {
            lines.append(noFix)
        }
        if f.anyoneHurt {
            lines.append("Conscious: \(RescueFacts.yesNo(f.conscious)). Breathing: \(RescueFacts.yesNo(f.breathing)).")
        }
        lines.append("People involved: \(f.peopleCount). Injuries: \(f.injuries).")
        lines.append("Report made at \(clock(f.createdAt)).")
        let written = Wording.check(lines.joined(separator: " "))
        let words = f.transcript.trimmingCharacters(in: .whitespacesAndNewlines)
        return words.isEmpty ? written : written + " Caller's words: \"\(words)\""
    }

    /// Splits after each ". " so every sentence keeps its full stop.
    static func sentences(_ text: String) -> [String] {
        let parts = text.components(separatedBy: ". ")
        return parts.enumerated().map { i, s in i < parts.count - 1 ? s + "." : s }.filter { !$0.isEmpty }
    }

    /// 5 decimals (about 1 m); spoken: "4 5 point 9 8 2 1 4".
    static func coordinate(_ v: Double, spoken: Bool) -> String {
        let text = String(format: "%.5f", v)
        guard spoken else { return text }
        let halves = text.split(separator: ".").map { Spoken.digits(String($0)) }
        return (v < 0 ? "minus " : "") + halves.joined(separator: " point ")
    }

    /// Screen: "2 617 049"; spoken: "2 6 1 7 0 4 9".
    static func grid(_ v: Double, spoken: Bool) -> String {
        spoken ? Spoken.digits(String(Int(v.rounded()))) : Geo.swissGrouped(v).replacingOccurrences(of: "'", with: " ")
    }

    /// "14:32" in Swiss local time.
    static func clock(_ date: Date) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone(identifier: "Europe/Zurich") ?? .current
        f.dateFormat = "HH:mm"
        return f.string(from: date)
    }
}

// MARK: - Cards

/// Card ids, most relevant first: the first-aid card (first-aid/README.md rules 1 to 5), other first-aid cards
/// the user's words name, the emergency quick links (emergency/README.md, crevasse and burial words first), then
/// the rest of the first-aid suggestions. First-aid and emergency ids do not overlap.
enum RescueCards {
    static func pick(_ f: RescueFacts, packs: ContentPacks) throws -> [String] {
        let firstAid = try packs.pack(.firstAid)
        let emergency = try packs.pack(.emergency)
        let found = RescueText.injuryCards(in: f.transcriptWords, pack: firstAid)
        let suggested = strings(firstAid["suggested_cards_for_incident_type"]?[f.incident])
            .ifEmpty(strings(firstAid["suggested_cards_for_incident_type"]?["other"]))

        let primary: String?
        if f.breathing == false {
            primary = f.incident == "avalanche" ? "avalanche_victim"
                : (f.conscious != false && found.contains("choking") ? "choking" : "cpr")
        } else if f.conscious == false {
            primary = "unresponsive_breathing"
        } else if let first = found.first {
            primary = first
        } else if let injury = f.injury, let card = firstAid["card_for_injury"]?[injury]?.stringValue {
            primary = card
        } else {
            primary = suggested.first
        }

        var links = strings(emergency["suggested_cards_for_incident_type"]?[f.incident])
            .ifEmpty(strings(emergency["suggested_cards_for_incident_type"]?["other"]))
        var front: [String] = []
        if f.injury == "buried" || RescueText.contains(f.transcriptWords, any: RescueText.burialWords) {
            front.append("avalanche_burial")
        }
        if RescueText.contains(f.transcriptWords, any: RescueText.crevasseWords) { front.append("crevasse_fall") }
        links = front + links.filter { !front.contains($0) }

        var seen = Set<String>()
        return ([primary].compactMap { $0 } + found + links + suggested).filter { seen.insert($0).inserted }
    }

    static func strings(_ v: JSONValue?) -> [String] { v?.arrayValue?.compactMap(\.stringValue) ?? [] }
}

private extension Array {
    func ifEmpty(_ other: @autoclosure () -> [Element]) -> [Element] { isEmpty ? other() : self }
}

// MARK: - Transcript matching

enum RescueText {
    /// emergency/README.md: crevasse words put `crevasse_fall` first.
    static let crevasseWords = ["crevasse", "crevasses", "crevice", "crevices", "kravast", "snow bridge", "snowbridge",
                                "bergschrund", "schrund", "gletscherspalte", "spalte", "crepaccio"]
    /// emergency/README.md: burial words put `avalanche_burial` first.
    static let burialWords = ["avalanche", "avalanched", "buried", "under the snow"]
    static let negators: Set<String> = ["no", "not", "never", "without", "isn't", "wasn't"]
    static let negationExempt: Set<String> = ["cpr", "unresponsive_breathing"]

    /// first-aid/README.md normalising: lower case, straight apostrophes, other punctuation to spaces.
    static func words(_ text: String) -> [String] {
        let straight = text.lowercased().replacingOccurrences(of: "\u{2019}", with: "'")
            .replacingOccurrences(of: "\u{2018}", with: "'")
        let cleaned = String(straight.map { $0.isLetter || $0.isNumber || $0 == "'" ? $0 : " " })
        return cleaned.split(separator: " ").map(String.init)
    }

    static func contains(_ words: [String], any phrases: [String]) -> Bool {
        phrases.contains { phrase in
            let p = Self.words(phrase)
            guard !p.isEmpty, p.count <= words.count else { return false }
            return (0...(words.count - p.count)).contains { Array(words[$0..<$0 + p.count]) == p }
        }
    }

    /// The first-aid cards whose `injury_keywords` phrases are in the words: longest phrase first, whole words,
    /// a phrase after a negating word skipped (except cpr / unresponsive_breathing) but still blanked, ordered by
    /// `injury_keyword_priority`.
    static func injuryCards(in words: [String], pack: JSONValue) -> [String] {
        guard let table = pack["injury_keywords"]?.objectValue, !words.isEmpty else { return [] }
        let phrases = table.flatMap { member in
            (member.value.arrayValue ?? []).compactMap(\.stringValue).map { (card: member.key, text: $0, words: Self.words($0)) }
        }.filter { !$0.words.isEmpty }.sorted { $0.text.count > $1.text.count }
        var blanked = [Bool](repeating: false, count: words.count)
        var found = Set<String>()
        for phrase in phrases {
            let n = phrase.words.count
            var i = 0
            while i + n <= words.count {
                guard !blanked[i..<i + n].contains(true), Array(words[i..<i + n]) == phrase.words else { i += 1; continue }
                let negated = i > 0 && negators.contains(words[i - 1]) && !negationExempt.contains(phrase.card)
                for k in i..<i + n { blanked[k] = true }
                if !negated { found.insert(phrase.card) }
                i += n
            }
        }
        let priority = RescueCards.strings(pack["injury_keyword_priority"])
        return found.sorted { (priority.firstIndex(of: $0) ?? .max, $0) < (priority.firstIndex(of: $1) ?? .max, $1) }
    }
}
