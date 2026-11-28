import Foundation
import SummitContract
import SummitTools
import Testing
// SummitToolsTests does not link SummitVision yet (Package.swift). Once the integrator adds "SummitVision" to its
// dependencies and defines SUMMIT_VISION_IN_TOOLS_TESTS (or deletes these two guards), the InterpreterInput test runs.
#if SUMMIT_VISION_IN_TOOLS_TESTS
import SummitVision
#endif

@Suite struct HazardToolsTests {
    static let tools = HazardTools()

    static func call(_ hazard: String, _ level: String, _ action: String, rerouteTo: String? = nil) -> ToolCall {
        var arguments = [JSONMember("hazard", .string(hazard)), JSONMember("level", .string(level)),
                         JSONMember("action", .string(action))]
        if let rerouteTo { arguments.append(JSONMember("reroute_to", .string(rerouteTo))) }
        return ToolCall(name: "assess_hazards", arguments: arguments)
    }

    /// The hazard enum of assess_hazards in shared/tools.json.
    static func hazardEnum() throws -> [String] {
        let schema = try ToolSchema(contentsOf: ToolPaths.repo.appending(path: "shared/tools.json"))
        let tool = try #require(schema.tool(named: "assess_hazards"))
        return try #require(tool.parameters["hazard"]?.allowed).compactMap(\.stringValue)
    }

    static func card(_ output: ToolOutput) throws -> InfoCard {
        let cards = output.actions.compactMap { action -> InfoCard? in
            if case .card(let card) = action { return card }
            return nil
        }
        return try #require(cards.count == 1 ? cards.first : nil)
    }

    static func allText(_ output: ToolOutput) throws -> [String] {
        let card = try card(output)
        return [output.spoken, card.title, card.summary] + card.steps
    }

    /// Words that would read as an all-clear.
    static let allClear = ["all clear", "no danger", "no risk", "nothing to worry", "you can go", "is clear"]

