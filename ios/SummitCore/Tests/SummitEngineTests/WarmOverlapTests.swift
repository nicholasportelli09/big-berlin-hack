import Foundation
import SummitCore
import Testing

/// The app's launch warm-up (ios/Summit/Voice/CorePipeline.swift `warm`), measured on this Mac from a SummitAssets
/// folder: one one-token request per role with its real prompt and tools, one silent transcription (WhisperKit) and one
/// unplayed sentence (Phonon). `SUMMIT_WARM=sequential` runs them in the old order (voice after every role's prompt),
/// `SUMMIT_WARM=overlap` runs the voice next to the models as the app now does. Run each mode in its own process (first
/// loads). Skipped unless SUMMIT_WARM is set; SUMMIT_WARM_ASSETS points at the folder (default: ios/SummitAssets).
///   SUMMIT_WARM=overlap xcodebuild test-without-building ... -only-testing:SummitEngineTests/WarmOverlap
@Suite(.serialized) struct WarmOverlap {
    static let env = ProcessInfo.processInfo.environment
    static let assets = env["SUMMIT_WARM_ASSETS"].map { URL(fileURLWithPath: $0) }
        ?? PipelinePaths.repo.appending(path: "ios/SummitAssets")
    static let mode = env["SUMMIT_WARM"]
    static let enabled = mode != nil
        && FileManager.default.fileExists(atPath: assets.appending(path: "Config/summit-models.json").path)

    @Test(.enabled(if: enabled))
    func launchWarmUp() async throws {
        let writable = FileManager.default.temporaryDirectory.appending(path: "summit-warm-\(UUID().uuidString)")
        defer { try? FileManager.default.removeItem(at: writable) }
        let start = ContinuousClock.now
        let summit = try SummitApp.fromFolder(Self.assets, writableModels: writable, environment: [:])
        let models = try summit.makeModels(environment: [:])
        let ears: SpeechToText = try summit.makeSpeechToText()
        let voice: TextToSpeech = try summit.makeOfflineSpeech()
        let resources = summit.resources
        let setUp = G6Flow.ms(since: start)

        func warmModels() async -> Int {
            if let schema = try? resources.loadSchema(), let catalog = try? resources.loadCatalog() {
                if let router = try? resources.text(catalog.router.promptPath) {
                    _ = try? await models.generate(GenerationRequest(
                        role: .router, prompt: PromptBuilder.render(system: router, user: "hello"), maxTokens: 1))
                }
                for role: ModelRole in [.controller, .emergency, .knowledge, .vision] {
                    guard let spec = catalog.specialists[role], let prompt = try? resources.text(spec.promptPath),
                          let tools = try? schema.definitions(for: spec.tools) else { continue }
                    _ = try? await models.generate(GenerationRequest(
                        role: role, prompt: PromptBuilder.render(system: prompt, user: "hello", tools: tools),
                        maxTokens: 1))
                }
            }
            return G6Flow.ms(since: start)
        }
        func warmVoice() async -> (whisper: Int, voice: Int) {
            _ = try? await ears.transcribe(AudioChunk(samples: [Float](repeating: 0, count: 16_000), sampleRate: 16_000))
            let whisper = G6Flow.ms(since: start)
            _ = try? await voice.synthesize("Ready.")
            return (whisper, G6Flow.ms(since: start))
        }

        let modelsMs: Int
        let v: (whisper: Int, voice: Int)
        if Self.mode == "sequential" {
            modelsMs = await warmModels()
            v = await warmVoice()
        } else {
            async let voiceDone = warmVoice()
            modelsMs = await warmModels()
            v = await voiceDone
        }
        let line = "warm-up \(Self.mode ?? "-") (Mac, \(models.engineKind.rawValue)): set up \(setUp) ms; "
            + "WhisperKit ready at \(v.whisper) ms; Phonon ready at \(v.voice) ms; models ready at \(modelsMs) ms; "
            + "all ready at \(max(modelsMs, v.voice)) ms; peak footprint \(G6Flow.peakMB()) MB"
        print(line)
        let dir = PipelinePaths.repo.appending(path: "ios/SummitCore/.build/engine-reports")
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let file = dir.appending(path: "warm-\(Self.mode ?? "-").txt")
        try (line + "\n").write(to: file, atomically: true, encoding: .utf8)
        #expect(modelsMs > 0)
    }
}
