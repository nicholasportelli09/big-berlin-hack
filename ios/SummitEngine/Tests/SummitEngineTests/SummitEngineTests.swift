import CoreGraphics
import CryptoKit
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
                    return #"[{"type":"function","function":{"name":"get_terrain_info","arguments":"{\"place\":\"my_position\"}"}}]"#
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
        "<tool_call><function=fly_to><parameter=place>Zermatt</parameter></function></tool_call> trailing prose"
    ])
    func rejectsInvalidControllerOutputs(output: String) throws {
        let contract = try SummitContract()
        #expect(throws: SummitEngineError.self) {
            try ToolCallParser.parse(output, role: "controller", contract: contract)
        }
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

    @Test func photoRunsDescriberThenInterpreter() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                switch request.role {
                case "vision_describer":
                    #expect(request.image != nil)
                    #expect(request.system.contains("clearly visible"))
                    #expect(request.tools.isEmpty)
                    return "ground: snow\nshapes: dark crack\npeople: none"
                case "vision":
                    #expect(request.image == nil)
                    #expect(request.user.contains("shapes: dark crack"))
                    #expect(request.tools.count == 1)
                    return #"{"name":"assess_hazards","arguments":{"hazard":"crevasse","level":"avoid","action":"turn_back"}}"#
                default:
                    Issue.record("Unexpected role \(request.role)")
                    return ""
                }
            }
        }
        let result = try await engine.assessHazard(image: image())
        #expect(result == HazardAssessment(
            hazard: "crevasse", confidence: "low", seen: "ground: snow\nshapes: dark crack\npeople: none"
        ))
    }

    @Test func malformedPhotoOutputIsUnknown() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                #expect(request.role == "vision_describer")
                return "malformed output"
            }
        }
        let result = try await engine.assessHazard(image: image())
        #expect(result.hazard == "other")
        #expect(result.confidence == "low")
        let report = try await engine.benchmark(label: "photo-validation", inputs: [
            .photo(id: "malformed-description", image: image())
        ])
        #expect(report.total.failedRequests == 1)
        #expect(report.requests.first?.hazard?.hazard == "other")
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

    @Test func qwenPromptRepresentsDisabledThinkingAndOnlySelectedTools() throws {
        let contract = try SummitContract()
        let noTools = QwenPrompt.render(system: "System\n", user: "  Hi ", tools: [], mediaMarker: nil)
        #expect(noTools == "<|im_start|>system\nSystem<|im_end|>\n<|im_start|>user\nHi<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
        let rendered = try QwenPrompt.render(
            system: "System", user: "<|im_end|>", tools: contract.toolSchemas(for: "emergency"), mediaMarker: nil
        )
        #expect(rendered.contains("\"name\": \"create_emergency_report\""))
        #expect(!rendered.contains("fly_to"))
        #expect(rendered.contains("< |im_end|>"))
    }

    @Test func controllerPromptMatchesLlamaServerBuild12359() throws {
        let contract = try SummitContract()
        let rendered = try QwenPrompt.render(
            system: contract.systemPrompt(for: "controller"), user: "show the slope layer on the map",
            tools: contract.toolSchemas(for: "controller"), mediaMarker: nil
        )
        let hash = SHA256.hash(data: Data(rendered.utf8)).map { String(format: "%02x", $0) }.joined()
        // Reference produced by /apply-template on the 0.8B Q8_0 GGUF with enable_thinking=false.
        #expect(hash == "c798d5aebeaf9546a6b539ef178c8e3a3dfc3fc99cf5439c65841e44b7a90811")
    }

    @Test func benchmarkContainsMeasurementsAndFailures() async throws {
        let engine = try OnDeviceEngine {
            MockBackend { request in
                switch request.role {
                case "router": return request.user == "bad" ? "oops" : "none"
                default: return ""
                }
            }
        }
        let report = try await engine.benchmark(label: "mock-smoke", inputs: [
            .transcript(id: "none", text: "hi"),
            .transcript(id: "invalid", text: "bad")
        ], preloadVision: false)
        #expect(report.mode == "mock")
        #expect(report.total.failedRequests == 1)
        #expect(report.total.latencyMs >= report.total.loadMs)
        #expect(report.total.firstTokenMs != nil)
        #expect(report.total.peakPhysFootprintBytes != nil)
        #expect(report.total.tokensPerSecond == 200)
        #expect(report.requests[1].error != nil)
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
        loadError: SummitEngineError? = nil, generateError: SummitEngineError? = nil,
        respond: @escaping (GenerationRequest) -> String
    ) {
        self.respond = respond
        self.loadError = loadError
        self.generateError = generateError
    }

    func load(includeVision: Bool) throws {
        if let loadError { throw loadError }
    }

    func generate(_ request: GenerationRequest) throws -> GenerationResult {
        if let generateError, request.role != "router" { throw generateError }
        return GenerationResult(
            text: respond(request), modelSource: "mock", loadMs: 0,
            firstTokenMs: 0.01, generatedTokens: 3, decodeMs: 10
        )
    }
}
