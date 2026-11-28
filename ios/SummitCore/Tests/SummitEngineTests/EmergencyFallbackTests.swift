import Foundation
import SummitCore
import Testing

/// When the router says "emergency" and the specialist then fails, the emergency screen opens anyway, with only
/// what is known without the model.
@Suite(.enabled(if: PipelinePaths.hasPacks)) struct EmergencyFallback {
    typealias K = ScriptedModel.Key
    static let said = "my friend fell into a crevasse and he is not moving"

    /// Answers the router, then throws for every specialist.
    struct BrokenSpecialist: LanguageModel {
        let label: String
        let error: any Error
        func generate(_ request: GenerationRequest) async throws -> GenerationResult {
            guard request.role == .router else { throw error }
            return GenerationResult(text: label)
        }
    }
    struct OutOfMemory: Error {}
    struct NoFix: LocationProvider {
        func current() async throws -> Position { throw LocationError.noFix(timeoutS: 5) }
    }

    func plan(_ model: LanguageModel, location: LocationProvider = FixedLocation.hornliHut) async throws -> TurnPlan {
        try await SummitPipeline(model: model, describer: FakeDescriber(text: ""), resources: PipelinePaths.resources,
                                 location: location).handle(transcript: Self.said)
    }

    func expectMinimalReport(_ plan: TurnPlan) throws {
        #expect(plan.pageCalls.map(\.name) == ["create_emergency_report"])
        #expect(plan.sentence == nil)  // the page's emergency screen speaks, not "did not get that"
        let call = try #require(plan.pageCalls.first)
        #expect(call.arguments == [JSONMember("incident_type", .string("other"))])  // nothing guessed
        let report = try #require(plan.emergency)
        #expect(report.transcript == Self.said)
        #expect(report.sms.contains(Self.said))
        #expect(report.sms.contains("Injuries: unknown"))
        #expect(report.cards.contains("crevasse_fall"))  // from the user's own words
        #expect(Wording.violations(in: report.readout).isEmpty)
        #expect(plan.trace.contains { $0.stage == "emergency.fallback" })
        #expect(throws: Never.self) { try PipelinePaths.resources.loadSchema().validate(call) }
    }

    @Test(arguments: [
        "<tool_call>\n<function=create_emergency_report>",                                             // cut off
        ScriptedModel.toolCall("create_emergency_report", [("incident_type", "crevasse")]),            // not in the enum
        ScriptedModel.toolCall("create_emergency_report", [("casualties", "1")]),                      // required field missing
        ScriptedModel.toolCall("fly_to", [("place", "Zermatt")]),                                      // another tool
        Wording.cannotHelp, "", "I am sorry to hear that.",                                            // no call
    ])
    func badOutputStillOpensTheScreen(_ output: String) async throws {
        let model = ScriptedModel(answers: [K(.router, Self.said): "emergency", K(.emergency, Self.said): output])
        try expectMinimalReport(try await plan(model))
    }

    @Test func aModelErrorStillOpensTheScreen() async throws {
        let plan = try await plan(BrokenSpecialist(label: "emergency", error: OutOfMemory()))
        try expectMinimalReport(plan)
        #expect(plan.emergency?.lv95 != nil)
    }

    @Test func withoutGPSItSaysThePositionIsUnknown() async throws {
        let plan = try await plan(BrokenSpecialist(label: "emergency", error: OutOfMemory()), location: NoFix())
        try expectMinimalReport(plan)
        #expect(plan.emergency?.position == nil && plan.emergency?.sms.contains("Position unknown") == true)
    }

    @Test func aCancelledTurnOpensNothing() async throws {
        let plan = try await plan(BrokenSpecialist(label: "emergency", error: CancellationError()))
        #expect(plan.steps.isEmpty && plan.emergency == nil)
    }

    @Test(arguments: ["controller", "knowledge"])
    func otherSpecialistsOpenNothing(_ label: String) async throws {
        let plan = try await plan(BrokenSpecialist(label: label, error: OutOfMemory()))
        #expect(plan.steps.isEmpty && plan.emergency == nil)
        #expect(plan.sentence == Wording.didNotUnderstand)
    }
}

/// What the app copies into its own `ToolCall` (arguments `[String: Any]`).
@Suite struct PageArguments {
    @Test func plainSwiftValues() throws {
        let call = ToolCall(name: "x", arguments: [
            JSONMember("place", .string("Hörnli hut")), JSONMember("visible", .bool(true)), JSONMember("count", .int(2)),
            JSONMember("slope", .double(27.5)), JSONMember("list", .array([.int(1), .string("a")])),
            JSONMember("nested", .object([JSONMember("k", .bool(false))]))])
        let args = call.pageArguments
        #expect(args["place"] as? String == "Hörnli hut")
        #expect(args["count"] as? Int == 2 && args["slope"] as? Double == 27.5)
        // A boolean must reach the page as true / false, not 1 / 0.
        let json = String(decoding: try JSONSerialization.data(withJSONObject: args, options: .sortedKeys), as: UTF8.self)
        #expect(json == #"{"count":2,"list":[1,"a"],"nested":{"k":false},"place":"Hörnli hut","slope":27.5,"visible":true}"#)
    }
}
