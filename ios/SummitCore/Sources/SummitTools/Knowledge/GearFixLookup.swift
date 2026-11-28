import Foundation
import SummitContract

/// `get_gear_fix(item, problem?)`, following the lookup order in `gear-fixes/README.md` and SCHEMA.md:
///
/// 1. `entries[item].problems[problem]`
/// 2. the same item's `broken` for `damaged`, or `damaged` for `broken`
/// 3. `entries["other"].problems[problem]` (general advice; its title says so)
///
/// With no problem, the item's first problem is read and the item's other problems are listed on the card as
/// choices. A `no_reliable_substitute` / `no_reliable_source` entry always says so in what is spoken.
enum GearFixLookup {
    static let otherItem = "other"

    /// Which stored entry answers this item and problem (nil = none, the honest sentence is said).
    struct Match: Equatable {
        let item: String
        let problem: String
        /// The item's other problems, offered as choices when the user named no problem.
        let choices: [String]
    }

    static func answer(item: String?, problem: String?, packs: ContentPacks) throws -> ToolOutput {
        let pack = try packs.pack(.gearFixes)
        guard let match = resolve(item: item, problem: problem, pack: pack),
              let itemEntry = entry(match.item, in: pack),
              let fix = problems(of: itemEntry).first(where: { $0.key == match.problem })?.value
        else { return KnowledgeText.honestOutput }

        let cardEntry = merged(itemEntry: itemEntry, problem: match.problem, fix: fix)
        let choiceLine = match.choices.isEmpty ? [] : ["Other problems stored for this item: "
            + match.choices.map(label).joined(separator: ", ") + "."]
        let base = KnowledgeTools.answer(kind: "gear_fix", entry: cardEntry, trailingSteps: choiceLine)
        // With no problem named, the voice first says which stored problem it is reading ("Crampons: broken."),
        // so the advice for one problem is not taken for another.
        let lead = problem == nil ? (cardEntry["title"]?.stringValue).map { ["\($0)."] } ?? [] : []
        return ToolOutput(spoken: KnowledgeText.join(lead + [spoken(for: fix)]), actions: base.actions)
    }

    /// The lookup chain, without reading any text.
    static func resolve(item: String?, problem: String?, pack: JSONValue) -> Match? {
        let itemId = item.flatMap { entry($0, in: pack) != nil ? $0 : nil } ?? otherItem
        guard let itemEntry = entry(itemId, in: pack) else { return nil }
        let stored = problems(of: itemEntry).map(\.key)

        guard let problem else {
            guard let first = stored.first else { return nil }
            return Match(item: itemId, problem: first, choices: Array(stored.dropFirst()))
        }
        if stored.contains(problem) { return Match(item: itemId, problem: problem, choices: []) }
        if let sibling = sibling(of: problem), stored.contains(sibling) {
            return Match(item: itemId, problem: sibling, choices: [])
        }
        if let other = entry(otherItem, in: pack), problems(of: other).contains(where: { $0.key == problem }) {
            return Match(item: otherItem, problem: problem, choices: [])
        }
        return nil
    }

    /// broken <-> damaged (README lookup rule 2).
    static func sibling(of problem: String) -> String? {
        switch problem {
        case "broken": return "damaged"
        case "damaged": return "broken"
        default: return nil
        }
    }

    /// The spoken sentence: the fix's own summary, with the honest status line first when the summary does not
    /// already say there is no reliable substitute or source.
    static func spoken(for fix: JSONValue) -> String {
        let summary = fix["spoken_summary"]?.stringValue ?? ""
        let saysNoReliable = summary.lowercased().contains("no reliable")
        switch fix["status"]?.stringValue {
        case "no_reliable_substitute" where !saysNoReliable:
            return KnowledgeText.join([KnowledgeText.noReliableSubstitute, summary])
        case "no_reliable_source" where !saysNoReliable:
            return KnowledgeText.join([KnowledgeText.noReliableSource, summary])
        default:
            return summary.isEmpty ? KnowledgeText.noStoredAnswer : summary
        }
    }

    /// The problem block as a card entry: the item's title plus the problem's name, the block's text and
    /// sources, so `ContentPacks.card` can lay it out.
    static func merged(itemEntry: JSONValue, problem: String, fix: JSONValue) -> JSONValue {
        let itemTitle = itemEntry["title"]?.stringValue ?? label(problem)
        var members = [JSONMember("title", .string("\(itemTitle): \(label(problem))"))]
        members += (fix.objectValue ?? []).filter { $0.key != "title" }
        return .object(members)
    }

    /// "wet_or_frozen" -> "wet or frozen" (the enum id, read as words).
    static func label(_ id: String) -> String { id.replacingOccurrences(of: "_", with: " ") }

    static func entry(_ id: String, in pack: JSONValue) -> JSONValue? {
        pack["entries"]?.arrayValue?.first { $0["id"]?.stringValue == id }
    }

    /// The item's problems in stored order (`problems` is an object keyed by problem id).
    static func problems(of itemEntry: JSONValue) -> [JSONMember] {
        itemEntry["problems"]?.objectValue ?? []
    }
}
