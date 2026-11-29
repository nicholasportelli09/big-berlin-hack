import Foundation
import SummitContract

// What the voice says about a current bulletin: `data/content/avalanche/README.md`, "Spoken short form". The long form
// (`spokenSummary`, steps 1 to 4) takes about a minute. Only bulletin fields, pack sentences and the fixed lines below.

extension BulletinStore {
    /// Source, region and issue time first; then every rating, every problem in a sentence with its own slopes, height
    /// and time of day (listed together, the slopes of one would be heard for all), then what to do: one fixed line at
    /// levels 1 and 2, the level's whole pack advice from level 3 up. Without a current level (expired, not yet valid,
    /// no bulletin, Italy, no rating, no snow) nothing is shortened: `spokenSummary`.
    public func spokenBrief(_ lookup: BulletinLookup, now: Date) throws -> String {
        guard case .forecast(let f) = lookup, f.validity == .valid, let level = f.level else {
            return try spokenSummary(lookup)
        }
        var parts = ["SLF bulletin for \(f.regionName), issued \(BulletinBrief.day(f.issuedAt, now: now))."]
        if f.validUntil.timeIntervalSince(now) <= BulletinBrief.expirySoon {
            parts.append("It expires \(BulletinBrief.day(f.validUntil, now: now)).")
        }
        parts += BulletinBrief.ratings(f.ratings)
        parts += try BulletinBrief.problems(f.problems, packs: data.packs)
        parts += try advice(level: level, forecast: f)
        return Wording.check(parts.joined(separator: " "))
    }

    private func advice(level: Int, forecast f: AvalancheForecast) throws -> [String] {
        let problems = f.problems
        let noDistinct = problems.contains { $0.packID == BulletinBrief.noDistinctID }
        let entry = try data.packs.pack(.dangerLevels)["entries"]?.arrayValue?.first { $0["level"]?.intValue == level }
        // The no-distinct-problem text says "follow the danger level's advice in full", so that is read at any level.
        if level >= BulletinBrief.fullAdviceFromLevel || noDistinct, let summary = entry?["spoken_summary"]?.stringValue {
            // With several ratings the level stays in front of its advice: it must not be heard for another time or height.
            return [f.ratings.count == 1 ? BulletinBrief.withoutLevelName(summary) : summary]
        }
        let remote = problems.contains { $0.packID == "persistent_weak_layers" }
        let triggered = remote ? "Avalanches can be triggered, also from a distance." : "Avalanches can be triggered."
        return [triggered, level == 1 ? "Low is not no danger." : "Choose your route carefully."]
    }
}

enum BulletinBrief {
    static let noDistinctID = "no_distinct_problem"
    /// "Considerable" (3): from here up the voice reads the level's whole advice.
    static let fullAdviceFromLevel = 3
    /// A bulletin this close to its end says so.
    static let expirySoon: TimeInterval = 2 * 3600

    // MARK: ratings

    /// One sentence per rating: morning, all day, later; the higher level first within the same time. A rating without
    /// a level (no rating, no snow) is said with its fixed line, so the rest of the day is never heard as covering it.
    static func ratings(_ all: [BulletinDangerRating]) -> [String] {
        let order = ["earlier": 0, "all_day": 1, "later": 2]
        return all.enumerated().sorted { a, b in
            let pa = order[a.element.timePeriod] ?? 1, pb = order[b.element.timePeriod] ?? 1
            if pa != pb { return pa < pb }
            let la = a.element.level ?? 0, lb = b.element.level ?? 0
            return la != lb ? la > lb : a.offset < b.offset
        }.map { rating($0.element) }
    }

    /// "Danger moderate, upper part of level 2." / "Danger level 2, moderate, above 2400 metres, in the morning."
    static func rating(_ r: BulletinDangerRating) -> String {
        guard let level = r.level else {
            let scope = [r.lowerBoundM.map { "above \($0) metres" }, r.upperBoundM.map { "below \($0) metres" },
                         BulletinWords.period(r.timePeriod)].compactMap { $0 }
            let line = r.value == "no_snow" ? BulletinWords.noSnow : BulletinWords.noRating
            return scope.isEmpty ? line : "\(capitalised(scope.joined(separator: ", "))): \(line)"
        }
        let name = BulletinWords.values[level - 1].replacingOccurrences(of: "_", with: " ")
        var out = "Danger level \(level), \(name)"
        if let sub = r.subdivision.flatMap(BulletinWords.subdivision) { out = "Danger \(name), \(sub) of level \(level)" }
        if let low = r.lowerBoundM { out += ", above \(low) metres" }
        if let high = r.upperBoundM { out += ", below \(high) metres" }
        if let when = BulletinWords.period(r.timePeriod) { out += ", \(when)" }
        return out + "."
    }

    // MARK: problems

