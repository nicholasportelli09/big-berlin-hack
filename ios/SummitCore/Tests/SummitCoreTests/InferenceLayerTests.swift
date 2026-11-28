import Foundation
import Testing
@testable import SummitInference
import SummitContract

let packageRoot = repoRoot.appending(path: "ios/SummitCore")
let modelConfig = try! ModelConfig.load(from: packageRoot.appending(path: "Config/summit-models.json"))

/// A fake engine that records what the manager asks of it.
final class FakeEngine: InferenceEngine, @unchecked Sendable {
    let kind: EngineKind
    let capabilities = EngineCapabilities(vision: true, runtimeAdapters: true, constrainedDecoding: false)
    private let lock = NSLock()
    private var _log: [String] = []
    private var busy = false
    var log: [String] { lock.withLock { _log } }

    init(kind: EngineKind) { self.kind = kind }

    private func note(_ s: String) { lock.withLock { _log.append(s) } }

    func load(_ files: ModelFiles) async throws -> LoadReport {
        note("load:\(files.model.lastPathComponent)\(files.vision ? ":vision" : "")")
        return LoadReport(engine: kind, model: files.model.lastPathComponent, milliseconds: 1, memory: .process())
    }
    func unload() async { note("unload") }
    func setAdapter(_ adapter: URL?) async throws { note("adapter:\(adapter?.lastPathComponent ?? "none")") }
    func generate(_ request: EngineRequest) async throws -> EngineOutput {
        let overlapped = lock.withLock { () -> Bool in defer { busy = true }; return busy }
        #expect(!overlapped, "two requests overlapped")
        try await Task.sleep(for: .milliseconds(3))
        lock.withLock { busy = false }
        let m = GenerationMetrics(engine: kind.rawValue, promptTokens: 1, generatedTokens: 1, prefillMilliseconds: 1,
                                  decodeMilliseconds: 1, memory: .process())
        if case .vision = request.input { return EngineOutput(text: "ground: snow", metrics: m) }
        return EngineOutput(text: "controller", metrics: m)
    }
    func memory() async -> MemorySnapshot { .process() }
}

/// A models folder in a temp directory with fake files for the given artifacts.
func tempStore(engine: EngineKind, present: [String]) throws -> ModelStore {
    let dir = FileManager.default.temporaryDirectory.appending(path: "summit-store-\(UUID().uuidString)")
    let store = ModelStore(directory: dir, config: modelConfig)
    for id in present {
        let a = try modelConfig.artifact(id)
        let url = dir.appending(path: a.path)
        if a.engine == .llamaCpp {
            try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
            try Data("GGUF....".utf8).write(to: url)
        } else {
            try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
            try Data("{}".utf8).write(to: url.appending(path: a.kind == .adapter ? "adapter_config.json" : "config.json"))
            try Data().write(to: url.appending(path: "w.safetensors"))
        }
    }
    // Downloaded artifacts are checked by size; give the fake files the right size by dropping the size field.
    return ModelStore(directory: dir, config: modelConfig.withoutSizes())
}

extension ModelConfig {
    func withoutSizes() -> ModelConfig {
        var c = self
        for (id, var a) in c.artifacts {
            if var s = a.source {
                s.files = s.files.map { var f = $0; f.size = nil; f.sha256 = nil; return f }
                // A multi-file MLX source checks every file; keep only one that the fake creates.
                if a.engine == .mlx { s.files = [] }
                a.source = s
            }
            c.artifacts[id] = a
        }
        return c
    }
}

@Suite struct ConfigAndStore {
    @Test func shippedConfigIsValid() throws {
        try modelConfig.validate()
        for engine in EngineKind.allCases {
            let ids = try modelConfig.artifactIDs(for: engine)
            #expect(ids.allSatisfy { (try? modelConfig.artifact($0).engine) == engine })
            #expect(try modelConfig.models(for: engine).vision != nil)
        }
    }

    @Test func engineComesFromConfigOrEnvironment() {
        #expect(modelConfig.selectedEngine(environment: [:]) == modelConfig.engine)
        #expect(modelConfig.selectedEngine(environment: ["SUMMIT_ENGINE": "mlx"]) == .mlx)
        #expect(modelConfig.selectedEngine(environment: ["SUMMIT_ENGINE": "llama.cpp"]) == .llamaCpp)
        #expect(modelConfig.selectedEngine(environment: ["SUMMIT_ENGINE": "nonsense"]) == modelConfig.engine)
    }

    @Test func importChecksTheFormat() throws {
        let store = try tempStore(engine: .llamaCpp, present: [])
        let notGGUF = FileManager.default.temporaryDirectory.appending(path: "x-\(UUID().uuidString).gguf")
        try Data("nope".utf8).write(to: notGGUF)
        #expect(throws: StoreError.self) { try store.importArtifact("router-adapter-gguf", from: notGGUF) }
        let gguf = FileManager.default.temporaryDirectory.appending(path: "y-\(UUID().uuidString).gguf")
        try Data("GGUF1234".utf8).write(to: gguf)
        try store.importArtifact("router-adapter-gguf", from: gguf)
        #expect(try store.status(of: "router-adapter-gguf") == .present)
    }

