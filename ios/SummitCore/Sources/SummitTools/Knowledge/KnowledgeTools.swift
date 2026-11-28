import Foundation
import SummitContract

/// The knowledge lookups the backend answers alone: `get_hazard_advice`, `get_first_aid`, `get_gear_fix` and
/// `get_alpine_info`. Each reads one stored, sourced entry from the knowledge packs (`data/content/SCHEMA.md`),
/// speaks its `spoken_summary` and shows it as a card. Nothing is spoken that the packs do not hold: a request no
/// entry answers gets the fixed honest sentence (`KnowledgeText.noStoredAnswer`), never an error.
///
/// A missing pack file throws `ToolError.dataMissing` with the file name (from `ContentPacks`).
public struct KnowledgeTools: ToolHandler {
    public let toolNames = ["get_hazard_advice", "get_first_aid", "get_gear_fix", "get_alpine_info"]

    public init() {}

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        let packs = context.data.packs
        let output: ToolOutput
        switch call.name {
        case "get_hazard_advice": output = try Self.hazard(call["hazard"]?.stringValue, packs: packs)
        case "get_first_aid": output = try Self.firstAid(call["condition"]?.stringValue, packs: packs)
        case "get_gear_fix":
            output = try GearFixLookup.answer(item: call["item"]?.stringValue, problem: call["problem"]?.stringValue,
                                              packs: packs)
        case "get_alpine_info": output = try AlpineInfoLookup.answer(topic: call["topic"]?.stringValue, packs: packs)
        default: throw ToolError.noHandler(call.name)
        }
        // Packs already write 1414 / 112 / 144 digit by digit in summaries; this guards a later pack edit.
        return ToolOutput(spoken: Wording.check(KnowledgeText.spokenNumbers(output.spoken)), actions: output.actions)
    }

    /// `get_hazard_advice(hazard)`: the hazards entry with that id (`other` has its own general entry).
    static func hazard(_ id: String?, packs: ContentPacks) throws -> ToolOutput {
        guard let id, let entry = try packs.entry(.hazards, id: id) else { return KnowledgeText.honestOutput }
        return answer(kind: "hazard", entry: entry)
    }

    /// `get_first_aid(condition)`: the first-aid card with that id. For an `emergency: true` card the answer
    /// must tell the user to call: every such summary does today; if one ever does not, the card's own first
    /// `call_for_help_if` line is added, numbers spoken digit by digit. The card shows `call_for_help_if` first
    /// (first-aid README).
    static func firstAid(_ id: String?, packs: ContentPacks) throws -> ToolOutput {
        guard let id, let entry = try packs.entry(.firstAid, id: id) else { return KnowledgeText.honestOutput }
        let summary = entry["spoken_summary"]?.stringValue ?? ""
        var spoken = summary
        if entry["emergency"]?.boolValue == true, !KnowledgeText.saysToCall(summary),
           let callLine = KnowledgeText.strings(entry, "call_for_help_if").first {
            spoken = KnowledgeText.join([summary, KnowledgeText.spokenNumbers(callLine)])
        }
        let base = ContentPacks.card(kind: "first_aid", entry: entry)
        let callLines = base.steps.filter { $0.hasPrefix("Call for help if:") }
        let reordered = InfoCard(kind: base.kind, title: base.title, summary: base.summary,
                                 steps: base.steps.filter { !$0.hasPrefix("Call for help if:") },
                                 sources: base.sources, asOf: base.asOf)
        let card = KnowledgeText.checked(reordered, extraSteps: KnowledgeText.uncertaintyLine(entry),
                                         stepsFirst: callLines)
        return spokenOrHonest(spoken, card: card)
    }

    /// The standard answer for one entry: its summary spoken, its card shown. The card lines are the standard
    /// ones, then `extraSteps`, the entry's `uncertainty`, then `trailingSteps`.
    static func answer(kind: String, entry: JSONValue, extraSteps: [String] = [],
                       trailingSteps: [String] = []) -> ToolOutput {
        let extra = extraSteps + KnowledgeText.uncertaintyLine(entry) + trailingSteps
        let card = KnowledgeText.checked(ContentPacks.card(kind: kind, entry: entry), extraSteps: extra)
        return spokenOrHonest(entry["spoken_summary"]?.stringValue ?? "", card: card)
    }

    /// An entry with an empty summary still shows its card, and the voice says the fixed sentence.
    static func spokenOrHonest(_ spoken: String, card: InfoCard) -> ToolOutput {
        let text = spoken.trimmingCharacters(in: .whitespacesAndNewlines)
        return ToolOutput(spoken: text.isEmpty ? KnowledgeText.noStoredAnswer : text, actions: [.card(card)])
    }
}
