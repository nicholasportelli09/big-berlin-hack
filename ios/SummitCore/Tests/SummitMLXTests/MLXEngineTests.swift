import Foundation
import SummitContract
import SummitInference
import SummitMLX
import Testing

/// Real-model tests for MLX on the base models, the same requests as the llama.cpp tests. They skip when the files
/// are missing: `swift run summit-models download mlx`. Serialized so two models never load at once.
@Suite(.serialized) struct MLXEngineTests {
    @Test(.enabled(if: Paths.present("qwen3.5-2b-mlx-4bit")))
    func standardCasesThroughTheManager() async throws {
        let photo = Paths.present("qwen3.5-0.8b-mlx-4bit") ? try Data(contentsOf: Paths.fixture("crevasse.jpg")) : nil
        let manager = ModelManager(engineKind: .mlx, config: Paths.config, store: Paths.store,
                                   makeEngine: { MLXEngine() })
        let report = try await EngineCheck.run(manager: manager, resources: Paths.resources, photo: photo)
        try Paths.save(report.summary, as: "mlx")
        print(report.summary)
        #expect(report.allValid, "\(report.summary)")
        #expect(report.memoryAfterUnload.engineBytes < report.memoryLoaded.engineBytes)
    }

    /// PEFT adapters in Hugging Face's naming (what distil exports): zero must not change the output, loud must,
    /// and clearing must restore the base output.
    @Test(.enabled(if: Paths.present("qwen3.5-2b-mlx-4bit") && Paths.exists("test-adapters/mlx/loud/adapter_config.json")))
    func peftAdapterSwitching() async throws {
        let engine = MLXEngine()
        _ = try await engine.load(ModelFiles(model: try Paths.store.url(of: "qwen3.5-2b-mlx-4bit")))
        let prompt = PromptBuilder.render(system: try Paths.resources.text("shared/prompts/router.txt"),
                                          user: "fly to the hornli hut")
        func run() async throws -> String {
            try await engine.generate(EngineRequest(input: .rendered(prompt), maxTokens: 12)).text
        }
        let base = try await run()
        try await engine.setAdapter(Paths.models.appending(path: "test-adapters/mlx/zero"))
        let zero = try await run()
        try await engine.setAdapter(Paths.models.appending(path: "test-adapters/mlx/loud"))
        let loud = try await run()
        try await engine.setAdapter(nil)
        let back = try await run()
        await engine.unload()
        print("base: \(base.debugDescription)\nzero: \(zero.debugDescription)\nloud: \(loud.debugDescription)")
        #expect(zero == base)
        #expect(loud != base)
        #expect(back == base)
    }
}