    @Test func offlineReadinessTreatsAdaptersAsOptional() throws {
        let store = try tempStore(engine: .mlx, present: ["qwen3.5-2b-mlx-4bit", "qwen3.5-0.8b-mlx-4bit"])
        let r = try store.offlineReadiness(for: .mlx)
        #expect(r.ready)
        #expect(r.adapters.values.allSatisfy { !$0 })
        let missing = try store.offlineReadiness(for: .llamaCpp)
        #expect(!missing.ready)
        #expect(missing.missing.contains("qwen3.5-2b-gguf-q4km"))
    }

    @Test func sha256MatchesKnownValue() throws {
        let f = FileManager.default.temporaryDirectory.appending(path: "h-\(UUID().uuidString)")
        try Data("abc".utf8).write(to: f)
        #expect(try ModelDownloader.sha256(of: f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    }
}

@Suite struct ManagerSwitching {
    @Test func adaptersSwitchPerRoleAndRequestsNeverOverlap() async throws {
        let store = try tempStore(engine: .llamaCpp, present: ["qwen3.5-2b-gguf-q4km", "router-adapter-gguf",
                                                               "qwen3.5-0.8b-gguf-q8", "qwen3.5-0.8b-gguf-mmproj"])
        let engines = Engines()
        let manager = ModelManager(engineKind: .llamaCpp, config: store.config, store: store,
                                   makeEngine: { engines.make() })
        let roles: [ModelRole] = [.router, .router, .controller, .router]
        try await withThrowingTaskGroup(of: Void.self) { group in
            for role in roles {
                group.addTask { _ = try await manager.generate(GenerationRequest(role: role, prompt: "x")) }
            }
            try await group.waitForAll()
        }
        let text = engines.all[0].log
        #expect(text.filter { $0.hasPrefix("load:") } == ["load:Qwen3.5-2B-Q4_K_M.gguf"])
        #expect(text.contains("adapter:router.gguf"))
        #expect(text.contains("adapter:none"))  // controller's adapter is not delivered -> plain base model
        #expect(await manager.trainedRoles() == [.router])

        let photo = try await manager.describe(image: Data([1, 2, 3]), instruction: "describe")
        #expect(photo.text == "ground: snow")
        #expect(engines.all.count == 2)  // vision runs in its own engine, text model stays loaded
        #expect(engines.all[1].log.first == "load:Qwen3.5-0.8B-Q8_0.gguf:vision")
        #expect(await manager.status().loadedText == "qwen3.5-2b-gguf-q4km")
        await manager.unloadAll()
        #expect(await manager.status().loadedText == nil)
    }

    @Test func missingBaseModelIsAClearError() async throws {
        let store = try tempStore(engine: .mlx, present: [])
        let manager = ModelManager(engineKind: .mlx, config: store.config, store: store,
                                   makeEngine: { FakeEngine(kind: .mlx) })
        await #expect(throws: StoreError.missing("qwen3.5-2b-mlx-4bit")) {
            _ = try await manager.generate(GenerationRequest(role: .router, prompt: "x"))
        }
    }

    final class Engines: @unchecked Sendable {
        private let lock = NSLock()
        private var made: [FakeEngine] = []
        var all: [FakeEngine] { lock.withLock { made } }
        func make() -> FakeEngine { lock.withLock { let e = FakeEngine(kind: .llamaCpp); made.append(e); return e } }
    }
}

@Suite struct Grammars {
    @Test func labelGrammar() throws {
        let g = try GrammarBuilder.gbnf(for: .labels(["controller", "none"], maxCount: 2))
        #expect(g == "root ::= label (\" \" label)?\nlabel ::= \"controller\" | \"none\"\n")
    }

    @Test func toolGrammarUsesEnumsAndTheTemplateShape() throws {
        let schema = try resources.loadSchema()
        let g = try GrammarBuilder.gbnf(for: .toolCalls(try schema.tools(named: ["set_layer", "trace_route"]),
                                                        maxCalls: 2, orReply: Wording.cannotHelp))
        #expect(g.contains(#"root ::= call ("\n" call)? | "I can help with the map"#))
        #expect(g.contains(#""<tool_call>\n<function=set_layer>\n""#))
        #expect(g.contains(#"("slope" | "avalanche" | "routes" | "satellite" | "topo")"#))
        #expect(g.contains(#"("true" | "false" | "True" | "False")"#))
        #expect(g.contains(#"("25" | "30" | "35")"#))
        #expect(g.contains(#""Hörnli hut""#))
    }
}
