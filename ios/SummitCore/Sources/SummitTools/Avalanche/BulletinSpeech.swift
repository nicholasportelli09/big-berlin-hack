import Foundation
import SummitContract

// The long form of the bulletin, following `avalanche/README.md` steps 1 to 4. The voice says the short form
// (`BulletinBrief.swift`) while a bulletin with a danger level is current, and this one in every other case. Every sentence is a bulletin field
// put into words, a pack `spoken_summary` / `title`, or one of the README's fixed lines. Step 5 (one concept per
// answer, each once a day) needs per-day state and is left to the caller.

extension BulletinStore {
    /// A spoken summary built only from bulletin fields and the avalanche packs. With a bulletin it always ends
    /// "As of <issue day and time>." Checked against the wording rules.
    public func spokenSummary(_ lookup: BulletinLookup) throws -> String {
        let packs = data.packs
        let noCurrent = try packs.entry(.avalancheConcepts, id: "no_current_bulletin")?["spoken_summary"]?.stringValue
        var parts: [String] = []
        switch lookup {
        case .outsideSLFRegions:
            parts = [BulletinWords.italianSide, noCurrent].compactMap { $0 }
            return Wording.check(parts.joined(separator: " "))
        case .noBulletin:
            parts = [BulletinWords.noBulletin, noCurrent].compactMap { $0 }
            return Wording.check(parts.joined(separator: " "))
        case .forecast(let f):
            let issued = BulletinDates.spoken(f.issuedAt)
            switch f.validity {
            case .expired:
                parts.append("Warning: this bulletin has expired. It was issued on \(issued). Conditions may have "
                             + "changed and the danger may now be higher.")
                parts += [noCurrent].compactMap { $0 }
                if let level = f.level { parts.append("The expired bulletin gave \(BulletinWords.levelPhrase(level)).") }
            case .notYetValid:
                parts.append("This bulletin is not valid yet: it applies from \(BulletinDates.spoken(f.validFrom)).")
                parts += [noCurrent].compactMap { $0 }
            case .valid:
                parts += try currentParts(f)
            }
            parts.append("As of \(issued).")
        }
        return Wording.check(parts.joined(separator: " "))
    }

    private func currentParts(_ f: AvalancheForecast) throws -> [String] {
        let packs = data.packs
        var parts: [String] = []
        let problems = BulletinWords.byDanger(f.problems)
        let whereText = problems.first.map(BulletinWords.where) ?? ""
        parts.append("SLF avalanche bulletin for \(f.regionName)\(whereText.isEmpty ? "" : ", \(whereText)").")
        guard let level = f.level else {
            if f.ratings.contains(where: { $0.value == "no_snow" }) { parts.append(BulletinWords.noSnow) }
            else { parts.append(BulletinWords.noRating) }
            return parts
        }
        // Step 3: every rating (elevation band, time of day) when there is more than one, then the highest.
        let rated = f.ratings.filter { $0.level != nil }
        if rated.count > 1 { parts.append("Danger levels: \(rated.map(BulletinWords.rating).joined(separator: "; ")).") }
        if let sub = f.subdivision, let words = BulletinWords.subdivision(sub) {
            parts.append("It is the \(words) of level \(level).")
        }
        let levelEntry = try packs.pack(.dangerLevels)["entries"]?.arrayValue?.first { $0["level"]?.intValue == level }
        if let summary = levelEntry?["spoken_summary"]?.stringValue { parts.append(summary) }
        parts += try problemParts(problems, headerWhere: whereText)
        return parts
    }

    /// Step 4: at most two problems read in full (title, its own aspects if they differ from the opening line, time
    /// of day, then the pack's `spoken_summary`); any further problem by title only.
    private func problemParts(_ problems: [BulletinProblem], headerWhere: String) throws -> [String] {
        var parts: [String] = []
        var further: [String] = []
        for (i, p) in problems.enumerated() {
            let entry = try BulletinWords.problemEntry(p, packs: data.packs)
            let title = entry?["title"]?.stringValue ?? p.type.replacingOccurrences(of: "_", with: " ")
            guard i < 2 else { further.append(title); continue }
            let ownWhere = BulletinWords.where(p)
            let extras = [ownWhere == headerWhere || ownWhere.isEmpty ? nil : ownWhere,
                          BulletinWords.period(p.timePeriod)].compactMap { $0 }
            let head = ([title] + extras).joined(separator: ", ")
            let summary = entry?["spoken_summary"]?.stringValue
            parts.append("Avalanche problem: \(head).\(summary.map { " \($0)" } ?? "")")
        }
        if !further.isEmpty {
            parts.append("Also \(BulletinWords.list(further)); the details are on screen.")
        }
        return parts
    }
}

