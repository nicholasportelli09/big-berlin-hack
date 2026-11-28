import Foundation
@testable import SummitTools
import SummitContract
import Testing

/// The knowledge lookups on the real packs: every enum value of the four tools answers (stored text or the
/// fixed honest sentence), cards carry sources, and nothing breaks the wording rule.
@Suite(.enabled(if: ToolPaths.hasContent)) struct KnowledgeToolsTests {
    static let tools = ["get_hazard_advice": "hazard", "get_first_aid": "condition", "get_gear_fix": "item",
                        "get_alpine_info": "topic"]

    func run(_ name: String, _ args: [(String, String)]) async throws -> ToolOutput {
        let call = ToolCall(name: name, arguments: args.map { JSONMember($0.0, .string($0.1)) })
        try ToolPaths.resources.loadSchema().validate(call)
        return try await KnowledgeTools().run(call, context: ToolPaths.context())
    }

    func enumValues(_ tool: String, _ argument: String) throws -> [String] {
        let schema = try ToolPaths.resources.loadSchema()
        let values = try #require(schema.tool(named: tool)?.parameters[argument]?.allowed).compactMap(\.stringValue)
        #expect(!values.isEmpty, "\(tool).\(argument) has no enum")
        return values
    }

    func card(_ output: ToolOutput) -> InfoCard? {
        output.actions.compactMap { if case .card(let c) = $0 { return c } else { return nil } }.first
    }

    /// Spoken text and every shown line except source titles (SCHEMA rule 1 lets those contain "safety").
    func wordingViolations(_ output: ToolOutput) -> [String] {
        var texts = [output.spoken]
        if let c = card(output) { texts += [c.title, c.summary] + c.steps }
        return texts.filter { !Wording.violations(in: $0).isEmpty }
    }

    /// 1414, 112 or 144 written as one number: a voice would read "fourteen fourteen" (SCHEMA rule 6).
    func unspacedNumber(_ text: String) -> Bool {
        text.range(of: "(?<![0-9])(1414|112|144)(?![0-9])", options: .regularExpression) != nil
    }

    func checkAnswer(_ output: ToolOutput, _ label: String) {
        #expect(!output.spoken.trimmingCharacters(in: .whitespaces).isEmpty, "\(label): nothing spoken")
        #expect(wordingViolations(output).isEmpty, "\(label): \(wordingViolations(output))")
        #expect(!unspacedNumber(output.spoken), "\(label): number not digit by digit: \(output.spoken)")
        if let c = card(output) {
            #expect(!c.sources.isEmpty, "\(label): card without sources")
            #expect(!c.summary.isEmpty && !c.title.isEmpty, "\(label): empty card")
            // Every stored entry carries `uncertainty`, and the READMEs ask to show it.
            if c.kind != "rescue_numbers" {
                #expect(c.steps.contains { $0.hasPrefix("Limits: ") }, "\(label): uncertainty not shown")
            }
        } else {
            #expect(output.spoken == KnowledgeText.noStoredAnswer, "\(label): no card but not the honest sentence")
        }
    }

    @Test func toolNamesMatchSchema() throws {
        let schema = try ToolPaths.resources.loadSchema()
        for name in KnowledgeTools().toolNames { #expect(schema.tool(named: name) != nil, "\(name) not in tools.json") }
        #expect(Set(KnowledgeTools().toolNames) == Set(Self.tools.keys))
    }

    @Test func everyEnumValueAnswers() async throws {
        for (tool, argument) in Self.tools {
            for value in try enumValues(tool, argument) {
                let output = try await run(tool, [(argument, value)])
                checkAnswer(output, "\(tool)(\(value))")
                // Every value except get_alpine_info(other) has a stored entry today.
                if !(tool == "get_alpine_info" && value == "other") {
                    #expect(card(output) != nil, "\(tool)(\(value)) found no entry")
                }
            }
        }
    }

    @Test func everyGearItemAndProblemAnswers() async throws {
        let problems = try enumValues("get_gear_fix", "problem")
        for item in try enumValues("get_gear_fix", "item") {
            for problem in problems {
                let output = try await run("get_gear_fix", [("item", item), ("problem", problem)])
                checkAnswer(output, "get_gear_fix(\(item), \(problem))")
                #expect(card(output) != nil, "get_gear_fix(\(item), \(problem)) found no entry")
            }
        }
    }

    @Test func specificEntriesAreRead() async throws {
        let crevasse = try #require(try ToolPaths.data.packs.entry(.hazards, id: "crevasse"))
        let out = try await run("get_hazard_advice", [("hazard", "crevasse")])
        #expect(out.spoken == crevasse["spoken_summary"]?.stringValue)
        #expect(card(out)?.kind == "hazard" && card(out)?.title == "Crevasses")

        let level3 = try await run("get_alpine_info", [("topic", "level_3_considerable")])
        #expect(level3.spoken.hasPrefix("Danger level 3"))
        #expect(card(level3)?.kind == "avalanche_level")

        let signal = try await run("get_alpine_info", [("topic", "alpine_distress_signal")])
        #expect(signal.spoken.contains("six signals"))

        // The transceiver card includes the group check (USE_CASES); glacier gear reads the crevasse entry.
        let transceiver = try #require(card(try await run("get_alpine_info", [("topic", "avalanche_transceiver")])))
        #expect(transceiver.steps.contains { $0.lowercased().contains("group check") })
        let glacier = try await run("get_alpine_info", [("topic", "glacier_travel_gear")])
        #expect(glacier.spoken == crevasse["spoken_summary"]?.stringValue)

        let other = try await run("get_alpine_info", [("topic", "other")])
        #expect(other.spoken == KnowledgeText.noStoredAnswer && other.actions.isEmpty)
    }

    /// Items and the problems each has, straight from the pack (the examples follow the data as it grows).
    func gearProblems() throws -> [(item: String, problems: [String])] {
        let pack = try ToolPaths.data.packs.pack(.gearFixes)
        return (pack["entries"]?.arrayValue ?? []).compactMap { e in
            guard let id = e["id"]?.stringValue else { return nil }
            return (id, e["problems"]?.objectValue?.map(\.key) ?? [])
        }
    }

    @Test func gearFallbackChain() throws {
        let pack = try ToolPaths.data.packs.pack(.gearFixes)
        let items = try gearProblems()
        let others = items.first { $0.item == "other" }?.problems ?? []
        // 1. The pair itself, for every stored pair.
        for (item, problems) in items where item != "other" {
            for problem in problems {
                #expect(GearFixLookup.resolve(item: item, problem: problem, pack: pack)
                        == .init(item: item, problem: problem, choices: []), "\(item) \(problem)")
            }
        }
        // 2. damaged <-> broken, wherever the pack has one but not the other.
        for (item, problems) in items where item != "other" {
            if problems.contains("broken") && !problems.contains("damaged") {
                #expect(GearFixLookup.resolve(item: item, problem: "damaged", pack: pack)
                        == .init(item: item, problem: "broken", choices: []))
            }
            if problems.contains("damaged") && !problems.contains("broken") {
                #expect(GearFixLookup.resolve(item: item, problem: "broken", pack: pack)
                        == .init(item: item, problem: "damaged", choices: []))
            }
        }
        // 3. Neither: other.problems[problem], wherever an item lacks a problem that "other" has.
        for (item, problems) in items where item != "other" {
            for problem in others where !problems.contains(problem)
                && !(["broken", "damaged"].contains(problem) && (problems.contains("broken") || problems.contains("damaged"))) {
                #expect(GearFixLookup.resolve(item: item, problem: problem, pack: pack)
                        == .init(item: "other", problem: problem, choices: []), "\(item) \(problem)")
            }
        }
        // No problem named: the first stored problem, the rest as choices, in pack order.
        let carabiner = try #require(items.first { $0.item == "carabiner" })
        let first = try #require(GearFixLookup.resolve(item: "carabiner", problem: nil, pack: pack))
        #expect(first.item == "carabiner" && first.problem == carabiner.problems.first)
        #expect(first.choices == Array(carabiner.problems.dropFirst()))
    }

    @Test func gearAnswersSayWhatTheyAre() async throws {
        let items = try gearProblems()
        let others = items.first { $0.item == "other" }?.problems ?? []
        // Wherever the general advice is used, it says so (skipped when every item covers every problem).
        if let gap = items.first(where: { e in e.item != "other" && others.contains { !e.problems.contains($0)
            && !["broken", "damaged"].contains($0) } }),
           let problem = others.first(where: { !gap.problems.contains($0) && !["broken", "damaged"].contains($0) }) {
            let general = try await run("get_gear_fix", [("item", gap.item), ("problem", problem)])
            #expect(general.spoken.hasPrefix("General advice:"))
            #expect(card(general)?.title.hasPrefix("Other gear") == true)
        }
        let carabiner = try #require(items.first { $0.item == "carabiner" })
        let choices = try #require(card(try await run("get_gear_fix", [("item", "carabiner")])))
        let listed = carabiner.problems.dropFirst().map { $0.replacingOccurrences(of: "_", with: " ") }
        #expect(choices.steps.last == "Other problems stored for this item: \(listed.joined(separator: ", ")).")

        // Every no_reliable_substitute entry says so when spoken.
        let pack = try ToolPaths.data.packs.pack(.gearFixes)
        for item in pack["entries"]?.arrayValue ?? [] {
            for problem in GearFixLookup.problems(of: item) where problem.value["status"]?.stringValue != nil {
                let id = try #require(item["id"]?.stringValue)
                let out = try await run("get_gear_fix", [("item", id), ("problem", problem.key)])
                #expect(out.spoken.lowercased().contains("no reliable"), "\(id).\(problem.key): \(out.spoken)")
            }
        }
    }

    @Test func emergencyFirstAidTellsToCall() async throws {
        let pack = try ToolPaths.data.packs.pack(.firstAid)
        let emergencies = (pack["entries"]?.arrayValue ?? []).filter { $0["emergency"]?.boolValue == true }
        #expect(emergencies.count >= 10)
        for entry in emergencies {
            let id = try #require(entry["id"]?.stringValue)
            let out = try await run("get_first_aid", [("condition", id)])
            #expect(KnowledgeText.saysToCall(out.spoken), "\(id): \(out.spoken)")
            #expect(card(out)?.steps.first?.hasPrefix("Call for help if:") == true, "\(id): call lines not first")
        }
        let cpr = try await run("get_first_aid", [("condition", "cpr")])
        #expect(cpr.spoken.contains("call Rega 1 4 1 4 or 1 1 2"))
    }

    @Test func callLineIsSpokenWhenTheSummaryLacksIt() {
        #expect(KnowledgeText.spokenNumbers("Blood soaks through: call Rega 1414 or 112 now, or 144. 10 metres.")
                == "Blood soaks through: call Rega 1 4 1 4 or 1 1 2 now, or 1 4 4. 10 metres.")
        #expect(!KnowledgeText.saysToCall("Press hard on the wound."))
    }

    @Test func rescueNumbersAreSpokenDigitByDigit() async throws {
        let out = try await run("get_alpine_info", [("topic", "rescue_numbers")])
        #expect(out.spoken.contains("Rega, Swiss Air-Rescue: 1 4 1 4."))
        #expect(out.spoken.contains(": 1 1 2."))
        #expect(out.spoken.contains(": 1 4 4."))
        #expect(!out.spoken.contains("1414") && !out.spoken.contains("112") && !out.spoken.contains("144"))
        let c = try #require(card(out))
        #expect(c.kind == "rescue_numbers" && c.summary.contains("1414"))
        #expect(c.steps.contains { $0.hasPrefix("+41 333 333 333") })
        #expect(!c.sources.isEmpty)
    }

    @Test func missingOrUnknownArgumentsGetTheHonestSentence() async throws {
        let context = ToolPaths.context()
        for name in KnowledgeTools().toolNames {
            for args in [[], [JSONMember(Self.tools[name]!, .string("not_a_value"))]] {
                let out = try await KnowledgeTools().run(ToolCall(name: name, arguments: args), context: context)
                #expect(!out.spoken.isEmpty && wordingViolations(out).isEmpty, "\(name) \(args)")
                // get_gear_fix with an unknown item reads the `other` entry (gear README); the rest say the
                // fixed sentence and show no card.
                if name != "get_gear_fix" {
                    #expect(out.spoken == KnowledgeText.noStoredAnswer && out.actions.isEmpty, "\(name) \(args)")
                }
            }
        }
        let badProblem = try await KnowledgeTools().run(ToolCall(name: "get_gear_fix", arguments: [
            JSONMember("item", .string("carabiner")), JSONMember("problem", .string("melted"))]), context: context)
        #expect(badProblem.spoken == KnowledgeText.noStoredAnswer && badProblem.actions.isEmpty)
    }

    @Test func missingPackThrowsDataMissingWithFileName() async throws {
        let empty = FileManager.default.temporaryDirectory.appending(path: "summit-no-packs-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: empty, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: empty) }
        let context = ToolContext(resources: SummitResources(root: ToolPaths.repo, contentDirectory: empty),
                                  location: FixedLocation.hornliHut)
        let cases = [("get_hazard_advice", "hazard", "crevasse", "hazards/hazards.json"),
                     ("get_first_aid", "condition", "cpr", "first-aid/first_aid.json"),
                     ("get_gear_fix", "item", "rope", "gear-fixes/gear_fixes.json"),
                     ("get_alpine_info", "topic", "rescue_numbers", "emergency/emergency.json"),
                     ("get_alpine_info", "topic", "wind_slab", "avalanche/avalanche_problems.json")]
        for (tool, argument, value, file) in cases {
            let call = ToolCall(name: tool, arguments: [JSONMember(argument, .string(value))])
            do {
                _ = try await KnowledgeTools().run(call, context: context)
                Issue.record("\(tool)(\(value)) did not throw with no packs")
            } catch let ToolError.dataMissing(message) {
                #expect(message.contains(file), "\(tool): \(message)")
            }
        }
    }

    @Test func cardsShowTheFieldsTheReadmesAskFor() async throws {
        // Avalanche problems: `recognise` and `where_when` (avalanche README step 4).
        let windSlab = try #require(card(try await run("get_alpine_info", [("topic", "wind_slab")])))
        #expect(windSlab.steps.contains { $0.hasPrefix("Where: Lee slopes") })
        #expect(windSlab.steps.contains { $0.hasPrefix("When: ") })
        // Rescue numbers: `notes`, which hold the Italian-network caveat for Zermatt (emergency README).
        let numbers = try #require(card(try await run("get_alpine_info", [("topic", "rescue_numbers")])))
        let rega = try #require(numbers.steps.first { $0.hasPrefix("1414, ") })
        #expect(rega.contains("Italian network") && rega.contains("+41 333 333 333"))
        // First aid: uncertainty after the call lines and steps.
        let cpr = try #require(card(try await run("get_first_aid", [("condition", "cpr")])))
        #expect(cpr.steps.last?.hasPrefix("Limits: ") == true)
    }

    @Test func gearWithNoProblemSaysWhichProblemItReads() async throws {
        let out = try await run("get_gear_fix", [("item", "crampon")])
        let c = try #require(card(out))
        #expect(out.spoken.hasPrefix("\(c.title). "), "\(out.spoken)")
        #expect(c.title.hasSuffix(": broken"))
        // A named problem is read without the lead.
        let named = try await run("get_gear_fix", [("item", "crampon"), ("problem", "loose")])
        let fix = try #require(GearFixLookup.entry("crampon", in: try ToolPaths.data.packs.pack(.gearFixes))?["problems"]?["loose"])
        #expect(named.spoken == fix["spoken_summary"]?.stringValue)
    }
}
