import Foundation
import SummitCore
import SummitGradium
import Testing

enum BundlePaths {
    static let package = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent()
    static let repo = package.deletingLastPathComponent().deletingLastPathComponent()
    static let models = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_MODELS_DIR"]
        ?? NSHomeDirectory() + "/summit-assets/models/summit")
    static let config = try! ModelConfig.load(from: package.appending(path: "Config/summit-models.json"))
    static let store = ModelStore(directory: models, config: config)
    static let llamaReady = (try? store.offlineReadiness(for: .llamaCpp).ready) == true
}

@Suite struct Secrets {
    @Test func envFileParsing() {
        let parsed = SummitSecrets.parseEnvFile("""
            # comment
            GRADIUM_API_KEY=gsk_abc
            export TAVILY_API_KEY="tvly-123"
            VONAGE_API_KEY='v1'
            VONAGE_API_SECRET=
            HACKATHON_MCP_URL=https://not-for-the-app
            """)
        let s = SummitSecrets.from(variables: parsed)
        #expect(s.gradiumAPIKey == "gsk_abc" && s.tavilyAPIKey == "tvly-123" && s.vonageAPIKey == "v1")
        #expect(s.vonageAPISecret == nil)
        #expect(s.presentNames == ["GRADIUM_API_KEY", "TAVILY_API_KEY", "VONAGE_API_KEY"])
    }

    @Test func onlyAppKeysAreWrittenAndTheFileIsPrivate() throws {
        let dir = FileManager.default.temporaryDirectory.appending(path: "secrets-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let file = dir.appending(path: "secrets.json")
        try SummitSecrets.from(variables: ["GRADIUM_API_KEY": "gsk_x", "HACKATHON_MCP_URL": "https://x"]).write(to: file)
        let text = try String(contentsOf: file, encoding: .utf8)
        #expect(text.contains("GRADIUM_API_KEY") && !text.contains("HACKATHON_MCP_URL"))
        let mode = try FileManager.default.attributesOfItem(atPath: file.path)[.posixPermissions] as? Int
        #expect(mode == 0o600)
        // The environment wins over the bundled file.
        #expect(SummitSecrets.load(bundledFile: file, environment: ["GRADIUM_API_KEY": "gsk_env"]).gradiumAPIKey == "gsk_env")
        #expect(SummitSecrets.load(bundledFile: file, environment: [:]).gradiumAPIKey == "gsk_x")
        try FileManager.default.removeItem(at: dir)
    }
}

/// Build the app's SummitAssets folder, make it read-only like an installed app, and run the router, Phonon and
/// WhisperKit from it with nothing downloaded.
@Suite(.serialized) struct ShippedBundle {
    @Test(.enabled(if: BundlePaths.llamaReady))
    func everythingRunsFromTheReadOnlyBundle() async throws {
        let fm = FileManager.default
        let work = fm.temporaryDirectory.appending(path: "summit-bundle-\(UUID().uuidString)")
        let writable = work.appending(path: "AppSupport/SummitModels")
        defer {
            _ = try? Process.run(URL(fileURLWithPath: "/bin/chmod"), arguments: ["-R", "u+w", work.path]).waitUntilExit()
            try? fm.removeItem(at: work)
        }
        let manifest = try AppAssets.build(engine: .llamaCpp, store: BundlePaths.store, repoRoot: BundlePaths.repo,
                                           into: work)
        let assets = work.appending(path: AppAssets.folderName)
        print("bundle: \(manifest.bytes / 1_048_576) MB, \(manifest.artifacts)")
        for id in ["qwen3.5-2b-gguf-q4km", "qwen3.5-0.8b-gguf-q8", "qwen3.5-0.8b-gguf-mmproj", "whisper-base-coreml",
                   "phonon-31m-en"] {
            #expect(manifest.artifacts.contains(id))
        }
        #expect(fm.fileExists(atPath: assets.appending(path: "shared/tools.json").path))
        #expect(fm.fileExists(atPath: assets.appending(path: "terrain/public/data/places.json").path))
        // An installed app's bundle is read-only.
        let chmod = try Process.run(URL(fileURLWithPath: "/bin/chmod"), arguments: ["-R", "a-w", assets.path])
        chmod.waitUntilExit()

        let summit = try SummitApp.fromFolder(assets, writableModels: writable, environment: [:])
        #expect(summit.config.engine == .llamaCpp)
        #expect(try summit.store.isBundled("qwen3.5-2b-gguf-q4km"))

        let models = try summit.makeModels(environment: [:])
        let router = TaskRouter(model: models, systemPrompt: try summit.resources.text("shared/prompts/router.txt"))
        let decision = try await router.route("fly to the hornli hut")
        #expect(decision.labels == [.controller])
        await models.unloadAll()

        let voice = try summit.makeOfflineSpeech()  // installs Phonon from the bundle, no download
        let (audio, report) = try await voice.synthesize("Fly to the Hörnli hut.")
        #expect(audio.seconds > 0.5)
        let ears = try summit.makeSpeechToText()
        let heard = try await ears.transcribe(audio)
        await ears.unload()
        print("router: \(decision.raw); phonon first audio \(report.timeToFirstAudioMilliseconds) ms; heard: \(heard.text)")
        #expect(heard.text.contains("fly to the"))

        // Only Phonon was copied into the writable folder; every other model was read from the bundle.
        let copied = try fm.contentsOfDirectory(atPath: writable.path)
        #expect(copied == ["voice"])
        #expect(try fm.contentsOfDirectory(atPath: writable.appending(path: "voice").path) == ["phonon-31m-en"])
        // Without a key, speech is Phonon alone.
        #expect(try summit.makeSpeech(connectivity: FixedConnectivity(online: true)).name == "phonon")
    }
}
