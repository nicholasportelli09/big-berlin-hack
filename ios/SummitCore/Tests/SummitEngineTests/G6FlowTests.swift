import Foundation
import SummitCore
import Testing

/// Merge gate G6's sequence without the phone (Wiktor, 29 Nov 10:30: not on his iPhone; the app itself cannot run in the
/// Simulator, its llama.cpp framework has no simulator slice): the app's own shipped `ios/SummitAssets` (same models,
/// adapters, voices, data and config), ten requests each spoken by Phonon and heard by WhisperKit before the turn, then
/// three hazard photos through the describer and the interpreter, one after another as in the app. Times and the
/// process's memory per step. No UI and no map: this is the backend on a Mac, not the phone. Skipped unless SUMMIT_G6=1:
///   SUMMIT_G6=1 SUMMIT_G6_PHOTOS=<folder of .jpg> xcodebuild test ... -only-testing:SummitEngineTests/G6Flow
@Suite(.serialized) struct G6Flow {
    static let env = ProcessInfo.processInfo.environment
    static let assets = PipelinePaths.repo.appending(path: "ios/SummitAssets")
    static let enabled = env["SUMMIT_G6"] == "1"
        && FileManager.default.fileExists(atPath: assets.appending(path: "Config/summit-models.json").path)

    static let requests = [
        "show me the slope layer",
        "fly to the hornli hut and whats the avalanche danger there",
        "find a walking route to the gandegg hut",
        "not that way go through trockener steg nothing steeper than twenty five degrees",
        "where am i",
        "my friend twisted his ankle what should i do",
        "zoom out",
        "how high is the matterhorn",
        "my friend fell his leg is broken he is conscious there are two of us",
        "tell me a joke",
    ]

    @Test(.enabled(if: enabled))
    func tenSpokenRequestsAndThreePhotos() async throws {
        let writable = FileManager.default.temporaryDirectory.appending(path: "summit-g6-\(UUID().uuidString)")
        defer { try? FileManager.default.removeItem(at: writable) }
        let launched = ContinuousClock.now
        let summit = try SummitApp.fromFolder(Self.assets, writableModels: writable, environment: [:])
        let models = try summit.makeModels(environment: [:])
        let ears: SpeechToText = try summit.makeSpeechToText()
        let voice: TextToSpeech = try summit.makeOfflineSpeech()
        let demo = FixedLocation(Position(latitude: 45.99064, longitude: 7.70628, elevationM: 2559, headingDeg: 245,
                                          accuracyM: nil, timestamp: Date()))
        let pipeline = try summit.makePipeline(models: models, location: demo)
        var lines = ["G6 sequence on this Mac (SummitCore from ios/SummitAssets; no UI, not the phone)",
                     "engine \(models.engineKind.rawValue), trained roles \(await models.trainedRoles().map(\.rawValue).sorted())",
                     "set up in \(Self.ms(since: launched)) ms; footprint \(Self.mb()) MB"]
        var answered = 0
        var spokenOK = 0
        // SUMMIT_G6_SAID="a|b": other sentences (to check a demo phrasing); the default is the G6 list.
        let requests = Self.env["SUMMIT_G6_SAID"].map { $0.split(separator: "|").map(String.init) } ?? Self.requests
        for (i, said) in requests.enumerated() {
            let start = ContinuousClock.now
            let (audio, speech) = try await voice.synthesize(said)
            let ttsMs = Self.ms(since: start)
            let heardStart = ContinuousClock.now
            let heard = try await ears.transcribe(audio)
            let asrMs = Self.ms(since: heardStart)
            let turnStart = ContinuousClock.now
            let plan = await pipeline.handle(transcript: Self.normalized(heard.text))
            let turnMs = Self.ms(since: turnStart)
            let calls = plan.steps.map { "\($0.call.name) \($0.call.pageArguments)" }
            let ok = !plan.steps.isEmpty || plan.sentence != nil
            answered += ok ? 1 : 0
            spokenOK += Self.normalized(heard.text) == Self.normalized(said) ? 1 : 0
            lines.append(String(format: "%02d said \"%@\"", i + 1, said))
            lines.append("   heard \"\(heard.text)\" (Phonon \(speech.audioSeconds) s audio, \(ttsMs) ms; WhisperKit \(asrMs) ms)")
            lines.append("   router \(plan.trace.first { $0.stage == "router" }?.output ?? "-"); calls \(calls); "
                         + "says \(plan.sentence ?? "(the page's sentence)")")
            lines.append("   turn \(turnMs) ms; footprint \(Self.mb()) MB, peak \(Self.peakMB()) MB")
            #expect(ok, "\(said): nothing to do and nothing to say")
        }
        let photos = (try? FileManager.default.contentsOfDirectory(
            at: URL(fileURLWithPath: Self.env["SUMMIT_G6_PHOTOS"] ?? "/nonexistent"), includingPropertiesForKeys: nil)) ?? []
        for photo in photos.filter({ $0.pathExtension.lowercased() == "jpg" }).sorted(by: { $0.lastPathComponent < $1.lastPathComponent }).prefix(3) {
            let start = ContinuousClock.now
            let plan = await pipeline.assess(photo: try Data(contentsOf: photo), said: "check this", goal: "Gandegg hut",
                                             cameFrom: nil)
            let assessMs = Self.ms(since: start)
            await models.unloadVision()  // the app does this when the camera screen closes
            let calls = plan.steps.map { "\($0.call.name) \($0.call.pageArguments)" }
            lines.append("photo \(photo.lastPathComponent): \(calls) in \(assessMs) ms; "
                         + "trace \(plan.trace.map { "\($0.stage) \($0.milliseconds) ms" }); "
                         + "after unloadVision footprint \(Self.mb()) MB, peak \(Self.peakMB()) MB")
            #expect(!plan.steps.isEmpty || plan.sentence != nil, "\(photo.lastPathComponent): no answer")
        }
        await models.unloadAll()
        lines.append("answered \(answered)/\(requests.count) requests; heard word for word \(spokenOK)/\(requests.count); "
                     + "process peak footprint \(Self.peakMB()) MB (Mac, not the phone); total \(Self.ms(since: launched) / 1000) s")
        let report = lines.joined(separator: "\n")
        print(report)
        let dir = PipelinePaths.repo.appending(path: "ios/SummitCore/.build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try report.write(to: dir.appending(path: Self.env["SUMMIT_G6_SAID"] == nil ? "g6-mac.txt" : "g6-said.txt"),
                         atomically: true, encoding: .utf8)
    }

    static func ms(since start: ContinuousClock.Instant) -> Int {
        let d = ContinuousClock.now - start
        return Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
    }

    static func mb() -> Int { MemorySnapshot.process().processFootprint / 1_048_576 }
    static func peakMB() -> Int { MemorySnapshot.process().processPeakFootprint / 1_048_576 }

    /// As the app does: lowercase, no punctuation (the models were trained on speech-recognition output).
    static func normalized(_ text: String) -> String {
        let kept = text.lowercased().map { $0.isLetter || $0.isNumber || $0 == "'" || $0 == "’" ? $0 : " " }
        return String(kept).split(separator: " ").joined(separator: " ")
    }
}