// MARK: - Words

enum BulletinWords {
    // Fixed lines from avalanche/README.md (step 1 and the mapping notes), word for word.
    static let italianSide = "This place is in Italy. The Swiss SLF bulletin does not cover it; the Aosta Valley "
        + "avalanche bulletin does, and Summit does not have it."
    static let noBulletin = "There is no current SLF avalanche bulletin for this area."
    static let noRating = "The bulletin gives no danger level for this area. That does not mean there is no "
        + "avalanche danger: after fresh snow, wind or strong warming, slopes high up and on glaciers can still slide."
    static let noSnow = "The bulletin reports little or no snow here. That does not mean there is no avalanche "
        + "danger: snow higher up can still slide."

    static let values = ["low", "moderate", "considerable", "high", "very_high"]

    static func level(_ value: String) -> Int? { values.firstIndex(of: value).map { $0 + 1 } }

    static func levelPhrase(_ level: Int) -> String {
        "level \(level), \(values[level - 1].replacingOccurrences(of: "_", with: " "))"
    }

    static func subdivision(_ s: String) -> String? {
        ["minus": "lower part", "neutral": "middle", "plus": "upper part"][s]
    }

    /// README step 3 example: "in the morning", "later in the day"; all day says nothing.
    static func period(_ p: String) -> String? {
        ["earlier": "in the morning", "later": "later in the day"][p]
    }

    /// "level 2, moderate, below 2400 metres, in the morning".
    static func rating(_ r: BulletinDangerRating) -> String {
        var out = r.level.map(levelPhrase) ?? r.value.replacingOccurrences(of: "_", with: " ")
        if let low = r.lowerBoundM { out += ", above \(low) metres" }
        if let high = r.upperBoundM { out += ", below \(high) metres" }
        if let when = period(r.timePeriod) { out += ", \(when)" }
        return out
    }

    /// Highest `dangerRatingValue` first, bulletin order among equals and for problems without one.
    static func byDanger(_ problems: [BulletinProblem]) -> [BulletinProblem] {
        problems.enumerated().sorted { a, b in
            let la = a.element.level ?? 0, lb = b.element.level ?? 0
            return la != lb ? la > lb : a.offset < b.offset
        }.map(\.element)
    }

    static func problemPackID(_ type: String) -> String {
        switch type {
        case "no_distinct_avalanche_problem", "favourable_situation": return "no_distinct_problem"
        default: return type
        }
    }

    /// The pack entry for a problem: `avalanche_problems.json`, or the hazards card `cornice` for `cornices`
    /// (README mapping notes).
    static func problemEntry(_ p: BulletinProblem, packs: ContentPacks) throws -> JSONValue? {
        if p.type == "cornices" { return try packs.entry(.hazards, id: "cornice") }
        return try packs.entry(.avalancheProblems, id: p.packID)
    }

    /// An aspect code in words; nil for anything else (CAAML also allows "n/a"), which is never read raw.
    static func aspect(_ a: String) -> String? {
        ["N": "north", "NE": "north-east", "E": "east", "SE": "south-east", "S": "south", "SW": "south-west",
         "W": "west", "NW": "north-west"][a.uppercased()]
    }

    /// "slopes facing north, north-east and west, above 2400 metres".
    static func `where`(_ p: BulletinProblem) -> String {
        let aspects = p.aspects.compactMap(aspect)
        var out = aspects.isEmpty ? "" : "slopes facing \(list(aspects))"
        if let low = p.lowerBoundM { out += (out.isEmpty ? "" : ", ") + "above \(low) metres" }
        if let high = p.upperBoundM { out += (out.isEmpty ? "" : ", ") + "below \(high) metres" }
        return out
    }

    static func list(_ items: [String]) -> String {
        guard items.count > 1 else { return items.first ?? "" }
        return items.dropLast().joined(separator: ", ") + " and " + items.last!
    }
}