    /// One sentence per place and time of day, highest danger first: "Wind slab and persistent weak layers on slopes
    /// from west through north to east, above 2200 metres."
    static func problems(_ all: [BulletinProblem], packs: ContentPacks) throws -> [String] {
        guard !all.isEmpty else { return ["The bulletin names no slopes or avalanche problems."] }
        var groups: [(key: String, names: [String])] = []
        var noDistinct: [String] = []
        var unplaced: [String] = []
        for p in BulletinWords.byDanger(all) {
            let name = try problemName(p, packs: packs)
            let tail = tail(p)
            if p.packID == noDistinctID, let summary = try BulletinWords.problemEntry(p, packs: packs)?["spoken_summary"]?.stringValue {
                // Never "no distinct problem on <slopes>": these are the slopes the level is given for.
                noDistinct += [place(p).map { "The bulletin names \($0)\(when(p))." }, summary].compactMap { $0 }
            } else if place(p) == nil {
                unplaced.append("\(capitalised(name))\(when(p)): the bulletin gives no slopes or heights for it.")
            } else if let i = groups.firstIndex(where: { $0.key == tail }) {
                groups[i].names.append(name)
            } else {
                groups.append((tail, [name]))
            }
        }
        return groups.map { "\(capitalised(BulletinWords.list($0.names))) on \($0.key)." } + unplaced + noDistinct
    }

    /// "slopes facing south, below 2400 metres, later in the day".
    static func tail(_ p: BulletinProblem) -> String { (place(p) ?? "") + when(p) }

    static func when(_ p: BulletinProblem) -> String { BulletinWords.period(p.timePeriod).map { ", \($0)" } ?? "" }

    /// nil when the bulletin gives neither slopes nor heights (said as that: "the slopes it does not name" would be
    /// heard as every other slope).
    static func place(_ p: BulletinProblem) -> String? {
        let bounds = [p.lowerBoundM.map { "above \($0) metres" }, p.upperBoundM.map { "below \($0) metres" }].compactMap { $0 }
        let named = p.aspects.compactMap(BulletinWords.aspect)
        if named.isEmpty { return bounds.isEmpty ? nil : "slopes \(bounds.joined(separator: ", "))" }
        return ([arc(p.aspects) ?? "slopes facing \(BulletinWords.list(named))"] + bounds).joined(separator: ", ")
    }

    private static let ring = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

    /// Three to seven neighbouring aspects as "slopes from <first> through <middle> to <last>" (clockwise), all eight
    /// as "slopes of every aspect"; nil for anything else.
    static func arc(_ aspects: [String]) -> String? {
        let named = Set(aspects.map { $0.uppercased() })
        guard named.isSubset(of: Set(ring)) else { return nil }
        if named.count == ring.count { return "slopes of every aspect" }
        guard named.count >= 3,
              let start = ring.indices.first(where: { named.contains(ring[$0]) && !named.contains(ring[($0 + 7) % 8]) })
        else { return nil }
        let run = (0..<named.count).map { ring[(start + $0) % 8] }
        guard Set(run) == named, let first = BulletinWords.aspect(run[0]),
              let middle = BulletinWords.aspect(run[run.count / 2]), let last = BulletinWords.aspect(run[run.count - 1])
        else { return nil }
        return "slopes from \(first) through \(middle) to \(last)"
    }

    /// The pack title in running text, without the bracket: "persistent weak layers".
    static func problemName(_ p: BulletinProblem, packs: ContentPacks) throws -> String {
        let title = try BulletinWords.problemEntry(p, packs: packs)?["title"]?.stringValue
            ?? p.type.replacingOccurrences(of: "_", with: " ")
        return (title.split(separator: "(").first.map(String.init) ?? title).trimmingCharacters(in: .whitespaces).lowercased()
    }

    // MARK: words

    /// "Danger level 3, considerable: critical, with ..." -> "Critical, with ..." (the level was just said).
    static func withoutLevelName(_ summary: String) -> String {
        guard summary.hasPrefix("Danger level "), let colon = summary.firstIndex(of: ":") else { return summary }
        return capitalised(String(summary[summary.index(after: colon)...]).trimmingCharacters(in: .whitespaces))
    }

    static func capitalised(_ s: String) -> String { s.prefix(1).uppercased() + s.dropFirst() }

    /// "today, 8 AM", "yesterday, 5 PM", else "Friday 27 November, 5 PM" (Swiss time).
    static func day(_ date: Date, now: Date) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "Europe/Zurich") ?? .current
        let full = BulletinDates.spoken(date)
        guard let comma = full.firstIndex(of: ",") else { return full }
        let days = calendar.dateComponents([.day], from: calendar.startOfDay(for: date), to: calendar.startOfDay(for: now)).day
        switch days {
        case 0: return "today" + full[comma...]
        case 1: return "yesterday" + full[comma...]
        default: return full
        }
    }
}
