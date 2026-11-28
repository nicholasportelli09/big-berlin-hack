// The on-device pipeline (local branch app-summitcore): speech -> SummitCore's SummitPipeline (router ->
// specialists -> checked calls -> local tools, MLX with the five trained adapters) -> the page calls and the
// backend's sentence. Models are read from the app container's Documents/SummitCoreModels.
//
// Speech uses Apple's on-device recognizer (forced on-device, no network) until WhisperKit's models ship with
// the app. Without speech permission it falls back to the sample sentences, and the real models still answer them.

import AVFoundation
import Foundation
import Speech
import SummitCore
import UIKit

final class CorePipeline: CommandPipeline {
    let pipeline: SummitPipeline
    let models: ModelManager
    /// The goal of the route on screen, so a hazard the camera finds can be routed around (set by AppState).
    var goal: String?
    var cameFrom: String?
    /// The scripted stand-in's screen ("map", "camera", "emergency"), used when speech recognition is off.
    var screen = "map" { didSet { script.screen = screen } }
    /// Timings of the last turn, for the log.
    private(set) var lastTrace: [String] = []

    private let script = ScriptedPipeline()
    private let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    private let audio = AVAudioEngine()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var heard = ""
    private var final: CheckedContinuation<Void, Never>?
    private var scripted = false

    init(pipeline: SummitPipeline, models: ModelManager) {
        self.pipeline = pipeline
        self.models = models
        SFSpeechRecognizer.requestAuthorization { _ in }
        AVAudioApplication.requestRecordPermission { _ in }
    }

    /// The on-device pipeline when the models are in the app container, else the scripted stand-in.
    static func make() -> CommandPipeline {
        do {
            let folder = URL.documentsDirectory.appending(path: "SummitCoreModels", directoryHint: .isDirectory)
            let summit = try SummitCore.SummitApp.fromBundle(writableModels: folder)
            // The engine from the shipped config (llama.cpp), or `-engine mlx` / `-engine llama.cpp` at launch.
            let arguments = CommandLine.arguments
            let chosen = arguments.firstIndex(of: "-engine").flatMap { $0 + 1 < arguments.count ? arguments[$0 + 1] : nil }
                .flatMap(EngineKind.init(rawValue:))
            let manager = try summit.makeModels(engine: chosen)
            let pipeline = try summit.makePipeline(models: manager, location: CoreLocationProvider(timeoutS: 3))
            print("[summit] on-device models: \(manager.engineKind.rawValue), folder \(folder.path)")
            Self.engine = manager.engineKind.rawValue
            // Load the 2B and fill each role's saved prefix in the background, so the first request is fast.
            let resources = summit.resources
            Task.detached(priority: .utility) { await warm(manager, resources: resources) }
            return CorePipeline(pipeline: pipeline, models: manager)
        } catch {
            print("[summit] on-device models unavailable (\(error)); using the scripted pipeline")
            return ScriptedPipeline()
        }
    }

    /// One one-token request per role with its real prompt and tools: loads the model and saves every role's
    /// prompt prefix (router, controller, emergency, knowledge, vision interpreter), router first.
    static func warm(_ manager: ModelManager, resources: SummitResources) async {
        let start = Date()
        guard let schema = try? resources.loadSchema(), let catalog = try? resources.loadCatalog() else { return }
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
        warmedAt = Date()
        print("[summit] models loaded and every role's prompt read in \(Int(Date().timeIntervalSince(start) * 1000)) ms")
    }

    /// When the warm-up finished (nil while it runs).
    nonisolated(unsafe) static var warmedAt: Date?
    /// The engine running the models, for the log.
    nonisolated(unsafe) static var engine = "none"

    // MARK: Speech

