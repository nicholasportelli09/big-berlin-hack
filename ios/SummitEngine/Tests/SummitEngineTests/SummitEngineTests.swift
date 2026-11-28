import CoreGraphics
import Foundation
import Testing
@testable import SummitEngine

struct SummitEngineTests {
    @Test func jsonValuesUseWireFormat() throws {
        let bytes = Data(#"{"name":"update","arguments":{"flag":false,"count":2,"array":[null,"x",{"on":true}]}}"#.utf8)
        let call = try JSONDecoder().decode(ToolCall.self, from: bytes)
        #expect(call.arguments["flag"] == .bool(false))
        #expect(call.arguments["count"] == .number(2))
        #expect(call.arguments["array"] == .array([.null, .string("x"), .object(["on": .bool(true)])]))
        let roundTrip = try JSONDecoder().decode(ToolCall.self, from: JSONEncoder().encode(call))
        #expect(roundTrip == call)
    }

    @Test func orderedRouterPipelineUsesOnlySpecialistTools() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                #expect(request.user == "show the slope and how steep is it")
                switch request.role {
                case "router":
                    #expect(request.tools.isEmpty)
                    return "controller knowledge"
                case "controller":
                    #expect(request.tools.count == 5)
                    #expect(request.tools.contains { $0.contains("set_layer") })
                    #expect(!request.tools.contains { $0.contains("get_first_aid") })
                    return """
                    <tool_call>
                    <function=set_layer>
                    <parameter=layer>
                    slope
                    </parameter>
                    <parameter=visible>
                    True
                    </parameter>
                    </function>
                    </tool_call>
                    <tool_call><function=fly_to><parameter=place>Hörnli hut</parameter></function></tool_call>
                    """
                case "knowledge":
                    #expect(request.tools.count == 7)
                    return "Reasoning first is allowed.\n\n" + xmlCall("get_terrain_info", [("place", "my_position")])
                default:
                    Issue.record("Unexpected role \(request.role)")
                    return ""
                }
            }
        }
        try await engine.load()
        let reply = try await engine.handle(transcript: "show the slope and how steep is it")
        #expect(reply.labels == ["controller", "knowledge"])
        #expect(reply.calls.map(\.name) == ["set_layer", "fly_to", "get_terrain_info"])
        #expect(reply.calls.first?.arguments["visible"] == .bool(true))
        #expect(reply.calls[1].arguments["place"] == .string("Hörnli hut"))
        #expect(reply.text == nil)
        #expect(reply.latencyMs >= 0)
    }

    @Test(arguments: ["controller knowledge vision", "emergency controller", "none vision", "unknown", "vision vision"])
    func malformedLabelsAreRejected(output: String) throws {
        let contract = try SummitContract()
        #expect(throws: SummitEngineError.self) { try contract.parseLabels(output) }
    }

    @Test func fixedReplyAndCameraRoute() async throws {
        for (label, expectedText) in [("none", SummitContract.noneReply), ("vision", nil)] {
            let engine = try OnDeviceEngine {
                MockBackend { request in
                    #expect(request.role == "router")
                    return label
                }
            }
            let reply = try await engine.handle(transcript: "fixture")
            #expect(reply.labels == [label])
            #expect(reply.calls.isEmpty)
            #expect(reply.text == expectedText)
        }
    }

    @Test(arguments: [
        #"{"name":"fly_to","arguments":{"place":"cervino"}}"#,
        #"{"name":"set_layer","arguments":{"layer":"slope","visible":"true"}}"#,
        #"{"name":"set_layer","arguments":{"layer":"slope"}}"#,
        #"{"name":"set_view","arguments":{"mode":"overview","place":"Zermatt"}}"#,
        #"{"name":"get_terrain_info","arguments":{"place":"Matterhorn"}}"#,
        #"[{"name":"set_view","arguments":{"mode":"overview"}},{"name":"set_view","arguments":{"mode":"zoom_out"}},{"name":"fly_to","arguments":{"place":"Zermatt"}}]"#,
        "<tool_call><function=fly_to><parameter=place>Zermatt</parameter><parameter=place>Matterhorn</parameter></function></tool_call>",
        "<tool_call><function=fly_to><parameter=place>Zermatt</parameter></function>",
        "<tool_call><function=fly_to><parameter=place>Matterhorn</parameter></function></tool_call>" + String(repeating: "<tool_call><function=set_view><parameter=mode>overview</parameter></function></tool_call>", count: 2),
        "Sure, flying there now."
    ])
    func rejectsInvalidControllerOutputs(output: String) throws {
        let contract = try SummitContract()
        #expect(throws: SummitEngineError.self) {
            try ToolCallParser.parse(output, role: "controller", contract: contract)
        }
    }

    @Test func callsAfterReasoningCountAndTrailingTextIsIgnored() throws {
        let contract = try SummitContract()
        let output = "The user wants the slope layer.\n\n" + xmlCall("set_layer", [("layer", "slope"), ("visible", "true")])
            + "\n" + xmlCall("fly_to", [("place", "Furi")]) + "\nDone."
        let calls = try ToolCallParser.parse(output, role: "controller", contract: contract)
        #expect(calls == [
            ToolCall(name: "set_layer", arguments: ["layer": .string("slope"), "visible": .bool(true)]),
            ToolCall(name: "fly_to", arguments: ["place": .string("Furi")])
        ])
        #expect(ToolCallParser.extract("no call here", tools: [:]) == nil)
    }

    @Test func oneInvalidSpecialistKeepsTheOtherCalls() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                switch request.role {
                case "router": "controller knowledge"
                case "controller": xmlCall("set_layer", [("layer", "slope"), ("visible", "true")])
                default: xmlCall("get_terrain_info", [("place", "the moon")])
                }
            }
        }
        let reply = try await engine.handle(transcript: "show the slope and how steep is it")
        #expect(reply.calls.map(\.name) == ["set_layer"])
        let report = try await engine.benchmark(label: "partial", inputs: [.transcript(id: "partial", text: "x")])
        #expect(report.requests.first?.issues == [SummitEngineError.invalidToolReply("knowledge").localizedDescription])
        #expect(report.total.requestsWithIssues == 1)
        #expect(report.total.failedRequests == 0)
    }

    @Test func emergencyDoesNotInventOmittedFields() throws {
        let contract = try SummitContract()
        let output = """
        <tool_call><function=create_emergency_report>
        <parameter=incident_type>fall</parameter>
        <parameter=casualties>1</parameter>
        <parameter=conscious>False</parameter>
        </function></tool_call>
        """
        let call = try #require(ToolCallParser.parse(output, role: "emergency", contract: contract).first)
        #expect(call.arguments == ["incident_type": .string("fall"), "casualties": .number(1), "conscious": .bool(false)])
        #expect(throws: SummitEngineError.self) {
            try ToolCallParser.parse(output + output, role: "emergency", contract: contract)
        }
        #expect(throws: SummitEngineError.self) {
            try ToolCallParser.parse(SummitContract.noneReply, role: "emergency", contract: contract)
        }
    }

    @Test func photoRunsDescriberThenInterpreterInTheTrainedFormat() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                switch request.role {
                case "vision_describer":
                    #expect(request.image != nil)
                    #expect(request.system.isEmpty)
                    #expect(request.user.hasPrefix("Look only at what is clearly visible"))
                    #expect(request.tools.isEmpty)
                    return "ground: snow\nshapes: dark crack\npeople: none\n"
                case "vision":
                    #expect(request.image == nil)
                    #expect(request.system.hasPrefix("You are the hazard interpreter of SUMMIT"))
                    #expect(request.user == """
                    said: is it ok to cross here
                    photo: ground: snow | shapes: dark crack | people: none
                    near: Gandegg hut; goal: Breithorn; came from: Trockener Steg
                    avalanche danger today: 3
                    """)
                    #expect(request.tools.count == 1)
                    return xmlCall("assess_hazards", [("hazard", "crevasse"), ("level", "avoid"), ("action", "go_around"), ("reroute_to", "Breithorn")])
                default:
                    Issue.record("Unexpected role \(request.role)")
                    return ""
                }
            }
        }
        await engine.setHazardContext(HazardContext(
            said: "is it ok to cross here", near: "Gandegg hut", goal: "Breithorn", cameFrom: "Trockener Steg",
            avalancheDanger: 3
        ))
        let result = try await engine.assessHazard(image: image())
        #expect(result == HazardAssessment(
            hazard: "crevasse", confidence: "low", seen: "ground: snow | shapes: dark crack | people: none"
        ))
        let detailed = try await engine.interpretPhoto(image())
        #expect(detailed.call?.arguments["reroute_to"] == .string("Breithorn"))
        #expect(detailed.call?.arguments["action"] == .string("go_around"))
    }

    @Test func hazardContextDefaultsMatchTheTrainingFormat() {
        #expect(HazardContext().message(photo: "ground: snow | shapes: none | people: none") == """
        said: check this
        photo: ground: snow | shapes: none | people: none
        near: none; goal: none; came from: none
        avalanche danger today: 3
        """)
        let decoded = try? JSONDecoder().decode(HazardContext.self, from: Data(#"{"near":"Furi","cameFrom":"Zermatt"}"#.utf8))
        #expect(decoded == HazardContext(near: "Furi", cameFrom: "Zermatt"))
        let context = HazardContext(said: "is\nthis ok", near: "Furi", avalancheDanger: 9)
        #expect(context.message(photo: "p") == "said: is this ok\nphoto: p\nnear: Furi; goal: none; came from: none\navalanche danger today: 3")
    }

    @Test func rerouteToAPlaceNotGivenIsRejected() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                request.role == "vision_describer"
                    ? "ground: ice\nshapes: a wall of ice blocks\npeople: none"
                    : xmlCall("assess_hazards", [("hazard", "icefall_serac"), ("level", "avoid"), ("action", "turn_back"), ("reroute_to", "Zermatt")])
            }
        }
        let result = try await engine.interpretPhoto(image(), context: HazardContext(near: "Monte Rosa hut", cameFrom: "Rotenboden"))
        #expect(result.call == nil)
        #expect(result.assessment.hazard == "other")
        #expect(result.description == "ground: ice | shapes: a wall of ice blocks | people: none")
    }

    @Test func emptyOrMalformedDescriptions() async throws {
        let empty = try OnDeviceEngine {
            MockBackend { request in
                #expect(request.role == "vision_describer")
                return "\n \n"
            }
        }
        let result = try await empty.assessHazard(image: image())
        #expect(result.hazard == "other")
        #expect(result.confidence == "low")
        let report = try await empty.benchmark(label: "photo-validation", inputs: [
            .photo(id: "empty-description", image: image())
        ])
        #expect(report.total.failedRequests == 1)
        #expect(report.requests.first?.hazard?.hazard == "other")

        // Like the model lane's camera-path test, a description outside the format still reaches the interpreter.
        let prose = try OnDeviceEngine {
            MockBackend { request in
                request.role == "vision_describer"
                    ? "A snowy slope with a big crack."
                    : xmlCall("assess_hazards", [("hazard", "crevasse"), ("level", "avoid"), ("action", "turn_back")])
            }
        }
        let proseReport = try await prose.benchmark(label: "photo-prose", inputs: [.photo(id: "prose", image: image())])
        #expect(proseReport.requests.first?.describerFormatOk == false)
        #expect(proseReport.requests.first?.hazard?.hazard == "crevasse")
        #expect(proseReport.total.failedRequests == 0)
    }

    @Test func warmUpPreparesEveryTextRoleWithItsPromptAndTools() async throws {
        let log = WarmLog()
        let engine = try OnDeviceEngine { MockBackend(warmLog: log) { _ in "none" } }
        try await engine.warmUp()
        let warmed = log.requests
        #expect(warmed.map(\.role) == ["router", "controller", "emergency", "knowledge", "vision"])
        #expect(warmed.first?.tools.isEmpty == true)
        #expect(warmed[1].tools.count == 5)
        #expect(warmed.allSatisfy { $0.user.isEmpty && $0.image == nil && !$0.system.isEmpty })
    }

    @Test func orderedFallbackRetriesTheWholeRequest() async throws {
        let engine = try OnDeviceEngine(backends: [
            { MockBackend(loadError: .missingFile("primary-base.gguf")) { _ in "" } },
            { MockBackend(generateError: .modelLoad("merged-controller.gguf")) { _ in "controller" } },
            { MockBackend { _ in "none" } }
        ])
        try await engine.load()
        let reply = try await engine.handle(transcript: "hello")
        #expect(reply.labels == ["none"])
        #expect(reply.text == SummitContract.noneReply)
    }

    @Test func stackPromptFilesReplaceTheBundledPrompts() async throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: directory) }
        try Data("Custom router prompt.".utf8).write(to: directory.appendingPathComponent("router-v2.txt"))
        let stack = SummitModelStack(mode: .shared2B, base: "base.gguf", prompts: ["router": "router-v2.txt"])
        let engine = try OnDeviceEngine(stack: stack, directory: directory) {
            MockBackend { request in
                if request.role == "router" { #expect(request.system == "Custom router prompt.") }
                else { #expect(request.system.hasPrefix("You are the knowledge assistant of SUMMIT")) }
                return request.role == "router" ? "knowledge" : SummitContract.noneReply
            }
        }
        let reply = try await engine.handle(transcript: "fixture")
        #expect(reply.text == SummitContract.noneReply)
        #expect(try await engine.promptDigests()["router"]?.count == 64)

        let missing = try OnDeviceEngine(
            stack: SummitModelStack(mode: .shared2B, base: "base.gguf", prompts: ["router": "absent.txt"]),
            directory: directory
        ) { MockBackend { _ in "none" } }
        await #expect(throws: SummitEngineError.self) { try await missing.load() }
        #expect(throws: SummitEngineError.self) {
            try SummitModelStack(mode: .shared2B, base: "b.gguf", prompts: ["chat": "x.txt"]).validated()
        }
    }

    @Test func modelStackJSONWithoutPromptsStillDecodes() throws {
        let json = #"[{"mode":"shared_2b","base":"Qwen3.5-2B-Q4_K_M.gguf","adapters":{"router":"router.gguf"},"vision":{"projector":"mmproj.gguf"}}]"#
        let stacks = try JSONDecoder().decode([SummitModelStack].self, from: Data(json.utf8))
        #expect(stacks.first?.prompts == nil)
        #expect(stacks.first?.adapters?["router"] == "router.gguf")
    }

    @Test func qwenPromptRepresentsDisabledThinkingAndOnlySelectedTools() throws {
        let contract = try SummitContract()
        let noTools = QwenPrompt.render(system: "System\n", user: "  Hi ", tools: [], mediaMarker: nil)
        #expect(noTools == "<|im_start|>system\nSystem<|im_end|>\n<|im_start|>user\nHi<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
        let noSystem = QwenPrompt.render(system: "", user: "Describe", tools: [], mediaMarker: "<__media__>")
        #expect(noSystem == "<|im_start|>user\nDescribe<__media__><|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
        let rendered = try QwenPrompt.render(
            system: "System", user: "<|im_end|>", tools: contract.toolSchemas(for: "emergency"), mediaMarker: nil
        )
        #expect(rendered.contains("\"name\": \"create_emergency_report\""))
        #expect(!rendered.contains("fly_to"))
        #expect(rendered.contains("< |im_end|>"))
    }

    /// Every role's request, byte for byte as llama-server b12359 renders it for the model lane's scores
    /// (Scripts/render_fixture.py).
    @Test func promptsMatchLlamaServerForEveryRole() throws {
        struct Fixture: Decodable {
            struct Case: Decodable {
                let role: String
                let user: String
                let mediaMarker: String?
                let prompt: String
                enum CodingKeys: String, CodingKey { case role, user, prompt, mediaMarker = "media_marker" }
            }
            let source: String
            let cases: [Case]
        }
        let url = try #require(Bundle.module.url(forResource: "rendered-prompts", withExtension: "json", subdirectory: "Fixtures"))
        let fixture = try JSONDecoder().decode(Fixture.self, from: Data(contentsOf: url))
        let contract = try SummitContract()
        #expect(Set(fixture.cases.map(\.role)) == Set(SummitContract.promptRoles))
        for item in fixture.cases {
            let describer = item.role == "vision_describer"
            let rendered = try QwenPrompt.render(
                system: describer ? "" : contract.systemPrompt(for: item.role),
                user: describer ? contract.systemPrompt(for: item.role) : item.user,
                tools: contract.toolSchemas(for: item.role), mediaMarker: item.mediaMarker
            )
            #expect(rendered == item.prompt, "\(item.role) differs from \(fixture.source)")
        }
    }

    /// The prompt cache keeps everything before the user's text, which must be the same for every request.
    @Test func cachedPrefixIsTheRenderedPromptUpToTheUserText() throws {
        let contract = try SummitContract()
        for role in ["router", "controller", "emergency", "knowledge", "vision"] {
            let system = try contract.systemPrompt(for: role)
            let tools = try contract.toolSchemas(for: role)
            let prefix = QwenPrompt.prefix(system: system, tools: tools)
            let rendered = QwenPrompt.render(system: system, user: "  zeig mir furi ", tools: tools, mediaMarker: nil)
            #expect(rendered.hasPrefix(prefix))
            #expect(rendered.dropFirst(prefix.count).hasPrefix("zeig mir furi<|im_end|>"))
        }
        #expect(QwenPrompt.prefix(system: "", tools: []) == "<|im_start|>user\n")
    }

    @Test func scoringFollowsTheModelLaneEvaluator() throws {
        let contract = try SummitContract()
        func score(_ expected: SummitBenchmarkExpectation, _ role: String?, _ outputs: [(String, String)]) -> Bool {
            BenchmarkScoring.score(expected, role: role, stages: outputs.map { stage($0.0, $0.1) }, photo: nil, contract: contract)
        }
        // An argument left at its schema default counts as given.
        let traced = xmlCall("trace_route", [("to", "Zermatt"), ("from", "my_position"), ("avoid_marked_hazards", "false")])
        let expected = SummitBenchmarkExpectation(calls: [ToolCall(name: "trace_route", arguments: ["to": .string("Zermatt")])])
        #expect(score(expected, "controller", [("controller", traced)]))
        #expect(score(expected, "controller", [("controller", "Let me trace it.\n" + traced)]))

        let camera = SummitBenchmarkExpectation(calls: [
            ToolCall(name: "fly_to", arguments: ["place": .string("Furi")]), ToolCall(name: "analyze_camera", arguments: [:])
        ])
        let fly = xmlCall("fly_to", [("place", "Furi")])
        #expect(score(camera, nil, [("router", "controller vision"), ("controller", fly)]))
        #expect(!score(camera, nil, [("router", "vision controller"), ("controller", fly)]))

        // End to end, a row without calls counts only when the router itself answered "none".
        let noCall = SummitBenchmarkExpectation(text: SummitContract.noneReply)
        #expect(score(noCall, nil, [("router", "none")]))
        #expect(!score(noCall, nil, [("router", "controller"), ("controller", SummitContract.noneReply)]))
        #expect(score(noCall, "knowledge", [("knowledge", SummitContract.noneReply)]))
        #expect(!score(noCall, "knowledge", [("knowledge", "I am not sure.")]))
        // Prose from one specialist adds nothing, as when llama-server finds no tool call.
        #expect(score(SummitBenchmarkExpectation(calls: [ToolCall(name: "fly_to", arguments: ["place": .string("Furi")])]),
                      nil, [("router", "controller knowledge"), ("controller", fly), ("knowledge", "No idea.")]))
        #expect(score(SummitBenchmarkExpectation(labels: ["knowledge", "controller"]), "router", [("router", "knowledge controller\n")]))
        #expect(!score(SummitBenchmarkExpectation(labels: ["knowledge"]), "router", [("router", "knowledge.")]))
    }

    @Test func benchmarkContainsMeasurementsScoresAndFailures() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                switch request.role {
                case "router": return request.user == "bad" ? "oops" : (request.user == "map" ? "controller" : "none")
                case "controller": return xmlCall("set_view", [("mode", "overview")])
                default: return ""
                }
            }
        }
        let overview = ToolCall(name: "set_view", arguments: ["mode": .string("overview")])
        let report = try await engine.benchmark(label: "mock-smoke", inputs: [
            .transcript(id: "none", text: "hi", group: "team", expected: .init(text: SummitContract.noneReply)),
            .transcript(id: "invalid", text: "bad"),
            .transcript(id: "router-only", text: "map", role: "router", group: "team", expected: .init(labels: ["controller"])),
            .transcript(id: "controller-only", text: "map", role: "controller", expected: .init(calls: [overview])),
            .transcript(id: "wrong", text: "map", group: "team", expected: .init(calls: [ToolCall(name: "fly_to", arguments: ["place": .string("Furi")])]))
        ], preloadVision: false)
        #expect(report.mode == "mock")
        #expect(report.total.failedRequests == 1)
        #expect(report.total.latencyMs >= report.total.loadMs)
        #expect(report.total.firstTokenMs != nil)
        #expect(report.total.peakPhysFootprintBytes != nil)
        #expect(report.total.tokensPerSecond == 200)
        #expect(report.requests[1].error != nil)
        #expect(report.total.scoredRequests == 4)
        #expect(report.total.correctRequests == 3)
        #expect(report.total.perGroup["transcript/team"] == "1/2")
        #expect(report.total.perGroup["transcript:router/team"] == "1/1")
        #expect(report.requests[3].kind == "transcript:controller")
        #expect(report.prompts.count == SummitContract.promptRoles.count)
        let jsonl = try report.jsonLine()
        #expect(jsonl.last == 10)
        let entry = try JSONDecoder().decode(JSONValue.self, from: jsonl)
        guard case .object(let keys) = entry else { Issue.record("missing JSON object"); return }
        #expect(keys["kind"] == .string("summit_on_device_benchmark"))
    }

    private func image() throws -> CGImage {
        let context = try #require(CGContext(
            data: nil, width: 2, height: 2, bitsPerComponent: 8, bytesPerRow: 8,
            space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue
        ))
        return try #require(context.makeImage())
    }
}

private final class MockBackend: SummitBackend {
    let respond: (GenerationRequest) -> String
    let runtime = "mock"
    let loadError: SummitEngineError?
    let generateError: SummitEngineError?

    init(
        loadError: SummitEngineError? = nil, generateError: SummitEngineError? = nil, warmLog: WarmLog? = nil,
        respond: @escaping (GenerationRequest) -> String
    ) {
        self.respond = respond
        self.loadError = loadError
        self.generateError = generateError
        self.warmLog = warmLog
    }

    let warmLog: WarmLog?

    func load(includeVision: Bool) throws {
        if let loadError { throw loadError }
    }

    func warmPrefix(_ request: GenerationRequest) throws {
        warmLog?.append(request)
    }

    func generate(_ request: GenerationRequest) throws -> GenerationResult {
        if let generateError, request.role != "router" { throw generateError }
        return GenerationResult(
            text: respond(request), modelSource: "mock", loadMs: 0,
            firstTokenMs: 0.01, generatedTokens: 3, decodeMs: 10
        )
    }
}

private func xmlCall(_ name: String, _ parameters: [(String, String)]) -> String {
    "<tool_call>\n<function=\(name)>\n"
        + parameters.map { "<parameter=\($0.0)>\n\($0.1)\n</parameter>\n" }.joined()
        + "</function>\n</tool_call>"
}

private func stage(_ role: String, _ output: String) -> SummitBenchmarkReport.Stage {
    SummitBenchmarkReport.Stage(
        role: role, modelSource: "mock", loadMs: 0, promptTokens: 0, reusedPromptTokens: 0, prefillMs: 0,
        firstTokenMs: nil, generatedTokens: 1, decodeMs: 0, output: output
    )
}

private final class WarmLog: @unchecked Sendable {
    private let lock = NSLock()
    private var stored: [GenerationRequest] = []
    var requests: [GenerationRequest] { lock.withLock { stored } }
    func append(_ request: GenerationRequest) { lock.withLock { stored.append(request) } }
}
