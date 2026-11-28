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
        if a.kind == .speechToText || a.kind == .textToSpeech {
            for file in a.kind == .speechToText
                ? ["openai_whisper-base/AudioEncoder.mlmodelc", "tokenizers/models/openai/whisper-base/tokenizer.json"]
                : ["bundle.json"] {
                let f = url.appending(path: file)
                try FileManager.default.createDirectory(at: f.deletingLastPathComponent(), withIntermediateDirectories: true)
                try Data("{}".utf8).write(to: f)
            }
        } else if a.engine == .llamaCpp {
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
            #expect(ids.allSatisfy { id in
                let a = try? modelConfig.artifact(id)
                return a?.engine == engine || (a?.engine == nil && modelConfig.voiceArtifactIDs.contains(id))
            })
            #expect(ids.contains("whisper-base-coreml") && ids.contains("phonon-31m-en"))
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
        let partial = try tempStore(engine: .mlx, present: ["qwen3.5-2b-mlx-4bit", "qwen3.5-0.8b-mlx-4bit"])
        #expect(try partial.offlineReadiness(for: .mlx).missing == ["whisper-base-coreml", "phonon-31m-en"])
        let store = try tempStore(engine: .mlx, present: ["qwen3.5-2b-mlx-4bit", "qwen3.5-0.8b-mlx-4bit",
                                                          "whisper-base-coreml", "phonon-31m-en"])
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

    @Test func visionSwapKeepsTextAndDescriberApart() async throws {
        let store = try tempStore(engine: .llamaCpp, present: ["qwen3.5-2b-gguf-q4km", "qwen3.5-0.8b-gguf-q8",
                                                               "qwen3.5-0.8b-gguf-mmproj"])
        var config = store.config
        config.engines["llama.cpp"]?.vision?.swapWithText = true
        let swapped = ModelStore(directory: store.directory, config: config)
        let engines = Engines()
        let manager = ModelManager(engineKind: .llamaCpp, config: config, store: swapped,
                                   makeEngine: { engines.make() })
        _ = try await manager.generate(GenerationRequest(role: .router, prompt: "x"))
        _ = try await manager.describe(image: Data([1, 2, 3]), instruction: "describe")
        // The text model left before the describer loaded, and the describer left right after its answer.
        #expect(engines.all[0].log.last == "unload")
        #expect(engines.all[1].log.first == "load:Qwen3.5-0.8B-Q8_0.gguf:vision")
        #expect(engines.all[1].log.last == "unload")
        #expect(await manager.status().loadedText == nil)
        #expect(await manager.status().visionLoaded == false)
        _ = try await manager.generate(GenerationRequest(role: .router, prompt: "x"))
        #expect(engines.all[0].log.filter { $0.hasPrefix("load:") }.count == 2)  // reloaded for the next request
        #expect(await manager.status().loadedText == "qwen3.5-2b-gguf-q4km")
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

import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

/// A full-size iPhone-style photo: 4032x3024 HEIC, EXIF orientation 6 (portrait, rotated 90 degrees).
func iPhoneStylePhoto() throws -> Data {
    let jpeg = try Data(contentsOf: packageRoot.appending(path: "Tests/SummitCoreTests/Fixtures/crevasse.jpg"))
    let source = try #require(CGImageSourceCreateWithData(jpeg as CFData, nil))
    let small = try #require(CGImageSourceCreateImageAtIndex(source, 0, nil))
    let context = try #require(CGContext(data: nil, width: 4032, height: 3024, bitsPerComponent: 8, bytesPerRow: 0,
                                         space: CGColorSpaceCreateDeviceRGB(),
                                         bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue))
    context.interpolationQuality = .high
    context.draw(small, in: CGRect(x: 0, y: 0, width: 4032, height: 3024))
    let big = try #require(context.makeImage())
    let out = NSMutableData()
    let destination = try #require(CGImageDestinationCreateWithData(out, UTType.heic.identifier as CFString, 1, nil))
    CGImageDestinationAddImage(destination, big, [kCGImagePropertyOrientation: 6] as CFDictionary)
    #expect(CGImageDestinationFinalize(destination))
    return out as Data
}

@Suite struct Photos {
    @Test func heicIsDecodedUprightAndSmall() throws {
        let heic = try iPhoneStylePhoto()
        let image = try ImagePreparation.cgImage(from: heic)
        #expect(max(image.width, image.height) == ImagePreparation.defaultMaxPixelSize)
        #expect(image.height > image.width)  // orientation 6 applied: landscape pixels shown as portrait
        let rgb = try ImagePreparation.rgb(image)
        #expect(rgb.pixels.count == rgb.width * rgb.height * 3)
    }

