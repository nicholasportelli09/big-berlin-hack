// The on-device backend behind the app's CommandPipeline (SummitCore, everything from SummitAssets in the app):
// microphone -> WhisperKit -> router -> specialists (llama.cpp, the five trained adapters) -> checked calls: the
// page calls go to the map, the backend's own sentence is shown and said (Gradium with signal, Phonon offline).
// The camera check runs the describer and the vision interpreter. Without SummitAssets the app keeps the scripted
// stand-in, which also stays selectable with the launch argument `-scripted`.

#if canImport(SummitCore)
import AVFoundation
import Foundation
import SummitCore
import UIKit

final class CorePipeline: CommandPipeline {
    let pipeline: SummitPipeline
    let models: ModelManager
    let ears: SpeechToText
    let tts: TextToSpeech
    let summit: SummitCore.SummitApp
    /// The goal of the route on screen, so a hazard the camera finds can be routed around (set by AppState).
    var goal: String?
    var cameFrom: String?
    /// Timings of the last turn, for the log.
    private(set) var lastTrace: [String] = []
    /// Hears "interpret" when the photo has been looked at and the interpreter starts (the camera's progress line).
    var onAssessStep: (@MainActor (String) -> Void)?
    /// Hears the router's labels as soon as it has decided (the listening overlay's line).
    var onRouted: (@MainActor ([String]) -> Void)?
    /// What WhisperKit heard last.
    private(set) var lastHeard = ""

    private let recorder = Recorder()
    let location: DemoAwareLocation
    private var keepAlive: [AnyObject] = []

    private init(summit: SummitCore.SummitApp, pipeline: SummitPipeline, models: ModelManager, ears: SpeechToText,
                 tts: TextToSpeech, location: DemoAwareLocation) {
        self.summit = summit
        self.location = location
        self.pipeline = pipeline
        self.models = models
        self.ears = ears
        self.tts = tts
    }

    /// True when the app was launched for an unattended run: no permission prompts (no GPS, no microphone).
    static let unattended = unattendedRun

    /// The backend when SummitAssets is in the app (and `-scripted` was not given), else the scripted stand-in.
    static func make() -> CommandPipeline {
        guard !CommandLine.arguments.contains("-scripted") else { return ScriptedPipeline() }
        do {
            let summit = try SummitCore.SummitApp.fromBundle()
            configureAudioSession()
            let network = NetworkConnectivity()
            network.start()
            let models = try summit.makeModels()
            let ears = try summit.makeSpeechToText()
            let tts = try summit.makeSpeech(connectivity: network)
            DemoPosition.applyLaunchArgument()
            if !unattended && AVAudioApplication.shared.recordPermission == .undetermined {
                AVAudioApplication.requestRecordPermission { _ in }  // at launch, so the first press is not spent on it
            }
            let gps: SummitTools.LocationProvider? = unattended ? nil : CoreLocationProvider(timeoutS: 3)
            let location = DemoAwareLocation(gps: gps)
            let pipeline = try summit.makePipeline(models: models, location: location)
            let core = CorePipeline(summit: summit, pipeline: pipeline, models: models, ears: ears, tts: tts,
                                    location: location)
            // The SLF bulletin and the Tavily trip briefing refresh themselves when there is signal.
            if let bulletins = summit.makeBulletinAutoRefresh() {
                bulletins.start()
                core.keepAlive.append(bulletins)
            }
            if let briefing = summit.makeBriefingAutoRefresh(connectivity: network) {
                Task { await briefing.start(network: network) }
                core.keepAlive.append(briefing)
            }
            core.keepAlive.append(network)
            let warning = NotificationCenter.default.addObserver(
                forName: UIApplication.didReceiveMemoryWarningNotification, object: nil, queue: nil) { _ in
                print("[summit] memory warning: unloading the describer")
                Task { await models.unloadVision() }
            }
            core.keepAlive.append(warning as AnyObject)
            Self.engine = models.engineKind.rawValue
            print("[summit] on-device backend: \(models.engineKind.rawValue), voice \(tts.name)")
            // Load the 2B and read every role's prompt, then the voice models, in the background.
            let resources = summit.resources
            Task.detached(priority: .utility) { await warm(models, resources: resources, ears: ears, tts: tts) }
            return core
        } catch {
            print("[summit] on-device backend unavailable (\(error)); using the scripted pipeline")
            return ScriptedPipeline()
        }
    }

