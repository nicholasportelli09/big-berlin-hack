import Foundation
import SummitCore
import Testing

enum PipelinePaths {
    static let repo = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
    static let resources = SummitResources(root: repo)
    static let hasPacks = FileManager.default.fileExists(atPath: repo.appending(path: "data/content/hazards/hazards.json").path)
}

struct FakeDescriber: ImageDescriber {
    let text: String
    func describe(_ image: Data) async throws -> String { text }
}

/// The turn logic with a scripted model: which steps go to the page, which the backend answers, what is said.
@Suite(.enabled(if: PipelinePaths.hasPacks)) struct PipelineRouting {
    typealias K = ScriptedModel.Key

    func pipeline(_ answers: [K: String], describer: String = "ground: snow\nshapes: none\npeople: none") throws
        -> SummitPipeline {
        try SummitPipeline(model: ScriptedModel(answers: answers), describer: FakeDescriber(text: describer),
                           resources: PipelinePaths.resources, location: FixedLocation.hornliHut)
    }

    @Test func mapCommandGoesToThePage() async throws {
        let p = try pipeline([K(.router, "fly to the hornli hut"): "controller",
                              K(.controller, "fly to the hornli hut"): ScriptedModel.toolCall("fly_to", [("place", "Hörnli hut")])])
        let plan = await p.handle(transcript: "fly to the hornli hut")
        #expect(plan.pageCalls.map(\.name) == ["fly_to"])
        #expect(plan.sentence == nil)  // the page says "Hörnli hut, 3261 m."
    }

    @Test func firstAidIsAnsweredHereFromThePack() async throws {
        let said = "my friend twisted his ankle what do i do"
        let p = try pipeline([K(.router, said): "knowledge",
                              K(.knowledge, said): ScriptedModel.toolCall("get_first_aid", [("condition", "sprain")])])
        let plan = await p.handle(transcript: said)
        #expect(plan.pageCalls.isEmpty)
        #expect(plan.cards.first?.kind == "first_aid" || plan.cards.isEmpty == false)
        let sentence = try #require(plan.sentence)
        #expect(!sentence.isEmpty && Wording.violations(in: sentence).isEmpty)
    }

    @Test func mapAndQuestionInOneSentence() async throws {
        let said = "fly to zermatt and whats the avalanche danger there"
        let p = try pipeline([K(.router, said): "controller knowledge",
                              K(.controller, said): ScriptedModel.toolCall("fly_to", [("place", "Zermatt")]),
                              K(.knowledge, said): ScriptedModel.toolCall("get_avalanche_forecast", [("place", "Zermatt")])])
        let plan = await p.handle(transcript: said)
        #expect(plan.pageCalls.map(\.name) == ["fly_to", "get_avalanche_forecast"])
        // "issued" while the stored bulletin is current, "As of" in the long form after that.
        #expect(plan.sentence.map { $0.contains("issued") || $0.contains("As of") } == true)  // the bulletin summary, spoken by the backend
    }

    @Test func offTopicGetsTheFixedSentence() async throws {
        let plan = await try pipeline([K(.router, "what is fifty plus fifty"): "none"]).handle(transcript: "what is fifty plus fifty")
        #expect(plan.steps.isEmpty)
        #expect(plan.sentence == Wording.cannotHelp)
    }

    @Test func emergencyBuildsTheReportAndOpensTheScreen() async throws {
        let said = "my friend fell he is awake but his leg is broken there are two of us"
        let p = try pipeline([K(.router, said): "emergency",
                              K(.emergency, said): ScriptedModel.toolCall("create_emergency_report", [
                                  ("incident_type", "fall"), ("casualties", "1"), ("group_size", "2"), ("injury", "leg"),
                                  ("conscious", "True")])])
        let plan = await p.handle(transcript: said)
        #expect(plan.pageCalls.map(\.name) == ["create_emergency_report"])
        let report = try #require(plan.emergency)
        #expect(report.transcript == said && report.lv95 != nil && !report.readout.isEmpty)
    }

    @Test func badModelOutputIsNotAction() async throws {
        let p = try pipeline([K(.router, "fly to the moon"): "controller",
                              K(.controller, "fly to the moon"): ScriptedModel.toolCall("fly_to", [("place", "the moon")])])
        let plan = await p.handle(transcript: "fly to the moon")
        #expect(plan.steps.isEmpty)
        #expect(plan.sentence == Wording.didNotUnderstand)
    }

    @Test func aFailedSecondHalfKeepsTheFirst() async throws {
        let said = "fly to zermatt and fix my thing"
        let p = try pipeline([K(.router, said): "controller knowledge",
                              K(.controller, said): ScriptedModel.toolCall("fly_to", [("place", "Zermatt")]),
                              K(.knowledge, said): "<tool_call>\n<function=get_gear_fix>"])  // broken output
        let plan = await p.handle(transcript: said)
        #expect(plan.pageCalls.map(\.name) == ["fly_to"])
        #expect(plan.sentence == nil)  // the page's "Zermatt, 1618 m." is the answer, not "did not get that"
    }

    @Test func twoSpecialistsWithNothingToDoStillAnswer() async throws {
        let said = "hmm well you know"
        let p = try pipeline([K(.router, said): "controller knowledge",
                              K(.controller, said): Wording.cannotHelp, K(.knowledge, said): Wording.cannotHelp])
        let plan = await p.handle(transcript: said)
        #expect(plan.steps.isEmpty && plan.sentence == Wording.cannotHelp)
    }

    @Test func noGPSStillDrawsTheBulletinAndSaysWhy() async throws {
        struct NoFix: LocationProvider { func current() async throws -> Position { throw LocationError.noFix(timeoutS: 5) } }
        let said = "whats the avalanche danger here"
        let p = try SummitPipeline(model: ScriptedModel(answers: [
            K(.router, said): "knowledge",
            K(.knowledge, said): ScriptedModel.toolCall("get_avalanche_forecast", [("place", "my_position")])]),
            describer: FakeDescriber(text: ""), resources: PipelinePaths.resources, location: NoFix())
        let plan = await p.handle(transcript: said)
        #expect(plan.pageCalls.map(\.name) == ["get_avalanche_forecast"])
        #expect(plan.sentence == LocationError.noFix(timeoutS: 5).spoken)
    }

    @Test func visionWithoutAPhotoOpensTheCamera() async throws {
        let plan = await try pipeline([K(.router, "is that a crevasse"): "vision"]).handle(transcript: "is that a crevasse")
        #expect(plan.pageCalls.map(\.name) == ["analyze_camera"])
    }

    @Test func photoIsAssessedWithTheRightInterpreterInput() async throws {
        let description = "ground: snow and ice\nshapes: a crack or slot\npeople: none"
        // The scripted interpreter answers only if the input matches the format exactly.
        let expected = InterpreterInput(said: "is that a crevasse", description: description, near: "Hörnli hut",
                                        goal: "Matterhorn", cameFrom: "Schwarzsee", avalancheDanger: "unknown").rendered
        let p = try pipeline([K(.vision, expected): ScriptedModel.toolCall("assess_hazards", [
            ("hazard", "crevasse"), ("level", "avoid"), ("action", "turn_back")])], describer: description)
        let plan = await p.assess(photo: Data([0xFF]), said: "is that a crevasse", goal: "Matterhorn", cameFrom: "Schwarzsee")
        let call = try #require(plan.pageCalls.first)
        #expect(call.name == "assess_hazards")
        #expect(call["reroute_to"] == .string("Schwarzsee"))  // turn back -> where the user came from
        #expect(plan.cards.first?.kind == "hazard")
    }
}