    @Test func notAnImageIsAClearError() {
        #expect(throws: EngineError.self) { _ = try ImagePreparation.cgImage(from: Data("hello".utf8)) }
    }
}

@Suite struct FailureRecovery {
    /// An engine whose first adapter switch fails.
    final class FlakyAdapterEngine: InferenceEngine, @unchecked Sendable {
        let kind = EngineKind.llamaCpp
        let capabilities = EngineCapabilities(vision: false, runtimeAdapters: true, constrainedDecoding: false)
        private let lock = NSLock()
        private var failures = 1
        private(set) var adapterCalls = 0
        func load(_ files: ModelFiles) async throws -> LoadReport {
            LoadReport(engine: kind, model: "m", milliseconds: 0, memory: .process())
        }
        func unload() async {}
        func setAdapter(_ adapter: URL?) async throws {
            let fail = lock.withLock { () -> Bool in adapterCalls += 1; defer { failures -= 1 }; return failures > 0 }
            if fail { throw EngineError.adapterFailed("first try") }
        }
        func generate(_ request: EngineRequest) async throws -> EngineOutput {
            EngineOutput(text: "controller", metrics: GenerationMetrics(engine: "x", promptTokens: 0, generatedTokens: 0,
                         prefillMilliseconds: 0, decodeMilliseconds: 0, memory: .process()))
        }
        func memory() async -> MemorySnapshot { .process() }
    }

    @Test func aFailedAdapterSwitchIsRetried() async throws {
        let store = try tempStore(engine: .llamaCpp, present: ["qwen3.5-2b-gguf-q4km", "router-adapter-gguf"])
        let engine = FlakyAdapterEngine()
        let manager = ModelManager(engineKind: .llamaCpp, config: store.config, store: store, makeEngine: { engine })
        await #expect(throws: EngineError.self) {
            _ = try await manager.generate(GenerationRequest(role: .router, prompt: "x"))
        }
        _ = try await manager.generate(GenerationRequest(role: .router, prompt: "x"))
        #expect(engine.adapterCalls == 2)
        #expect(await manager.status().activeAdapter == "router.gguf")
    }
}

@Suite struct JSONGrammar {
    @Test func optionalPropertiesNeverLeaveAStrayComma() throws {
        let allOptional = try JSONValue.parse(#"{"type":"object","properties":{"a":{"type":"integer"},"b":{"type":"integer"}},"required":[]}"#)
        let g = try GrammarBuilder.gbnf(for: .json(allOptional))
        #expect(g.contains(#"root-value ::= "{" ws ("\"a\"" ws ":" ws int ws ("," ws "\"b\"" ws ":" ws int ws)? | "\"b\"" ws ":" ws int ws)? "}""#))
        let mixed = try JSONValue.parse(#"{"type":"object","properties":{"opt":{"type":"integer"},"req":{"type":"integer"}},"required":["req"]}"#)
        #expect(try GrammarBuilder.gbnf(for: .json(mixed)).contains(#""{" ws "\"req\"" ws ":" ws int ws ("," ws "\"opt\""#))
    }
}

@Suite struct AdapterDownloadLayout {
    @Test func sharedRepoFolderIsDropped() {
        #expect(ModelStore.commonFolder(["mlx/router/adapter_config.json", "mlx/router/adapter_model.safetensors"]) == "mlx/router/")
        #expect(ModelStore.commonFolder(["config.json", "model.safetensors"]) == "")
        #expect(ModelStore.commonFolder(["mlx/router/a.json", "mlx/emergency/b.json"]) == "mlx/")
        let artifact = ModelConfig.Artifact(engine: .mlx, kind: .adapter, path: "mlx/adapters/router", source: .init(
            repo: "summit-team/summit-adapters", revision: nil,
            files: [.init(path: "mlx/router/adapter_config.json", size: nil, sha256: nil),
                    .init(path: "mlx/router/adapter_model.safetensors", size: nil, sha256: nil)]))
        let root = URL(fileURLWithPath: "/m/mlx/adapters/router")
        #expect(ModelStore.destination(of: artifact.source!.files[0], artifact: artifact, root: root).path
                == "/m/mlx/adapters/router/adapter_config.json")
        let gguf = ModelConfig.Artifact(engine: .llamaCpp, kind: .adapter, path: "gguf/adapters/router.gguf", source: .init(
            repo: "summit-team/summit-adapters", revision: nil, files: [.init(path: "gguf/router.gguf", size: nil, sha256: nil)]))
        #expect(ModelStore.destination(of: gguf.source!.files[0], artifact: gguf, root: URL(fileURLWithPath: "/m/gguf/adapters/router.gguf")).path
                == "/m/gguf/adapters/router.gguf")
    }
}