    /// The microphone and the voice share one audio session, set once: no category switch between talking and
    /// listening (both voices deliver 24 kHz mono).
    static func configureAudioSession() {
        let session = AVAudioSession.sharedInstance()
        do {
            if unattended && !CommandLine.arguments.contains("-summit-mic-test") {
                // No microphone in an unattended run: a recording session could ask for permission.
                try session.setCategory(.playback, mode: .default, options: [.duckOthers])
            } else {
                try session.setCategory(.playAndRecord, mode: .default,
                                        options: [.defaultToSpeaker, .duckOthers, .allowBluetoothA2DP])
            }
            try session.setActive(true)
        } catch {
            print("[summit] audio session: \(error)")
        }
    }

    /// Warms everything the first spoken turn needs, at launch and in the background, so the first command after
    /// launch does not pay for the loads: WhisperKit and Phonon load (one silent transcription, one unplayed
    /// sentence) at the same time as the models (one one-token request per role with its real prompt and tools,
    /// router first, which loads the 2B and saves each role's prompt prefix). The voice models run on Core ML and
    /// the 2B on llama.cpp's Metal, so the two loads overlap instead of adding up (WhisperKit's ~9 s first load used
    /// to start only after every role's prompt had been read).
    static func warm(_ manager: ModelManager, resources: SummitResources, ears: SpeechToText, tts: TextToSpeech) async {
        let start = Date()
        async let voice: Void = warmVoice(ears: ears, tts: tts, start: start)
        if let schema = try? resources.loadSchema(), let catalog = try? resources.loadCatalog() {
            if let router = try? resources.text(catalog.router.promptPath) {
                _ = try? await manager.generate(GenerationRequest(
                    role: .router, prompt: PromptBuilder.render(system: router, user: "hello"), maxTokens: 1))
            }
            for role: ModelRole in [.controller, .emergency, .knowledge, .vision] {
                guard let spec = catalog.specialists[role], let prompt = try? resources.text(spec.promptPath),
                      let tools = try? schema.definitions(for: spec.tools) else { continue }
                _ = try? await manager.generate(GenerationRequest(
                    role: role, prompt: PromptBuilder.render(system: prompt, user: "hello", tools: tools), maxTokens: 1))
            }
        }
        modelsWarmedAt = Date()
        print("[summit] models loaded, every role's prompt read in \(Int(Date().timeIntervalSince(start) * 1000)) ms")
        await voice
        warmedAt = Date()
        print("[summit] models and voice ready after \(Int(Date().timeIntervalSince(start) * 1000)) ms")
        let ready = onWarm
        await MainActor.run { ready?() }
    }

    private static func warmVoice(ears: SpeechToText, tts: TextToSpeech, start: Date) async {
        _ = try? await ears.transcribe(AudioChunk(samples: [Float](repeating: 0, count: 16_000), sampleRate: 16_000))
        if let both = tts as? FallbackSpeech {
            _ = try? await both.offline.synthesize("Ready.")
        } else {
            _ = try? await tts.synthesize("Ready.")
        }
        voiceWarmedAt = Date()
        print("[summit] voice ready after \(Int(Date().timeIntervalSince(start) * 1000)) ms")
    }

    /// Called on the main thread once the models and the voice are warm (AppState drops "Getting ready…").
    nonisolated(unsafe) static var onWarm: (() -> Void)?
    /// When WhisperKit and Phonon finished warming up; nil while it runs.
    nonisolated(unsafe) static var voiceWarmedAt: Date?

    /// When the models, and when everything (models and voice), finished warming up; nil while it runs.
    nonisolated(unsafe) static var modelsWarmedAt: Date?
    nonisolated(unsafe) static var warmedAt: Date?
    /// The engine running the models, for the log.
    nonisolated(unsafe) static var engine = "none"

    // MARK: Speech in

    func startListening(onPartial: @escaping (String, Double) -> Void) {
        recorder.start { level in onPartial("", level) }
    }

    /// Why the last press recorded nothing ("no permission", "no session", "no input", "start failed"), else nil.
    var microphoneProblem: String? { recorder.problem }

    /// The talk button was released: the words WhisperKit heard (the app checks the fixed commands first).
    func finishRecording() async -> String {
        let audio = recorder.stop()
        guard audio.seconds > 0.2 else { lastHeard = ""; return "" }
        let heard = (try? await ears.transcribe(audio))?.text ?? ""
        lastHeard = heard
        return heard
    }

    func finishListening() async -> Turn {
        await turn(for: await finishRecording())
    }

    // MARK: Turns

