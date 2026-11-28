import Foundation
import SummitContract
import SummitTools
import Testing

private struct NoGPSFix: LocationProvider {
    func current() async throws -> Position { throw ToolError.failed("no GPS fix") }
}

@Suite(.enabled(if: ToolPaths.hasContent)) struct EmergencyToolsTests {
    static let now = ISO8601DateFormatter().date(from: "2026-11-28T10:00:00Z")!
    static let demoSentence = "Emergency. My friend fell, he's conscious but his leg is broken, we're two people"
    static let demoCall = ToolCall(name: "create_emergency_report", arguments: [
        JSONMember("incident_type", .string("fall")), JSONMember("casualties", .int(1)),
        JSONMember("group_size", .int(2)), JSONMember("injury", .string("leg")), JSONMember("conscious", .bool(true)),
    ])
    static let incidents = ["fall", "avalanche", "injury", "illness", "lost", "stuck", "weather", "other"]

    let tool = EmergencyTools()

    static func context(gps: Bool = true, fresh: Bool = false, transcript: String? = nil) -> ToolContext {
        let hut = FixedLocation.hornliHut.position
        let position = fresh ? Position(latitude: hut.latitude, longitude: hut.longitude, elevationM: hut.elevationM,
                                        headingDeg: hut.headingDeg, accuracyM: hut.accuracyM, timestamp: now) : hut
        let location: LocationProvider = gps ? FixedLocation(position) : NoGPSFix()
        return ToolContext(resources: ToolPaths.resources, location: location, now: { now }, data: ToolPaths.data,
                           transcript: transcript)
    }

    static func call(_ incident: String, _ more: [JSONMember] = []) -> ToolCall {
        ToolCall(name: "create_emergency_report", arguments: [JSONMember("incident_type", .string(incident))] + more)
    }

    func report(_ call: ToolCall, _ context: ToolContext) async throws -> EmergencyReport {
        let out = try await tool.run(call, context: context)
        #expect(out.spoken == "")
        #expect(out.actions.count == 2 && out.actions.first == .map(call))
        guard case .emergency(let report)? = out.actions.last else { throw ToolError.failed("no emergency action") }
        return report
    }

    static func allCardIDs() throws -> Set<String> {
        let ids = { (pack: ContentPacks.Pack) in
            (try ToolPaths.data.packs.pack(pack)["entries"]?.arrayValue ?? []).compactMap { $0["id"]?.stringValue }
        }
        return Set(try ids(.firstAid) + ids(.emergency))
    }

    @Test func demoSentence() async throws {
        let r = try await report(Self.demoCall, Self.context(transcript: Self.demoSentence))
        let hut = FixedLocation.hornliHut.position
        let grid = Geo.lv95(lat: hut.latitude, lon: hut.longitude)
        #expect(r.position == hut && r.createdAt == Self.now && r.nearestPlace == "Hörnli hut")
        #expect(r.transcript == Self.demoSentence)
        #expect(r.lv95 == [grid.e, grid.n])

        let screenE = Geo.swissGrouped(grid.e).replacingOccurrences(of: "'", with: " ")
        let screenN = Geo.swissGrouped(grid.n).replacingOccurrences(of: "'", with: " ")
        #expect(r.readout.hasPrefix("This is an emergency call from the mountains. Position: latitude 45.98214 north, longitude 7.67695 east."))
        #expect(r.readout.contains("Swiss grid east \(screenE), north \(screenN)."))
        #expect(r.readout.contains("Accuracy about 5 metres, fixed at "))
        #expect(r.readout.contains("This position may be out of date. Altitude 3261 metres, near Hörnli hut."))
        #expect(r.readout.contains("What happened: a fall. Conscious: yes. Breathing: unknown."))
        #expect(r.readout.contains("People involved: 1 hurt, 2 in the group. Injuries: leg injury."))
        #expect(r.readout.hasSuffix("I repeat: latitude 45.98214 north, longitude 7.67695 east."))
        #expect(!r.readout.contains("{") && !r.readout.contains("}"))

        #expect(r.sms.contains("45.98214 N, 7.67695 E"))
        #expect(r.sms.contains("E \(Geo.swissGrouped(grid.e)), N \(Geo.swissGrouped(grid.n))"))
        #expect(r.sms.contains("Conscious: yes. Breathing: unknown.") && r.sms.contains("1 hurt, 2 in the group"))
        #expect(r.sms.hasSuffix("Caller's words: \"\(Self.demoSentence)\""))

        // "his leg is broken" -> the fracture card first, then the fall quick links.
        #expect(r.cards.first == "fracture")
        #expect(r.cards.contains("move_or_wait") && r.cards.contains("mark_position") && r.cards.contains("waiting_for_rescue"))
        let ids = try Self.allCardIDs()
        #expect(Set(r.cards).isSubset(of: ids) && Set(r.cards).count == r.cards.count)
    }

    @Test func onlyIncidentTypeWithGPS() async throws {
        let r = try await report(Self.call("fall"), Self.context(fresh: true))
        #expect(r.transcript == "" && r.lv95 != nil)
        #expect(r.readout.contains("latitude 45.98214 north") && !r.readout.contains("out of date"))
        #expect(r.readout.contains("Conscious: unknown. Breathing: unknown. People involved: unknown. Injuries: unknown."))
        #expect(!r.readout.contains("{") && !r.sms.contains("Caller's words"))
        #expect(r.cards.first == "other")  // first-aid fall list starts with the general card
    }

    @Test func onlyIncidentTypeWithoutGPS() async throws {
        let r = try await report(Self.call("lost"), Self.context(gps: false, transcript: "we are lost in the fog"))
        #expect(r.position == nil && r.lv95 == nil && r.nearestPlace == nil)
        #expect(r.readout.hasPrefix("This is an emergency call from the mountains. Position unknown: the phone has no GPS fix."))
        #expect(!r.readout.contains("latitude") && !r.readout.contains("Swiss grid") && !r.readout.contains("Accuracy"))
        #expect(!r.readout.contains("Conscious"))  // lost, nobody hurt
        #expect(r.readout.contains("Altitude unknown. What happened: we are lost."))
        #expect(!r.readout.contains("{"))
        #expect(r.sms.contains("Position unknown") && r.sms.hasSuffix("\"we are lost in the fog\""))
        #expect(r.cards.first == "hypothermia" && r.cards.contains("stuck_or_lost"))
        #expect(r.json["lat"] == .null && r.json["lv95"] == nil)
    }

    @Test func reportJSONHasTheContractKeys() async throws {
        let r = try await report(Self.demoCall, Self.context(transcript: Self.demoSentence))
        let keys = (r.json.objectValue ?? []).map(\.key)
        for key in ["created_at", "lat", "lon", "elevation_m", "accuracy_m", "lv95", "incident_type", "casualties",
                    "group_size", "injury", "conscious", "transcript"] {
            #expect(keys.contains(key), "\(key)")
        }
        #expect(!keys.contains("breathing"))  // only fields the user stated
        #expect(r.json["incident_type"] == .string("fall") && r.json["transcript"] == .string(Self.demoSentence))
        #expect(r.json["lv95"]?.arrayValue?.count == 2 && r.json["lat"] == .double(45.98214))
    }

    @Test func spokenReadoutReadsDigits() async throws {
        let context = Self.context(transcript: Self.demoSentence)
        let r = try await report(Self.demoCall, context)
        let spoken = try tool.spokenReadout(for: r, context: context)
        let grid = Geo.lv95(lat: 45.98214, lon: 7.67695)
        #expect(spoken.contains("latitude 4 5 point 9 8 2 1 4 north, longitude 7 point 6 7 6 9 5 east"))
        #expect(spoken.contains("Swiss grid east \(Spoken.digits(String(Int(grid.e.rounded())))), north \(Spoken.digits(String(Int(grid.n.rounded()))))."))
        #expect(!spoken.contains("{"))
    }

    @Test func cardRules() async throws {
        // Not breathing after an avalanche burial: rescue breaths card, burial search card before the rest.
        let buried = try await report(Self.call("avalanche", [JSONMember("injury", .string("buried")),
                                                              JSONMember("breathing", .bool(false))]), Self.context())
        #expect(buried.cards.first == "avalanche_victim")
        let burial = try #require(buried.cards.firstIndex(of: "avalanche_burial"))
        #expect(burial < (buried.cards.firstIndex(of: "move_or_wait") ?? .max))
        #expect(buried.readout.contains("Breathing: no.") && buried.readout.contains("Injuries: buried in snow."))

        let unconscious = try await report(Self.call("fall", [JSONMember("conscious", .bool(false))]), Self.context())
        #expect(unconscious.cards.first == "unresponsive_breathing")

        let notBreathing = try await report(Self.call("illness", [JSONMember("breathing", .bool(false))]), Self.context())
        #expect(notBreathing.cards.first == "cpr")

        // Crevasse words put the crevasse card first among the quick links, and name the fall.
        let crevasse = try await report(Self.call("fall"), Self.context(transcript: "my partner fell into a crevasse"))
        #expect(crevasse.readout.contains("What happened: a fall into a crevasse."))
        let fallIn = try #require(crevasse.cards.firstIndex(of: "crevasse_fall"))
        #expect(fallIn < (crevasse.cards.firstIndex(of: "move_or_wait") ?? .max))

        // A negated keyword does not pick its card.
        let arm = try await report(Self.call("injury", [JSONMember("injury", .string("arm"))]),
                                   Self.context(transcript: "no head injury, but he broke his arm"))
        #expect(arm.cards.first == "fracture" && !arm.cards.prefix(2).contains("head_injury"))
    }

    @Test func oddCountsNeverCrashOrBecomeFacts() async throws {
        let huge = try await report(Self.call("fall", [JSONMember("casualties", .double(1e30)),
                                                       JSONMember("group_size", .int(-1))]), Self.context())
        #expect(huge.readout.contains("People involved: unknown."))
        let typed = try await report(Self.call("fall", [JSONMember("casualties", .double(2)),
                                                        JSONMember("group_size", .string("3"))]), Self.context())
        #expect(typed.readout.contains("People involved: 2 hurt, 3 in the group."))
        let half = try await report(Self.call("fall", [JSONMember("casualties", .double(1.5))]), Self.context())
        #expect(half.readout.contains("People involved: unknown."))
    }

    @Test func farFromEveryPlaceSaysNoNearestPlace() async throws {
        let bern = Position(latitude: 46.948, longitude: 7.447, elevationM: 540, accuracyM: 5, timestamp: Self.now)
        let context = ToolContext(resources: ToolPaths.resources, location: FixedLocation(bern), now: { Self.now },
                                  data: ToolPaths.data)
        let r = try await report(Self.call("lost"), context)
        #expect(r.nearestPlace == nil && !r.readout.contains("near ") && !r.sms.contains("near "))
        #expect(r.readout.contains("Altitude 540 metres. What happened: we are lost."))
        let hut = try await report(Self.call("lost"), Self.context(fresh: true))
        #expect(hut.nearestPlace == "Hörnli hut")
    }

    @Test func registeredByName() {
        #expect(ToolRegistry([tool]).toolNames == ["create_emergency_report"])
    }

    @Test func wordingScan() async throws {
        var texts: [String] = []
        let ids = try Self.allCardIDs()
        for incident in Self.incidents {
            for gps in [true, false] {
                let context = Self.context(gps: gps, transcript: "help, we need a rescue")
                let r = try await report(Self.call(incident, [JSONMember("injury", .string("other"))]), context)
                texts += [r.readout, r.sms, try tool.spokenReadout(for: r, context: context)]
                #expect(!r.readout.contains("{") && !r.sms.contains("{"), "\(incident)")
                #expect(!r.cards.isEmpty && Set(r.cards).isSubset(of: ids), "\(incident)")
            }
        }
        let demo = try await report(Self.demoCall, Self.context(transcript: Self.demoSentence))
        texts += [demo.readout, demo.sms]
        for text in texts {
            #expect(Wording.violations(in: text).isEmpty, "\(text)")
            #expect(text != "Check the card on screen.")
        }
    }
}