    func startListening(onPartial: @escaping (String, Double) -> Void) {
        heard = ""
        scripted = !(SFSpeechRecognizer.authorizationStatus() == .authorized && recognizer?.isAvailable == true
                     && recognizer?.supportsOnDeviceRecognition == true)
        if scripted {
            script.startListening(onPartial: onPartial)
            return
        }
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .measurement, options: [.duckOthers, .defaultToSpeaker])
            try session.setActive(true, options: .notifyOthersOnDeactivation)
            let request = SFSpeechAudioBufferRecognitionRequest()
            request.shouldReportPartialResults = true
            request.requiresOnDeviceRecognition = true
            request.contextualStrings = ["Hörnli hut", "Matterhorn", "Zermatt", "Gornergrat", "Gandegg hut", "Breithorn",
                                         "Monte Rosa hut", "Klein Matterhorn", "Schwarzsee", "Trockener Steg", "Furi",
                                         "Riffelsee", "Theodul pass", "avalanche", "crevasse"]
            self.request = request
            let input = audio.inputNode
            var level = 0.0
            input.installTap(onBus: 0, bufferSize: 1024, format: input.outputFormat(forBus: 0)) { buffer, _ in
                request.append(buffer)
                if let samples = buffer.floatChannelData?[0], buffer.frameLength > 0 {
                    var sum: Float = 0
                    for i in 0..<Int(buffer.frameLength) { sum += samples[i] * samples[i] }
                    level = min(1, Double(sqrt(sum / Float(buffer.frameLength))) * 8)
                }
            }
            audio.prepare()
            try audio.start()
            task = recognizer?.recognitionTask(with: request) { [weak self] result, error in
                guard let self else { return }
                if let result {
                    self.heard = result.bestTranscription.formattedString
                    onPartial(self.heard, level)
                }
                if result?.isFinal == true || error != nil {
                    self.final?.resume()
                    self.final = nil
                }
            }
        } catch {
            print("[summit] speech recognition could not start: \(error)")
            scripted = true
            script.startListening(onPartial: onPartial)
        }
    }

    func finishListening() async -> Turn {
        if scripted {
            let sample = await script.finishListening()
            return await turn(for: sample.transcript)
        }
        audio.stop()
        audio.inputNode.removeTap(onBus: 0)
        request?.endAudio()
        // The last words arrive just after the audio ends; wait for the final result, at most a second.
        await withCheckedContinuation { continuation in
            final = continuation
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) { [weak self] in
                self?.final?.resume()
                self?.final = nil
            }
        }
        task?.cancel()
        task = nil
        request = nil
        return await turn(for: heard)
    }

    // MARK: Turns

    /// Text in, the page calls and the backend's sentence out. Transcripts are lowercased and stripped of
    /// punctuation, as the models were trained on speech-recognition output.
    func turn(for transcript: String) async -> Turn {
        let text = Self.normalized(transcript)
        let plan = await pipeline.handle(transcript: text)
        lastTrace = plan.trace.map { "\($0.stage) \($0.milliseconds) ms: \($0.output)" }
        return Turn(transcript: transcript, calls: plan.pageCalls.map(Self.appCall), sentence: plan.sentence)
    }

    func assess(photo: UIImage?) async -> Turn {
        guard let data = photo?.jpegData(compressionQuality: 0.9) else {
            return Turn(transcript: "", calls: [], sentence: "There is no photo to check.")
        }
        let plan = await pipeline.assess(photo: data, said: "check this", goal: goal, cameFrom: cameFrom)
        lastTrace = plan.trace.map { "\($0.stage) \($0.milliseconds) ms: \($0.output)" }
        return Turn(transcript: "", calls: plan.pageCalls.map(Self.appCall), sentence: plan.sentence)
    }

    static func normalized(_ transcript: String) -> String {
        let kept = transcript.lowercased().map { $0.isLetter || $0.isNumber || $0 == "'" || $0 == "’" ? $0 : " " }
        return String(kept).split(separator: " ").joined(separator: " ")
    }

    /// SummitCore's checked call as the app's page call.
    static func appCall(_ call: SummitContract.ToolCall) -> ToolCall {
        var arguments: [String: Any] = [:]
        for member in call.arguments { arguments[member.key] = plain(member.value) }
        return ToolCall(name: call.name, arguments: arguments)
    }

    static func plain(_ value: JSONValue) -> Any {
        switch value {
        case .null: return NSNull()
        case .bool(let b): return b
        case .int(let i): return i
        case .double(let d): return d
        case .string(let s): return s
        case .array(let items): return items.map(plain)
        case .object(let members):
            var object: [String: Any] = [:]
            for member in members { object[member.key] = plain(member.value) }
            return object
        }
    }
}