    /// Text in, the page calls and the backend's sentence and report out. Transcripts are lowercased and stripped of
    /// punctuation, as the models were trained on speech-recognition output.
    func turn(for transcript: String) async -> Turn {
        let routed = onRouted
        let plan = await pipeline.handle(transcript: Self.normalized(transcript),
                                         onRouted: { labels in Task { @MainActor in routed?(labels) } })
        lastTrace = plan.trace.map { "\($0.stage) \($0.milliseconds) ms: \($0.output)" }
        var turn = Self.turn(plan, transcript: transcript)
        if DemoPosition.enabled, let sentence = turn.sentence,
           plan.steps.contains(where: { ["get_my_position", "create_emergency_report"].contains($0.call.name) }) {
            turn.sentence = "Demo position. " + sentence
        }
        return turn
    }

    func assess(photo: UIImage?) async -> Turn {
        guard let data = photo?.jpegData(compressionQuality: 0.9) else {
            return Turn(transcript: "", calls: [], sentence: "There is no photo to check.")
        }
        let step = onAssessStep
        let plan = await pipeline.assess(photo: data, said: "check this", goal: goal, cameFrom: cameFrom,
                                         onStep: { name in Task { @MainActor in step?(name) } })
        lastTrace = plan.trace.map { "\($0.stage) \($0.milliseconds) ms: \($0.output)" }
        return Self.turn(plan, transcript: "")
    }

    /// The camera opened: load the describer while the user frames the shot (the first photo used to wait ~10 s
    /// for this load on the phone).
    func cameraOpened() {
        Task.detached(priority: .userInitiated) { [models] in await models.loadVision() }
    }

    /// The camera closed: free the describer (the 0.8B and its projector) until the next photo.
    func cameraClosed() {
        Task { await models.unloadVision() }
    }

    static func turn(_ plan: TurnPlan, transcript: String) -> Turn {
        Turn(transcript: transcript,
             calls: plan.pageCalls.map { ToolCall(name: $0.name, arguments: $0.pageArguments) },
             sentence: plan.sentence, report: plan.emergency.map(Self.payload))
    }

    static func normalized(_ transcript: String) -> String {
        let kept = transcript.lowercased().map { $0.isLetter || $0.isNumber || $0 == "'" || $0 == "’" ? $0 : " " }
        return String(kept).split(separator: " ").joined(separator: " ")
    }

    /// A report made here when the page could not make one (the map is not ready or its web process ended): the
    /// position from GPS (or the demo spot, said as such), Swiss coordinates, nothing guessed (review F10).
    func nativeReport(transcript: String) async -> EmergencyPayload {
        // The phone's own fix, the demo spot when the switch is on (said as such), else no position at all: a real
        // report never carries made-up coordinates (review F1).
        guard let p = try? await location.current() else {
            let rescue = RescueReport(lat: 0, lon: 0, elevation_m: nil, accuracy_m: nil, lv95: [], incident_type: "other",
                                      transcript: transcript)
            return EmergencyPayload(report: rescue, near: nil, incident: "Emergency", injury: nil, positionSource: "none",
                                    readout: "Emergency. Position unknown: the phone has no GPS fix.")
        }
        let demo = DemoAwareLocation.isDemo(p)
        let (e, n) = Geo.lv95(lat: p.latitude, lon: p.longitude)
        var readout = "Emergency. "
        if demo { readout += "Demo position, not a GPS fix: " }
        readout += "Swiss coordinates \(Int(e.rounded())), \(Int(n.rounded()))."
        if let m = p.elevationM { readout += " \(Int(m.rounded())) metres." }
        let rescue = RescueReport(lat: p.latitude, lon: p.longitude, elevation_m: p.elevationM, accuracy_m: p.accuracyM,
                                  lv95: [e.rounded(), n.rounded()], incident_type: "other", transcript: transcript)
        return EmergencyPayload(report: rescue, near: nil, incident: "Emergency", injury: nil,
                                positionSource: demo ? "default" : "gps", readout: readout)
    }

    /// The backend's rescue report as the emergency screen's payload, for when the page's own one does not arrive.
    static func payload(_ report: SummitContract.EmergencyReport) -> EmergencyPayload {
        let arguments = report.call.pageArguments
        let type = arguments["incident_type"] as? String ?? "other"
        let injury = arguments["injury"] as? String
        let p = report.position
        let demo = p.map { DemoAwareLocation.isDemo($0) } ?? false
        let rescue = RescueReport(lat: p?.latitude ?? 0, lon: p?.longitude ?? 0,
                                  elevation_m: p?.elevationM, accuracy_m: p?.accuracyM,
                                  lv95: p == nil ? [] : (report.lv95 ?? []), incident_type: type,
                                  casualties: arguments["casualties"] as? Int, group_size: arguments["group_size"] as? Int,
                                  injury: injury, conscious: arguments["conscious"] as? Bool,
                                  breathing: arguments["breathing"] as? Bool, transcript: report.transcript)
        // No fix: no coordinates and "none" (the backend's readout already says the position is unknown, review F1).
        return EmergencyPayload(report: rescue, near: report.nearestPlace,
                                incident: type.prefix(1).uppercased() + type.dropFirst(),
                                injury: injury.map { $0.prefix(1).uppercased() + $0.dropFirst() },
                                positionSource: p == nil ? "none" : (demo ? "default" : "gps"),
                                readout: demo ? "Demo position, not a GPS fix. " + report.readout : report.readout)
    }
}

