import Foundation
import SummitContract

/// Shared pieces of the knowledge lookups: the fixed honest sentence, the wording guard for cards, and the
/// spoken form of the Swiss emergency numbers. Every sentence the lookups speak comes from a pack entry or from
/// the fixed lines here; nothing is generated.
enum KnowledgeText {
    /// Said when no stored entry answers the request (also for `other` topics). Fixed text, never model text.
    static let noStoredAnswer =
        "I have no stored advice for that. Check with a guide, or in an emergency call Rega on 1 4 1 4 or 1 1 2."

    /// Said before a gear fix whose entry has `status: no_reliable_substitute` and whose own summary does not
    /// already say so (gear-fixes README, lookup rule 4).
    static let noReliableSubstitute = "There is no reliable field substitute for this."
    /// Said before an entry with `status: no_reliable_source` that does not already say so (SCHEMA.md).
    static let noReliableSource = "There is no reliable source for this. Turn back or call for help."

    /// The Swiss numbers the packs name (SCHEMA rule 4), longest first so 1414 is not read as 14 + 14.
    private static let phoneNumbers = ["1414", "112", "144"]

    /// Screen text ("call Rega 1414 or 112") in the spoken form the packs use ("1 4 1 4", "1 1 2"), SCHEMA rule 6.
    /// Only the Swiss emergency numbers change; other figures ("10 metres") stay as written.
    static func spokenNumbers(_ text: String) -> String {
        var out = text
        for number in phoneNumbers {
            let pattern = "(?<![0-9])\(number)(?![0-9])"
            out = out.replacingOccurrences(of: pattern, with: Spoken.digits(number), options: .regularExpression)
        }
        return out
    }

    /// True when the text already tells the user to call one of the Swiss emergency numbers.
    static func saysToCall(_ text: String) -> Bool {
        phoneNumbers.contains { text.contains(Spoken.digits($0)) }
    }

    /// Joins stored sentences into one spoken answer.
    static func join(_ parts: [String]) -> String {
        parts.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty }.joined(separator: " ")
    }

    /// A card with the team's wording rule applied to everything it shows except source titles (which may
    /// contain "safety"; SCHEMA rule 1): a summary that breaks the rule becomes the neutral line, a step that
    /// breaks it is left out.
    static func checked(_ card: InfoCard, extraSteps: [String] = [], stepsFirst: [String] = []) -> InfoCard {
        let steps = (stepsFirst + card.steps + extraSteps).filter { Wording.violations(in: $0).isEmpty }
        let title = Wording.violations(in: card.title).isEmpty ? card.title : card.kind
        return InfoCard(kind: card.kind, title: title, summary: Wording.check(card.summary), steps: steps,
                        sources: card.sources, asOf: card.asOf)
    }

    /// Lines of a string-array field, for fields `ContentPacks.card` does not show (`key_facts`, `recognise`).
    static func strings(_ entry: JSONValue, _ key: String) -> [String] {
        entry[key]?.arrayValue?.compactMap(\.stringValue) ?? []
    }

    /// The entry's `uncertainty` (what the app cannot know), which every pack README asks to show and
    /// `ContentPacks.card` leaves out. Empty when the entry has none.
    static func uncertaintyLine(_ entry: JSONValue) -> [String] {
        guard let text = entry["uncertainty"]?.stringValue, !text.isEmpty else { return [] }
        return ["Limits: \(text)"]
    }

    /// An avalanche problem's `where_when` object (`where`, `when` strings), shown on screen (avalanche README).
    static func whereWhenLines(_ entry: JSONValue) -> [String] {
        guard let whereWhen = entry["where_when"] else { return [] }
        return [("Where", "where"), ("When", "when")].compactMap { label, key in
            whereWhen[key]?.stringValue.map { "\(label): \($0)" }
        }
    }

    /// The answer when nothing is stored: the fixed sentence and no card.
    static var honestOutput: ToolOutput { ToolOutput(spoken: noStoredAnswer) }
}