/// The whole turn on the real model (llama.cpp, base model or trained adapters when imported): the router and
/// specialists decide, the tools answer. On base models the check is "a valid plan", not "the right tool".
@Suite(.serialized) struct PipelineOnTheRealModel {
    static let models = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_MODELS_DIR"]
        ?? NSHomeDirectory() + "/summit-assets/models/summit")
    static let config = try! ModelConfig.load(from: PipelinePaths.repo.appending(path: "ios/SummitCore/Config/summit-models.json"))
    static let ready = (try? ModelStore(directory: models, config: config).offlineReadiness(for: .llamaCpp).ready) == true

    @Test(.enabled(if: ready && PipelinePaths.hasPacks))
    func sentencesBecomePlans() async throws {
        let manager = try SummitEngines.makeManager(config: Self.config, modelsDirectory: Self.models,
                                                    engine: .llamaCpp, environment: [:])
        let pipeline = try SummitPipeline(models: manager, resources: PipelinePaths.resources,
                                          location: FixedLocation.hornliHut)
        let trained = await manager.trainedRoles()
        var report = "pipeline on llama.cpp, trained roles: \(trained.isEmpty ? "none (base model)" : trained.map(\.rawValue).joined(separator: ", "))\n"
        for said in ["fly to the hornli hut", "my friend twisted his ankle what should i do",
                     "whats the avalanche danger at zermatt", "where am i", "what is fifty plus fifty",
                     "my friend fell he is awake but his leg is broken there are two of us"] {
            let start = ContinuousClock.now
            let plan = await pipeline.handle(transcript: said)
            let ms = (ContinuousClock.now - start).components.seconds * 1000
            let page = plan.pageCalls.map { $0.json.pythonStyleJSON() }.joined(separator: " ")
            report += "\n\"\(said)\" (\(ms) ms)\n  router: \(plan.trace.first?.output ?? "-")\n"
            report += "  page: \(page.isEmpty ? "-" : page)\n  says: \(plan.sentence ?? "(the page's own sentence)")\n"
            if plan.emergency != nil { report += "  rescue report: yes\n" }
            #expect(!plan.steps.isEmpty || plan.sentence != nil, "\(said): nothing to do and nothing to say")
            #expect(Wording.violations(in: plan.sentence ?? "").isEmpty)
        }
        await manager.unloadAll()
        print(report)
        let dir = PipelinePaths.repo.appending(path: "ios/SummitCore/.build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try report.write(to: dir.appending(path: "pipeline.txt"), atomically: true, encoding: .utf8)
    }
}