/// The backend's position: with the demo switch on, the map page's own demo spot by the Schwarzsee (said as "demo
/// position" in answers and rescue readouts); otherwise the phone's GPS as it is, errors included ("no GPS fix yet").
struct DemoAwareLocation: SummitTools.LocationProvider {
    let gps: SummitTools.LocationProvider?
    /// Where the map page puts the user without a fix (terrain/src/summit.js: past the Schwarzsee shore towards the
    /// Hörnli hut, facing 245 degrees).
    static let demo = Position(latitude: 45.99064, longitude: 7.70628, elevationM: 2559, headingDeg: 245,
                               accuracyM: nil, timestamp: Date())

    static func isDemo(_ p: Position) -> Bool { p.latitude == demo.latitude && p.longitude == demo.longitude }

    func current() async throws -> Position {
        if !DemoPosition.enabled, let gps { return try await gps.current() }
        let d = Self.demo
        return Position(latitude: d.latitude, longitude: d.longitude, elevationM: d.elevationM,
                        headingDeg: d.headingDeg, accuracyM: nil, timestamp: Date())
    }
}

/// The microphone while the talk button is held: samples at the input's own rate (WhisperKit resamples).
final class Recorder: @unchecked Sendable {
    private let audio = AVAudioEngine()
    private let lock = NSLock()
    private var samples: [Float] = []
    private var rate = 48_000
    private var running = false
    private var level: ((Double) -> Void)?
    private var observer: NSObjectProtocol?
    /// Why the last start recorded nothing, else nil.
    private(set) var problem: String?

    func start(level: @escaping (Double) -> Void) {
        guard !running else { return }
        problem = nil
        self.level = level
        if observer == nil {
            // iOS can reconfigure audio mid-press (a route or format change): the engine stops; start it again.
            observer = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: audio,
                                                              queue: .main) { [weak self] _ in self?.restart() }
        }
        lock.withLock { samples = []; samples.reserveCapacity(48_000 * 10) }
        // AVAudioEngine raises an Objective-C exception (not catchable in Swift) when a tap goes on an input it cannot
        // record from: a playback-only session (the unattended runs), no microphone permission, no input. Check
        // first; without a microphone the press records nothing (G6 crash, 29 Nov 11:43).
        let session = AVAudioSession.sharedInstance()
        // A session set up for an unattended check plays only: a real press switches it to record (12:43: presses
        // in an app left open by a test launch heard nothing).
        if session.category != .playAndRecord && session.category != .record {
            do {
                try session.setCategory(.playAndRecord, mode: .default,
                                        options: [.defaultToSpeaker, .duckOthers, .allowBluetoothA2DP])
            } catch {
                print("[summit] microphone: the session cannot record: \(error)")
                problem = "no session"
                return
            }
        }
        switch AVAudioApplication.shared.recordPermission {
        case .granted: break
        case .undetermined:
            AVAudioApplication.requestRecordPermission { _ in }
            problem = "no permission"
            return
        default:
            print("[summit] microphone: no permission")
            problem = "no permission"
            return
        }
        let input = audio.inputNode
        input.removeTap(onBus: 0)  // never two taps on one bus (review F4)
        do {
            try session.setActive(true)
            let format = input.outputFormat(forBus: 0)
            guard format.sampleRate > 0, format.channelCount > 0 else {
                print("[summit] microphone: no input")
                problem = "no input"
                return
            }
            rate = Int(format.sampleRate)
            input.installTap(onBus: 0, bufferSize: 2048, format: format) { [weak self] buffer, _ in
                guard let self, let data = buffer.floatChannelData?[0], buffer.frameLength > 0 else { return }
                let chunk = UnsafeBufferPointer(start: data, count: Int(buffer.frameLength))
                var sum: Float = 0
                for s in chunk { sum += s * s }
                self.lock.withLock { self.samples.append(contentsOf: chunk) }
                level(min(1, Double(sqrt(sum / Float(chunk.count))) * 8))
            }
            audio.prepare()
            try audio.start()
            running = true
        } catch {
            input.removeTap(onBus: 0)
            problem = "start failed"
            print("[summit] microphone could not start: \(error)")
        }
    }

    /// After a configuration change: the same recording goes on with the new input format.
    private func restart() {
        guard running, let level else { return }
        let kept = lock.withLock { samples }
        running = false
        audio.inputNode.removeTap(onBus: 0)
        start(level: level)
        lock.withLock { samples = kept + samples }
        print("[summit] microphone restarted after an audio configuration change")
    }

    func stop() -> AudioChunk {
        if running {
            audio.stop()
            running = false
        }
        audio.inputNode.removeTap(onBus: 0)
        return lock.withLock { AudioChunk(samples: samples, sampleRate: rate) }
    }
}

