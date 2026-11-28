import Foundation
import SummitContract
import SummitInference
import SummitLlama
import Testing

/// Real-model tests for llama.cpp on the base models (Aristé's adapters are not trained yet). They skip when the
/// files are missing: `swift run summit-models download llama.cpp`. Serialized so two models never load at once.
@Suite(.serialized) struct LlamaEngineTests {
    @Test(.enabled(if: Paths.present("qwen3.5-2b-gguf-q4km")))
    func standardCasesThroughTheManager() async throws {
        let photo = Paths.present("qwen3.5-0.8b-gguf-mmproj") ? try Data(contentsOf: Paths.fixture("crevasse.jpg")) : nil
        let manager = ModelManager(engineKind: .llamaCpp, config: Paths.config, store: Paths.store,
                                   makeEngine: { LlamaEngine() })
        let report = try await EngineCheck.run(manager: manager, resources: Paths.resources, photo: photo)
        try Paths.save(report.summary, as: "llama.cpp")
        print(report.summary)
        #expect(report.allValid, "\(report.summary)")
        // Constrained decoding: the router answers only labels, specialists only calls or the fixed reply.
        #expect(report.lines.filter { $0.role == .router }.allSatisfy { !$0.interpreted.isEmpty })
        #expect(report.memoryAfterUnload.engineBytes == 0)
        #expect(report.memoryAfterUnload.processFootprint < report.memoryLoaded.processFootprint)
    }

    /// A zero adapter must not change the output; a loud one must; clearing it must restore the base output.
    @Test(.enabled(if: Paths.present("qwen3.5-2b-gguf-q4km") && Paths.exists("test-adapters/gguf/loud.gguf")))
    func adapterSwitching() async throws {
        let engine = LlamaEngine()
        _ = try await engine.load(ModelFiles(model: try Paths.store.url(of: "qwen3.5-2b-gguf-q4km")))
        let prompt = PromptBuilder.render(system: try Paths.resources.text("shared/prompts/router.txt"),
                                          user: "fly to the hornli hut")
        func run() async throws -> String {
            try await engine.generate(EngineRequest(input: .rendered(prompt), maxTokens: 12)).text
        }
        let base = try await run()
        try await engine.setAdapter(Paths.models.appending(path: "test-adapters/gguf/zero.gguf"))
        let zero = try await run()
        try await engine.setAdapter(Paths.models.appending(path: "test-adapters/gguf/loud.gguf"))
        let loud = try await run()
        try await engine.setAdapter(nil)
        let back = try await run()
        await engine.unload()
        print("base: \(base.debugDescription)\nzero: \(zero.debugDescription)\nloud: \(loud.debugDescription)")
        #expect(zero == base)
        #expect(loud != base)
        #expect(back == base)
    }

    /// Reusing the cached system prompt must give exactly what a fresh context gives (Qwen3.5 has recurrent
    /// layers, so a wrong rewind would silently change answers).
    @Test(.enabled(if: Paths.present("qwen3.5-2b-gguf-q4km")))
    func prefixReuseMatchesAFreshContext() async throws {
        let schema = try Paths.resources.loadSchema()
        let tools = try schema.definitions(for: ["fly_to", "set_layer", "set_view", "show_route", "trace_route"])
        let system = try Paths.resources.text("shared/prompts/controller.txt")
        let first = PromptBuilder.render(system: system, user: "fly to the hornli hut", tools: tools)
        let second = PromptBuilder.render(system: system, user: "show me a route to zermatt avoiding steep slopes",
                                          tools: tools)
        let reused = LlamaEngine()
        _ = try await reused.load(ModelFiles(model: try Paths.store.url(of: "qwen3.5-2b-gguf-q4km")))
        _ = try await reused.generate(EngineRequest(input: .rendered(first), maxTokens: 40))
        let afterReuse = try await reused.generate(EngineRequest(input: .rendered(second), maxTokens: 40))
        await reused.unload()
        let fresh = LlamaEngine()
        _ = try await fresh.load(ModelFiles(model: try Paths.store.url(of: "qwen3.5-2b-gguf-q4km")))
        let fromScratch = try await fresh.generate(EngineRequest(input: .rendered(second), maxTokens: 40))
        await fresh.unload()
        print("reused \(afterReuse.metrics.reusedPromptTokens)/\(afterReuse.metrics.promptTokens) tokens, prefill "
              + "\(afterReuse.metrics.prefillMilliseconds) ms: \(afterReuse.text.debugDescription)\nfresh prefill "
              + "\(fromScratch.metrics.prefillMilliseconds) ms: \(fromScratch.text.debugDescription)")
        #expect(afterReuse.text == fromScratch.text)
        #expect(afterReuse.metrics.reusedPromptTokens > 1000)
    }

    /// Every grammar the router and specialists send is accepted by llama.cpp's GBNF parser.
    @Test(.enabled(if: Paths.present("qwen3.5-0.8b-gguf-q8")))
    func everyGrammarCompiles() async throws {
        let engine = LlamaEngine()
        _ = try await engine.load(ModelFiles(model: try Paths.store.url(of: "qwen3.5-0.8b-gguf-q8")))
        let schema = try Paths.resources.loadSchema()
        let catalog = try Paths.resources.loadCatalog()
        var constraints: [OutputConstraint] = [.labels(RouteLabel.allCases.map(\.rawValue), maxCount: 2)]
        for spec in catalog.specialists.values where !spec.tools.isEmpty {
            constraints.append(.toolCalls(try schema.tools(named: spec.tools), maxCalls: spec.maxCalls,
                                          orReply: catalog.noneReply))
        }
        constraints.append(.json(try JSONValue.parse(#"{"type":"object","properties":{"level":{"enum":["low","high"]},"n":{"type":"integer"}},"required":["level"]}"#)))
        constraints.append(.json(try JSONValue.parse(#"{"type":"object","properties":{"a":{"type":"integer"},"b":{"type":"boolean"}},"required":[]}"#)))
        for c in constraints {
            let out = try await engine.generate(EngineRequest(input: .rendered("<|im_start|>user\nhi<|im_end|>\n"
                + PromptBuilder.assistantStart), maxTokens: 2, constraint: c))
            #expect(out.metrics.generatedTokens <= 2)
        }
        await engine.unload()
    }

    /// A full-size HEIC photo with EXIF rotation, as the iPhone camera gives it, through the describer.
    @Test(.enabled(if: Paths.present("qwen3.5-0.8b-gguf-mmproj")))
    func fullSizeHEICPhoto() async throws {
        let manager = ModelManager(engineKind: .llamaCpp, config: Paths.config, store: Paths.store,
                                   makeEngine: { LlamaEngine() })
        let out = try await manager.describe(image: try PhotoFixture.heic(),
                                             instruction: try Paths.resources.text("shared/prompts/vision_describer.txt"))
        await manager.unloadAll()
        print("llama.cpp HEIC: \(out.metrics!.promptTokens) prompt tokens, \(out.text.debugDescription)")
        #expect(out.text.lowercased().contains("ground:"))
        #expect(out.metrics!.promptTokens < 1200)
    }
}