    @Test(.enabled(if: ToolPaths.hasContent)) func everyHazardGivesACard() async throws {
        let hazards = try Self.hazardEnum()
        #expect(hazards.count == 12)
        for hazard in hazards {
            let level = hazard == "none" ? "none_seen" : "avoid"
            let call = Self.call(hazard, level, hazard == "none" ? "continue_with_care" : "turn_back")
            let output = try await Self.tools.run(call, context: ToolPaths.context())
            #expect(output.spoken == "", "the page speaks \(hazard)")
            #expect(output.actions.first == .map(call), "the page still runs \(hazard)")
            let card = try Self.card(output)
            #expect(card.kind == "hazard")
            if hazard == "none" {
                #expect(card.summary == Wording.noHazardRecognised)
            } else {
                let stored = try #require(try ToolPaths.data.packs.entry(.hazards, id: hazard), "pack entry \(hazard)")
                #expect(card.title == stored["title"]?.stringValue, "\(hazard) card from hazards.json")
                #expect(!card.summary.isEmpty && !card.sources.isEmpty)
                #expect(card.steps.first == "Turn back.")
            }
        }
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func noneSeenIsNeverAnAllClear() async throws {
        let calls = [Self.call("none", "none_seen", "continue_with_care"),
                     Self.call("crevasse", "none_seen", "continue_with_care"),
                     Self.call("none", "caution", "continue_with_care")]
        for call in calls {
            let output = try await Self.tools.run(call, context: ToolPaths.context())
            let card = try Self.card(output)
            #expect(card.title == HazardTools.noHazardTitle && card.summary == Wording.noHazardRecognised)
            for text in try Self.allText(output) {
                let lower = text.lowercased()
                #expect(!Self.allClear.contains { lower.contains($0) }, "all-clear wording: \(text)")
            }
            #expect(!Self.tools.reroute(for: call, cameFrom: "Zermatt").shouldReroute)
        }
    }

    @Test func markerIs150MetresAlongTheHeading() throws {
        let start = FixedLocation.hornliHut.position
        let marker = try #require(Self.tools.markerPoint(from: start))
        let from = (lat: start.latitude, lon: start.longitude)
        #expect(abs(Geo.distanceM(from, marker) - 150) < 0.5)
        #expect(abs(Geo.bearingDeg(from, marker) - 225) < 0.5)
        let noHeading = Position(latitude: start.latitude, longitude: start.longitude)
        #expect(Self.tools.markerPoint(from: noHeading) == nil)
    }

    @Test func rerouteDecision() {
        let goAround = Self.tools.reroute(for: Self.call("crevasse", "avoid", "go_around", rerouteTo: "Matterhorn"),
                                          cameFrom: "Hörnli hut")
        #expect(goAround.shouldReroute && goAround.destination == "Matterhorn" && goAround.pageTracesIt)
        #expect(goAround.traceRouteCall == nil)

        let back = Self.tools.reroute(for: Self.call("rockfall", "avoid", "turn_back"), cameFrom: "Hörnli hut")
        #expect(back.shouldReroute && back.destination == "Hörnli hut" && !back.pageTracesIt)
        #expect(back.traceRouteCall?.name == "trace_route")
        #expect(back.traceRouteCall?["to"] == .string("Hörnli hut"))
        #expect(back.traceRouteCall?["avoid_marked_hazards"] == .bool(true))

        let nowhere = Self.tools.reroute(for: Self.call("cornice", "avoid", "turn_back"), cameFrom: nil)
        #expect(nowhere.shouldReroute && nowhere.destination == nil && nowhere.traceRouteCall == nil)

        let careful = Self.tools.reroute(for: Self.call("loose_moraine", "caution", "continue_with_care"),
                                         cameFrom: "Furi")
        #expect(!careful.shouldReroute && careful.destination == nil)
        #expect(!Self.tools.reroute(for: Self.call("whiteout_fog", "caution", "wait"), cameFrom: "Furi").shouldReroute)
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func wordingScan() async throws {
        let actions = ["continue_with_care", "go_around", "turn_back", "wait"]
        let levels = ["none_seen", "caution", "avoid"]
        var scanned = 0
        for hazard in try Self.hazardEnum() {
            for level in levels {
                for action in actions {
                    let call = Self.call(hazard, level, action, rerouteTo: action == "wait" ? nil : "Zermatt")
                    let output = try await Self.tools.run(call, context: ToolPaths.context())
                    for text in try Self.allText(output) {
                        #expect(Wording.violations(in: text).isEmpty, "\(hazard)/\(level)/\(action): \(text)")
                        scanned += 1
                    }
                }
            }
        }
        #expect(scanned > 500)
    }

    /// A context whose knowledge-pack folder is empty, so the missing-pack path always runs.
    static func contextWithoutPacks() throws -> ToolContext {
        let empty = FileManager.default.temporaryDirectory.appending(path: "summit-no-packs-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: empty, withIntermediateDirectories: true)
        let resources = SummitResources(root: ToolPaths.repo, contentDirectory: empty)
        return ToolContext(resources: resources, location: FixedLocation(FixedLocation.hornliHut.position))
    }

    @Test func missingPackIsAClearError() async throws {
        let context = try Self.contextWithoutPacks()
        do {
            _ = try await Self.tools.run(Self.call("crevasse", "avoid", "turn_back"), context: context)
            Issue.record("expected ToolError.dataMissing")
        } catch let error as ToolError {
            guard case .dataMissing(let file) = error else { Issue.record("wrong error \(error)"); return }
            #expect(file.contains("hazards/hazards.json"))
        }
        // The no-hazard card is fixed wording and still works without the pack.
        let output = try await Self.tools.run(Self.call("none", "none_seen", "continue_with_care"), context: context)
        let card = try Self.card(output)
        #expect(card.summary == Wording.noHazardRecognised && card.title == HazardTools.noHazardTitle)
        #expect(output.actions.first == .map(Self.call("none", "none_seen", "continue_with_care")))
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func hazardCardShowsWhatAPhotoCannotShow() async throws {
        // hazards/README.md: show photo_cannot_show next to every vision result, and the entry's uncertainty.
        for hazard in try Self.hazardEnum() where hazard != "none" {
            let output = try await Self.tools.run(Self.call(hazard, "caution", "go_around"), context: ToolPaths.context())
            let card = try Self.card(output)
            let entry = try #require(try ToolPaths.data.packs.entry(.hazards, id: hazard))
            let cannotShow = try #require(entry["photo_cannot_show"]?.arrayValue).compactMap(\.stringValue)
            #expect(!cannotShow.isEmpty, "\(hazard) has photo_cannot_show")
            for line in cannotShow {
                #expect(card.steps.contains("A photo cannot show: \(line)"), "\(hazard): \(line)")
            }
            let uncertainty = try #require(entry["uncertainty"]?.stringValue)
            #expect(card.steps.last == uncertainty, "\(hazard) uncertainty last")
            #expect(card.steps.first == "Go around it.")
            // Every stored step is on the card, in order, after the action.
            let storedSteps = try #require(entry["steps"]?.arrayValue).compactMap(\.stringValue)
            #expect(Array(card.steps[1...storedSteps.count]) == storedSteps, "\(hazard) stored steps")
        }
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func unknownActionUsesThePageWords() async throws {
        let output = try await Self.tools.run(Self.call("rockfall", "avoid", "sprint"), context: ToolPaths.context())
        #expect(try Self.card(output).steps.first == "Take care.")
        // A missing action takes the page's default, continue_with_care.
        let bare = ToolCall(name: "assess_hazards", arguments: [JSONMember("hazard", .string("rockfall")),
                                                                 JSONMember("level", .string("caution"))])
        #expect(try Self.card(try await Self.tools.run(bare, context: ToolPaths.context())).steps.first
            == "Continue with care.")
        // An id outside the pack falls back to the pack's own "other" entry.
        let odd = try await Self.tools.run(Self.call("yeti", "avoid", "turn_back"), context: ToolPaths.context())
        let other = try #require(try ToolPaths.data.packs.entry(.hazards, id: "other"))
        #expect(try Self.card(odd).title == other["title"]?.stringValue)
    }

    @Test func goAroundHeadsForTheGoalAndTurnBackForWhereTheUserCameFrom() {
        // go_around without reroute_to keeps heading for the goal, never back to where the user came from.
        let around = Self.tools.reroute(for: Self.call("crevasse", "avoid", "go_around"),
                                        cameFrom: "Hörnli hut", goal: "Matterhorn")
        #expect(around.shouldReroute && around.destination == "Matterhorn" && !around.pageTracesIt)
        #expect(around.traceRouteCall?["to"] == .string("Matterhorn"))
        // ... and with no goal there is nothing to trace.
        let aroundNoGoal = Self.tools.reroute(for: Self.call("crevasse", "avoid", "go_around"), cameFrom: "Hörnli hut")
        #expect(aroundNoGoal.shouldReroute && aroundNoGoal.destination == nil && aroundNoGoal.traceRouteCall == nil)

        let back = Self.tools.reroute(for: Self.call("rockfall", "avoid", "turn_back"),
                                      cameFrom: "Schwarzsee", goal: "Matterhorn")
        #expect(back.destination == "Schwarzsee")
        // "none", blank and my_position are not places a route can end at.
        for name in ["none", "  ", PlaceIndex.myPosition] {
            let r = Self.tools.reroute(for: Self.call("rockfall", "avoid", "turn_back"), cameFrom: name)
            #expect(r.destination == nil && r.traceRouteCall == nil, "\(name)")
        }
    }

    #if SUMMIT_VISION_IN_TOOLS_TESTS
    @Test func interpreterInputMatchesTheFormat() throws {
        // shared/specialists.json vision.input_format, with a three-line describer output.
        let specialists = try JSONValue.parse(contentsOf: ToolPaths.repo.appending(path: "shared/specialists.json"))
        let format = try #require(specialists["vision"]?["input_format"]?.stringValue)
        #expect(format == "said: <transcript>\nphoto: <describer output, its lines joined with ' | '>\n"
            + "near: <place>; goal: <place or none>; came from: <place or none>\navalanche danger today: <1-5>")

        let describer = "ground: snow on a glacier\nshapes: a dark crack across the snow\npeople: none\n"
        let input = InterpreterInput(said: "is this ok", description: describer, near: "Hörnli hut",
                                     goal: "Matterhorn", cameFrom: "Schwarzsee", dangerLevel: 3)
        #expect(input.rendered == """
            said: is this ok
            photo: ground: snow on a glacier | shapes: a dark crack across the snow | people: none
            near: Hörnli hut; goal: Matterhorn; came from: Schwarzsee
            avalanche danger today: 3
            """)

        let bare = InterpreterInput(said: nil, description: describer, near: nil, goal: nil, cameFrom: nil,
                                    dangerLevel: nil)
        #expect(bare.rendered.hasSuffix("near: unknown; goal: none; came from: none\navalanche danger today: unknown"))
        #expect(InterpreterInput(said: nil, description: "", near: nil, goal: nil, cameFrom: nil, dangerLevel: 7)
            .rendered.hasSuffix("avalanche danger today: unknown"))
        // The older text init still works and keeps only the level digit.
        #expect(InterpreterInput(said: "x", description: describer, near: "Furi", goal: nil, cameFrom: nil,
                                 avalancheDanger: "level_4_high").avalancheDanger == "4")
    }
    #endif
}