/// The backend's voice for the app's Speaker: Gradium with signal, Phonon offline, streamed as it is made.
final class CoreVoice: VoiceOut, @unchecked Sendable {
    private let tts: TextToSpeech
    private let engine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private let queue = DispatchQueue(label: "summit.voice")
    private var task: Task<Void, Never>?
    private var connectedRate = 0
    private var generation = 0

    /// The voice that spoke the last sentence ("phonon" or "gradium"), for the logs.
    nonisolated(unsafe) static var lastVoice = "none"
    /// `-summit-record-sample` only: each sentence's audio as it is played (its number, the chunk).
    nonisolated(unsafe) static var capture: ((Int, AudioChunk) -> Void)?

    init(tts: TextToSpeech) {
        self.tts = tts
        engine.attach(player)
    }

    func say(_ text: String, onFinish: @escaping () -> Void) {
        stop()
        let current = queue.sync { () -> Int in generation += 1; return generation }
        task = Task.detached { [weak self] in
            guard let self else { return }
            do {
                // The team's wording rules on every spoken line, with or without the online voice (voice check F-V2).
                let report = try await self.tts.speak(Wording.check(text)) { chunk in self.enqueue(chunk, generation: current) }
                CoreVoice.lastVoice = report.voice + (report.fallbackReason.map { " (\($0))" } ?? "")
                print("[summit] voice \(report.voice): \(report.audioSeconds) s audio, first audio "
                      + "\(report.timeToFirstAudioMilliseconds) ms\(report.fallbackReason.map { ", \($0)" } ?? "")")
            } catch {
                CoreVoice.lastVoice = "failed: \(error)"
                print("[summit] voice failed (the answer stays on screen): \(error)")
            }
            // Finished making the sentence: call back once the last queued audio has played.
            self.queue.async {
                guard current == self.generation, self.connectedRate > 0, self.engine.isRunning,
                      let format = AVAudioFormat(standardFormatWithSampleRate: Double(self.connectedRate), channels: 1),
                      let marker = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 1) else {
                    DispatchQueue.main.async(execute: onFinish)
                    return
                }
                marker.frameLength = 1
                self.player.scheduleBuffer(marker, completionCallbackType: .dataPlayedBack) { _ in
                    // Played out: the output engine stops, so only the microphone's engine runs when the user talks.
                    self.queue.async { if current == self.generation { self.player.stop(); self.engine.stop() } }
                    DispatchQueue.main.async(execute: onFinish)
                }
            }
        }
    }

    private func enqueue(_ chunk: AudioChunk, generation current: Int) {
        queue.async { [self] in
            guard current == generation, !chunk.samples.isEmpty,
                  let format = AVAudioFormat(standardFormatWithSampleRate: Double(chunk.sampleRate), channels: 1),
                  let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(chunk.samples.count))
            else { return }
            if connectedRate != chunk.sampleRate {
                engine.stop()
                engine.disconnectNodeOutput(player)
                engine.connect(player, to: engine.mainMixerNode, format: format)
                connectedRate = chunk.sampleRate
            }
            if !engine.isRunning {
                try? AVAudioSession.sharedInstance().setActive(true)
                do { try engine.start() } catch {
                    print("[summit] voice output could not start: \(error)")
                    return
                }
            }
            buffer.frameLength = AVAudioFrameCount(chunk.samples.count)
            chunk.samples.withUnsafeBufferPointer { source in
                buffer.floatChannelData?[0].update(from: source.baseAddress!, count: chunk.samples.count)
            }
            CoreVoice.capture?(current, chunk)
            player.scheduleBuffer(buffer)
            if !player.isPlaying { player.play() }
        }
    }

    func stop() {
        task?.cancel()
        task = nil
        queue.sync {
            generation += 1
            if player.isPlaying { player.stop() }
            if engine.isRunning { engine.stop() }
        }
    }
}
#endif
