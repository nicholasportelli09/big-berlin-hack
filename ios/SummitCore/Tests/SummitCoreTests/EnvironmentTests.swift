import Foundation
import Testing
@testable import SummitInference
import SummitContract
import SummitTools

/// The repo root, found from this file (ios/SummitCore/Tests/SummitCoreTests/ -> repo).
let repoRoot = URL(fileURLWithPath: #filePath)
    .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().deletingLastPathComponent()
let resources = SummitResources(root: repoRoot)

@Suite struct SharedFiles {
    @Test func toolsAndSpecialistsLoad() throws {
        let schema = try resources.loadSchema()
        let catalog = try resources.loadCatalog()
        #expect(schema.tools.count == 15)
        for spec in catalog.specialists.values {
            for tool in spec.tools { #expect(schema.tool(named: tool) != nil, "\(tool) missing from tools.json") }
        }
        #expect(catalog.noneReply == Wording.cannotHelp)
    }
}

/// Prompts must equal what `llama-server --jinja` renders from the model's own template (Fixtures/, thinking off).
@Suite struct PromptMatchesModelTemplate {
    @Test(arguments: ["router", "controller", "emergency", "knowledge"])
    func prompt(_ name: String) throws {
        let fixtures = try #require(Bundle.module.url(forResource: "Fixtures", withExtension: nil))
        let meta = try JSONValue.parse(contentsOf: fixtures.appending(path: "prompt_\(name).json"))
        let expected = try String(contentsOf: fixtures.appending(path: "prompt_\(name).txt"), encoding: .utf8)
        let schema = try resources.loadSchema()
        let tools = try schema.definitions(for: meta["tools"]?.arrayValue?.compactMap(\.stringValue) ?? [])
        let rendered = PromptBuilder.render(system: try resources.text(meta["prompt_file"]!.stringValue!),
                                            user: meta["user"]!.stringValue!, tools: tools)
        #expect(rendered == expected)
    }
}

@Suite struct ReadingModelOutput {
    let schema = try! resources.loadSchema()
    let catalog = try! resources.loadCatalog()

    @Test func twoCallsInQwenFormat() throws {
        let raw = ScriptedModel.toolCall("fly_to", [("place", "Hörnli hut")]) + "\n"
            + ScriptedModel.toolCall("set_layer", [("layer", "slope"), ("visible", "true")]) + "<|im_end|>"
        let runner = SpecialistRunner(model: ScriptedModel(answers: [:]), schema: schema)
        let outcome = runner.check(raw, spec: catalog.specialists[.controller]!)
        #expect(outcome == .calls([
            ToolCall(name: "fly_to", arguments: [JSONMember("place", .string("Hörnli hut"))]),
            ToolCall(name: "set_layer", arguments: [JSONMember("layer", .string("slope")),
                                                    JSONMember("visible", .bool(true))]),
        ]))
    }

    @Test func typesComeFromTheSchema() throws {
        let call = try schema.typedCall(name: "trace_route", rawArguments: [("to", "Zermatt"), ("max_slope_deg", "30")])
        #expect(call["max_slope_deg"] == .int(30))
        #expect(throws: SchemaError.self) {
            try schema.typedCall(name: "trace_route", rawArguments: [("to", "Zermatt"), ("max_slope_deg", "31")])
        }
    }

    @Test func rejectsWhatTheSchemaForbids() {
        let runner = SpecialistRunner(model: ScriptedModel(answers: [:]), schema: schema)
        let controller = catalog.specialists[.controller]!
        let cases = [
            ScriptedModel.toolCall("fly_to", [("place", "hornli hut")]),                 // not the enum value
            ScriptedModel.toolCall("create_emergency_report", [("incident_type", "fall")]),  // not its tool
            ScriptedModel.toolCall("set_layer", [("layer", "slope")]),                   // required arg missing
            "<tool_call>\n<function=fly_to>",                                             // cut off
        ]
        for raw in cases {
            guard case .invalid = runner.check(raw, spec: controller) else {
                Issue.record("accepted: \(raw)"); continue
            }
        }
    }

    @Test func fixedReplyIsNotACall() {
        let runner = SpecialistRunner(model: ScriptedModel(answers: [:]), schema: schema)
        #expect(runner.check(Wording.cannotHelp, spec: catalog.specialists[.knowledge]!) == .reply(Wording.cannotHelp))
    }

    @Test func routerLabels() {
        #expect(TaskRouter.labels(from: "controller knowledge") == [.controller, .knowledge])
        #expect(TaskRouter.labels(from: "knowledge emergency") == [.emergency])
        #expect(TaskRouter.labels(from: "<think>\n\n</think>\n\nvision") == [.vision])
        #expect(TaskRouter.labels(from: "banana") == [.none])
    }
}

/// The adapter is switched only when the role changes, and requests never overlap.
@Suite struct ModelManagerSwitching {
    actor FakeBackend: InferenceBackend {
        var log: [String] = []
        var busy = false
        func loadBase(at url: URL) async throws { log.append("base") }
        func setAdapter(at url: URL?) async throws { log.append("adapter:\(url?.lastPathComponent ?? "none")") }
        func complete(_ request: GenerationRequest) async throws -> String {
            #expect(!busy, "two requests overlapped")
            busy = true
            try await Task.sleep(for: .milliseconds(5))
            busy = false
            return request.role.rawValue
        }
        func unloadAll() async {}
    }

    @Test func switchesAndSerialises() async throws {
        let backend = FakeBackend()
        let manager = ModelManager(backend: backend, modelsDirectory: URL(fileURLWithPath: "/models"),
                                   fileExists: { $0.lastPathComponent != "knowledge.gguf" })
        let roles: [ModelRole] = [.router, .router, .controller, .knowledge]
        try await withThrowingTaskGroup(of: String.self) { group in
            for role in roles {
                group.addTask { try await manager.generate(GenerationRequest(role: role, prompt: "x")) }
            }
            for try await _ in group {}
        }
        let log = await backend.log
        #expect(log.first == "base")
        #expect(log.filter { $0 == "base" }.count == 1)
        #expect(log.contains("adapter:none"))  // knowledge.gguf not delivered -> plain base model
    }
}

@Suite struct ToolsWiring {
    @Test func everySchemaToolHasAHandler() throws {
        let schema = try resources.loadSchema()
        let registry = ToolRegistry.standard(schema: schema, real: [])
        #expect(registry.toolNames == Set(schema.tools.map(\.name)))
    }

    @Test func noBannedWordsInFixedSentences() {
        for s in [Wording.cannotHelp, Wording.didNotUnderstand, Wording.notBuiltYet, Wording.noHazardRecognised] {
            #expect(Wording.violations(in: s).isEmpty)
        }
        #expect(Wording.violations(in: "It is safe to go") == ["safe"])
    }
}
