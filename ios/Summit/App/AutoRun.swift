// Unattended check on the phone: launched with `-summit-auto`, the app waits for the map and the models, then runs
// ten requests and three photos through the on-device backend, as a person would, and writes the timings, what was
// heard and answered, the memory footprint and a snapshot of the screen after each step to Documents/SummitAppRun.
// It asks for no permission (no GPS, no microphone, no live camera): the demo position stands in for GPS.
//   -wait-offline  wait (at most 4 min) until the phone has no network before the first request (Airplane Mode)
//   -spoken   each request is spoken by the app's voice (Phonon offline) and heard by WhisperKit, so the whole voice
//             loop runs; without it the sentence goes straight to the router.
// Photos: Documents/SummitAppPhotos/*.jpg when present (sorted), else the bundled sample, three in all.
// Off unless the launch argument is given.

#if canImport(SummitCore)
import AVFoundation
import Network
import SummitCore
import UIKit

extension AppState {
    func autoRunIfRequested() {
        let arguments = CommandLine.arguments
        if let i = arguments.firstIndex(of: "-summit-view"), i + 1 < arguments.count {
            let name = arguments[i + 1]
            Task { await showView(name) }
            return
        }
        if arguments.contains("-summit-record-sample") {
            Task { await recordSample() }
            return
        }
        if arguments.contains("-summit-shots") {
            Task { await shots() }
            return
        }
        if arguments.contains("-summit-mic-test") {
            Task { await micTest() }
            return
        }
        if arguments.contains("-summit-online-check") {
            Task { await onlineCheck() }
            return
        }
        if let i = arguments.firstIndex(of: "-summit-photos"), i + 1 < arguments.count, let times = Int(arguments[i + 1]) {
            Task { await photoCheck(times: times) }
            return
        }
        guard arguments.contains("-summit-auto") else { return }
        Task { await autoRun() }
    }

    /// `-summit-shots`: screenshots of the models' loading and ready toasts, the home screen (after the opening
    /// animation) and the camera screen (its Photos and Files buttons), to Documents/SummitAppRun/ui-*.jpg, then
    /// shots.json.
    private func shots() async {
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        while !mapReady { try? await Task.sleep(for: .milliseconds(200)) }
        // The models' toasts (29 Nov 12:48): loading while the launch warm-up runs, then "Models ready" (~2 s).
        try? await Task.sleep(for: .seconds(1))
        if case .loading = modelsToast { snapshot("ui-0-toast-loading", into: folder) }
        let waited = Date()
        while CorePipeline.warmedAt == nil && Date().timeIntervalSince(waited) < 120 {
            try? await Task.sleep(for: .milliseconds(100))
        }
        try? await Task.sleep(for: .milliseconds(450))
        if modelsToast == .ready { snapshot("ui-0-toast-ready", into: folder) }
        try? await Task.sleep(for: .seconds(8))
        snapshot("ui-1-home", into: folder)
        cameraOpen = true
        try? await Task.sleep(for: .seconds(4))
        snapshot("ui-2-camera", into: folder)
        cameraOpen = false
        try? await Task.sleep(for: .seconds(3))
        snapshot("ui-3-home-again", into: folder)
        // -summit-shots-route: a route request (typed, as if heard) with screenshots while its search plays and once
        // the line is drawn (29 Nov 13:06: the page's route-search readout is hidden in the app, the colors stay).
        if CommandLine.arguments.contains("-summit-shots-route"), let core = pipeline as? CorePipeline {
            let said = "find a walking route to the gandegg hut"
            transcript = said
            let turn = await core.turn(for: said)
            Task { await run(turn) }
            let asked = Date()
            while !searching && Date().timeIntervalSince(asked) < 15 { try? await Task.sleep(for: .milliseconds(100)) }
            try? await Task.sleep(for: .seconds(2))
            snapshot("ui-4-route-search", into: folder)
            try? await Task.sleep(for: .seconds(3))
            snapshot("ui-5-route-search-later", into: folder)
            while searching && Date().timeIntervalSince(asked) < 45 { try? await Task.sleep(for: .milliseconds(100)) }
            try? await Task.sleep(for: .seconds(4))
            snapshot("ui-6-route-drawn", into: folder)
        }
        let info = ["done": "yes", "build": Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "-"]
        if let data = try? JSONSerialization.data(withJSONObject: info) { try? data.write(to: folder.appending(path: "shots.json")) }
    }

    /// `-summit-mic-test`: ten presses of the talk button as a person makes them, through the real microphone: the
    /// button goes down, the sentence is played out of the phone's speaker (made by the app's voice), the button comes
    /// up, the app answers. Presses 1-5 wait until the app is quiet; presses 6-10 come right after the answer shows
    /// (while it still speaks or the map still moves). Writes Documents/SummitAppRun/mic.json.
    private func micTest() async {
        guard let core = pipeline as? CorePipeline else { return }
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        func pause(_ s: Double) async { try? await Task.sleep(for: .milliseconds(Int(s * 1000))) }
        // The microphone permission first (a person taps Allow once), so no press is spent on the prompt.
        if AVAudioApplication.shared.recordPermission == .undetermined {
            _ = await withCheckedContinuation { (done: CheckedContinuation<Bool, Never>) in
                AVAudioApplication.requestRecordPermission { done.resume(returning: $0) }
            }
        }
        while !mapReady || CorePipeline.warmedAt == nil { await pause(0.5) }
        await pause(1)
        // -summit-mic-said "a|b" -summit-mic-repeat N: other sentences, each N times, every press after a quiet app.
        let arguments = CommandLine.arguments
        let custom = arguments.firstIndex(of: "-summit-mic-said").flatMap { i in
            i + 1 < arguments.count ? arguments[i + 1].split(separator: "|").map(String.init) : nil }
        let times = arguments.firstIndex(of: "-summit-mic-repeat").flatMap { i in
            i + 1 < arguments.count ? Int(arguments[i + 1]) : nil } ?? 1
        // -summit-mic-from-playback: the first press starts from a playback-only session, as an app left open by a test
        // launch had it (29 Nov 12:43), so the presses check that a real press switches the session to record.
        if arguments.contains("-summit-mic-from-playback") {
            try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .default, options: [.duckOthers])
        }
        let sentences = custom.map { list in list.flatMap { Array(repeating: $0, count: times) } }
            ?? ["show me the slope layer", "zoom out the map", "where am i", "fly to the hornli hut",
                "how high is the matterhorn", "find a walking route to the gandegg hut", "tell me a joke",
                "whats the avalanche danger here", "north up", "my friend twisted his ankle what should i do"]
        var log: [[String: String]] = [["permission": "\(AVAudioApplication.shared.recordPermission.rawValue)"]]
        for (i, said) in sentences.enumerated() {
            if i < 5 || custom != nil {
                while voice != .idle || speaking { await pause(0.2) }
                await pause(1.5)
            }
            // The sentence as audio, made before the press so the press-to-speech gap is a person's.
            let file = folder.appending(path: "said-\(i).wav")
            if let audio = try? await core.tts.synthesize(said).audio { Self.writeWav(audio, to: file) }
            let player = try? AVAudioPlayer(contentsOf: file)
            let sessionOnPress = AVAudioSession.sharedInstance().category.rawValue
            let voiceBefore = CoreVoice.lastVoice
            let start = Date()
            talkDown()
            let listening = voice == .listening
            await pause(0.3)
            player?.play()
            await pause((player?.duration ?? 2) + 0.4)
            talkUp()
            let released = Date()
            while (voice != .idle) && Date().timeIntervalSince(released) < 30 { await pause(0.2) }
            let heard = transcript
            let wanted = Set(CorePipeline.normalized(said).split(separator: " "))
            let got = Set(CorePipeline.normalized(heard).split(separator: " "))
            let overlap = wanted.isEmpty ? 0 : Double(wanted.intersection(got).count) / Double(wanted.count)
            let entry = ["press": "\(i + 1)", "said": said, "listening_on_press": "\(listening)", "heard": heard,
                         "overlap": String(format: "%.2f", overlap), "answer": answer,
                         "through": "\(listening && overlap >= 0.6)", "ms": "\(Int(Date().timeIntervalSince(start) * 1000))",
                         "after_speech": "\(i >= 5)", "session_on_press": sessionOnPress, "voice_before": voiceBefore]
            log.append(entry)
            print("[summit] mic test: \(entry)")
            if let data = try? JSONSerialization.data(withJSONObject: log, options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: folder.appending(path: "mic.json"))
            }
        }
        log.append(["press": "done", "through": "\(log.filter { $0["through"] == "true" }.count)/\(sentences.count)"])
        if let data = try? JSONSerialization.data(withJSONObject: log, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: folder.appending(path: "mic.json"))
        }
    }

    /// `-summit-record-sample`: the sample-photo sequence (home, camera, "Sample photo", the check, the card, "Show on
    /// map", the reroute) recorded inside the app without ReplayKit: iOS kills the system recorder (replayd) under the
    /// memory the models and the camera take (JetsamEvent 29 Nov 13:37 and 13:41). Screenshots about eight times a
    /// second and the app's own voice go to Documents/SummitAppRun/rec/ (frames.json, voice.json, voice-N.wav), to be
    /// stitched into a video on the Mac.
    private func recordSample() async {
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        let rec = folder.appending(path: "rec", directoryHint: .isDirectory)
        try? FileManager.default.createDirectory(at: rec, withIntermediateDirectories: true)
        func pause(_ s: Double) async { try? await Task.sleep(for: .milliseconds(Int(s * 1000))) }
        while !mapReady || CorePipeline.warmedAt == nil { await pause(0.5) }
        await pause(3)  // the "Models ready" toast goes
        let start = Date()
        let tape = VoiceTape(start: start)
        CoreVoice.capture = { generation, chunk in tape.add(generation, chunk) }
        let film = Film()
        let encoder = DispatchQueue(label: "summit.rec")
        let slots = DispatchSemaphore(value: 2)
        let filming = Task { @MainActor in
            var i = 0
            while film.on {
                if slots.wait(timeout: .now()) == .success {
                    if let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first,
                       let window = scene.windows.first(where: \.isKeyWindow) ?? scene.windows.first {
                        let format = UIGraphicsImageRendererFormat()
                        format.scale = 2
                        let image = UIGraphicsImageRenderer(bounds: window.bounds, format: format).image { _ in
                            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
                        }
                        let name = String(format: "f%05d.jpg", i)
                        film.frames.append(["file": name, "ms": Int(Date().timeIntervalSince(start) * 1000)])
                        i += 1
                        encoder.async {
                            try? image.jpegData(compressionQuality: 0.75)?.write(to: rec.appending(path: name))
                            slots.signal()
                        }
                    } else {
                        slots.signal()
                    }
                }
                try? await Task.sleep(for: .milliseconds(90))
            }
        }
        await pause(2.5)  // the map
        cameraOpen = true
        await pause(3)  // the camera screen
        assess(photo: CameraCheckView.demoPhoto.image)  // "Sample photo"
        let asked = Date()
        while (assessing || hazard == nil) && Date().timeIntervalSince(asked) < 90 { await pause(0.2) }
        await pause(0.6)
        while speaking && Date().timeIntervalSince(asked) < 120 { await pause(0.2) }
        await pause(2.5)  // the card, read
        cameraOpen = false  // "Show on map"
        await pause(1)
        while (speaking || searching) && Date().timeIntervalSince(asked) < 150 { await pause(0.2) }
        await pause(5)  // the reroute on the map
        film.on = false
        _ = await filming.value
        CoreVoice.capture = nil
        encoder.sync {}
        tape.write(to: rec)
        let info: [String: Any] = ["frames": film.frames, "ms": Int(Date().timeIntervalSince(start) * 1000), "done": "yes"]
        if let data = try? JSONSerialization.data(withJSONObject: info, options: [.prettyPrinted]) {
            try? data.write(to: rec.appending(path: "frames.json"))
        }
    }

    /// 16-bit mono WAV of an AudioChunk (for AVAudioPlayer).
    static func writeWav(_ audio: AudioChunk, to url: URL) {
        guard let format = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(audio.sampleRate), channels: 1,
                                         interleaved: false),
              let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(audio.samples.count)),
              let out = try? AVAudioFile(forWriting: url, settings: [AVFormatIDKey: kAudioFormatLinearPCM,
                                                                     AVSampleRateKey: Double(audio.sampleRate),
                                                                     AVNumberOfChannelsKey: 1, AVLinearPCMBitDepthKey: 16])
        else { return }
        buffer.frameLength = AVAudioFrameCount(audio.samples.count)
        audio.samples.withUnsafeBufferPointer { buffer.floatChannelData?[0].update(from: $0.baseAddress!, count: audio.samples.count) }
        try? out.write(from: buffer)
    }

    /// `-summit-online-check`: the online extras with this build's keys, without sending anything to anyone: Tavily
    /// (refresh the live conditions as the screen's button does), the voice (one sentence: Gradium or Phonon, and
    /// why), Vonage (is the SMS button on, and the text it would send for a report; nothing is queued or sent).
    /// Writes Documents/SummitAppRun/online.json.
    private func onlineCheck() async {
        guard let core = pipeline as? CorePipeline else { return }
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        var log: [String: String] = ["network": await Self.network(), "tavily_key": "\(online.canResearch)",
                                     "vonage_button_on": "\(online.canText)"]
        func save() {
            if let data = try? JSONSerialization.data(withJSONObject: log, options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: folder.appending(path: "online.json"))
            }
        }
        save()
        let start = Date()
        online.refreshConditions()
        try? await Task.sleep(for: .milliseconds(300))
        while online.refreshing && Date().timeIntervalSince(start) < 90 { try? await Task.sleep(for: .milliseconds(300)) }
        log["tavily"] = "\(Int(Date().timeIntervalSince(start) * 1000)) ms; note: \(online.refreshNote ?? "none"); "
            + "\(online.cards.count) cards; \(online.briefingLine)"
        save()
        do {
            let spoken = try await core.tts.synthesize("Summit online voice check.")
            let r = spoken.report
            log["voice"] = "\(r.voice); first audio \(r.timeToFirstAudioMilliseconds) ms; total \(r.totalMilliseconds) ms; "
                + "\(r.audioSeconds) s audio; fallback: \(r.fallbackReason ?? "none")"
        } catch {
            log["voice"] = "error: \(error)"
        }
        save()
        let report = await core.nativeReport(transcript: "online check")
        let text = OnlineExtras.emergencyText(report)
        log["vonage_sms_text"] = "\(text.count) characters: \(text.prefix(140))"
        log["done"] = "yes"
        save()
        print("[summit] online check: \(log)")
    }

    /// `-summit-photos N`: the demo photo and every photo in Documents/SummitAppPhotos, N times each, through the
    /// app's camera path (the shipped photo check, then the interpreter), with a route goal and without one. Writes
    /// Documents/SummitAppRun/photos.json (hazard, level, action, reroute, time, memory per run).
    private func photoCheck(times: Int) async {
        guard let core = pipeline as? CorePipeline else { return }
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        while CorePipeline.modelsWarmedAt == nil { try? await Task.sleep(for: .milliseconds(500)) }
        let extra = URL.documentsDirectory.appending(path: "SummitAppPhotos", directoryHint: .isDirectory)
        let files = ((try? FileManager.default.contentsOfDirectory(at: extra, includingPropertiesForKeys: nil)) ?? [])
            .filter { $0.pathExtension.lowercased() == "jpg" }.sorted { $0.lastPathComponent < $1.lastPathComponent }
        let photos = [("demo-photo.jpg", CameraCheckView.demoPhoto.image)] + files.map { ($0.lastPathComponent, UIImage(contentsOfFile: $0.path)) }
        var log: [[String: String]] = []
        for (name, image) in photos {
            for goal in ["Gandegg hut", nil] as [String?] {
                for run in 1...max(1, times) {
                    core.goal = goal
                    core.cameFrom = goal == nil ? "Schwarzsee" : nil
                    let start = Date()
                    let turn = await core.assess(photo: image)
                    let ms = Int(Date().timeIntervalSince(start) * 1000)
                    await core.models.unloadVision()  // as when the camera screen closes
                    let call = turn.calls.first { $0.name == "assess_hazards" }
                    let args = call?.arguments ?? [:]
                    let entry = ["photo": name, "goal": goal ?? "none", "run": "\(run)", "ms": "\(ms)",
                                 "hazard": "\(args["hazard"] ?? "-")", "level": "\(args["level"] ?? "-")",
                                 "action": "\(args["action"] ?? "-")", "reroute_to": "\(args["reroute_to"] ?? "-")",
                                 "sentence": turn.sentence ?? "", "trace": core.lastTrace.joined(separator: " | "),
                                 "footprint_mb": "\(Self.footprintMB())",
                                 "peak_footprint_mb": "\(MemorySnapshot.process().processPeakFootprint / 1_048_576)"]
                    log.append(entry)
                    print("[summit] photo check: \(entry)")
                    if let data = try? JSONSerialization.data(withJSONObject: log, options: [.prettyPrinted, .sortedKeys]) {
                        try? data.write(to: folder.appending(path: "photos.json"))
                    }
                }
            }
        }
        log.append(["photo": "done"])
        if let data = try? JSONSerialization.data(withJSONObject: log, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: folder.appending(path: "photos.json"))
        }
    }

    /// One map view for a memory measurement (the debug walk's go-look and first-person, in any build).
    private func showView(_ name: String) async {
        while !mapReady { try? await Task.sleep(for: .milliseconds(200)) }
        try? await Task.sleep(for: .milliseconds(1500))
        switch name {
        case "go-look":
            await run(ScriptedPipeline.route)
            await run(ScriptedPipeline.through)
            if let call = await bridge.match("Let’s go") { await run(Turn(transcript: "Let’s go", calls: [call])) }
            try? await Task.sleep(for: .milliseconds(1000))
            toggleLookAround()
        case "first-person":
            toggleFirstPerson()
        default:
            break
        }
        print("[summit] view \(name) shown")
        try? await Task.sleep(for: .seconds(25))
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let override = CommandLine.arguments.contains("-web-override")
        let entry: [String: Any] = ["view": name, "web_override": override, "footprint_mb": Self.footprintMB(),
                                    "page_mem": await bridge.pageJSON("window.summit._mem?.()") ?? "-",
                                    "page_cores": await bridge.pageJSON("navigator.hardwareConcurrency") ?? "-"]
        if let data = try? JSONSerialization.data(withJSONObject: entry, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: folder.appending(path: "view-\(name)\(override ? "-override" : "").json"))
        }
    }

    static let autoRequests = [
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

    private func autoRun() async {
        guard let core = pipeline as? CorePipeline else {
            print("[summit] auto: the on-device backend is not in the app (scripted pipeline)")
            return
        }
        let spoken = CommandLine.arguments.contains("-spoken")
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        var log: [[String: Any]] = []
        var peak = Self.footprintMB()
        let launched = Date()
        func ms(_ since: Date) -> Int { Int(Date().timeIntervalSince(since) * 1000) }
        func pause(_ seconds: Double) async { try? await Task.sleep(for: .milliseconds(Int(seconds * 1000))) }
        func note(_ entry: [String: Any]) {
            var entry = entry
            let now = Self.footprintMB()
            peak = max(peak, now)
            entry["footprint_mb"] = now
            // The kernel's lifetime peak (phys_footprint ledger), so a peak between two steps is not missed.
            entry["peak_footprint_mb"] = MemorySnapshot.process().processPeakFootprint / 1_048_576
            log.append(entry)
            print("[summit] auto: \(entry)")
            save()
        }
        func save() {
            if let data = try? JSONSerialization.data(withJSONObject: log.map { $0.mapValues { "\($0)" } },
                                                      options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: folder.appending(path: "log.json"))
            }
        }

        while !mapReady && ms(launched) < 60_000 { await pause(0.2) }
        note(["step": "map ready", "ms": ms(launched), "network": await Self.network()])
        // -wait-offline: start only once the phone has no network (Airplane Mode switched on after the launch), at most
        // 4 minutes; the state is logged either way.
        if CommandLine.arguments.contains("-wait-offline") {
            while await Self.network().hasPrefix("online") && ms(launched) < 240_000 { await pause(2) }
            note(["step": "offline wait", "ms": ms(launched), "network": await Self.network()])
        }
        while CorePipeline.warmedAt == nil && ms(launched) < 300_000 { await pause(0.5) }
        note(["step": "models and voice warm", "engine": CorePipeline.engine, "voice": core.tts.name, "ms": ms(launched),
              "page_mem": await bridge.pageJSON("window.summit._mem?.()") ?? "-",
              "page_cores": await bridge.pageJSON("navigator.hardwareConcurrency") ?? "-",
              "models_ms": CorePipeline.modelsWarmedAt.map { Int($0.timeIntervalSince(launched) * 1000) } ?? -1])
        await pause(1)
        snapshot("00-home", into: folder)

        var number = 0
        func request(_ text: String) async {
            number += 1
            let id = String(format: "%02d", number)
            var heard = text
            var asrMs = 0, ttsMs = 0
            var voiceError = ""
            if spoken {
                // A failed voice step is logged as such; the typed sentence then stands in so the run goes on.
                do {
                    let audio = try await core.tts.synthesize(text)
                    ttsMs = audio.report.totalMilliseconds
                    let start = Date()
                    heard = try await core.ears.transcribe(audio.audio).text
                    asrMs = ms(start)
                } catch {
                    voiceError = "\(error)"
                    heard = text
                }
            }
            let start = Date()
            transcript = heard
            let turn: Turn
            if let fixed = await fixedCommand(for: heard) {
                turn = Turn(transcript: heard, calls: [fixed])
            } else {
                turn = await core.turn(for: heard)
            }
            let modelMs = ms(start)
            await run(turn)
            let shownMs = ms(start)
            // Wait for the answer to be spoken (at most 20 s), then let the map settle.
            let spokenStart = Date()
            await pause(0.3)
            while speaking && ms(spokenStart) < 20_000 { await pause(0.2) }
            await pause(turn.calls.contains { $0.name == "trace_route" } ? 6 : 1.5)
            snapshot("\(id)-request", into: folder)
            note(["step": "\(id) request", "said": text, "heard": heard, "voice_error": voiceError,
                  "tts_ms": ttsMs, "asr_ms": asrMs,
                  "model_ms": modelMs, "until_shown_ms": shownMs, "speaking_ms": ms(spokenStart),
                  "calls": turn.calls.map { "\($0.name) \($0.arguments)" }, "sentence": turn.sentence ?? "",
                  "answer": answer, "emergency_screen": emergency != nil, "voice": CoreVoice.lastVoice,
                  "trace": core.lastTrace])
            if emergency != nil {
                emergency = nil
                await pause(1.5)
            }
        }

        func photo(_ image: UIImage?, name: String) async {
            number += 1
            let id = String(format: "%02d", number)
            let start = Date()
            // The photo is set before the camera screen opens, so the live camera (and its permission) is never used.
            assess(photo: image)
            cameraOpen = true
            await pause(0.3)
            while assessing && ms(start) < 120_000 { await pause(0.2) }
            let assessedMs = ms(start)
            while hazard == nil && ms(start) < assessedMs + 8_000 { await pause(0.2) }
            await pause(1.5)
            snapshot("\(id)-photo", into: folder)
            note(["step": "\(id) photo", "photo": name, "photo_ms": assessedMs, "goal": core.goal ?? "none",
                  "voice": CoreVoice.lastVoice, "page_mem": await bridge.pageJSON("window.summit._mem?.()") ?? "-",
                  "hazard": hazard.map { "\($0.level) \($0.hazard ?? "-") rerouted to \($0.rerouted ?? "-"): \($0.title)" } ?? "none",
                  "trace": core.lastTrace])
            // "Show on map": the camera closes (the describer is unloaded), the map shows the marked hazard.
            cameraOpen = false
            photoReset()
            await pause(5)
            snapshot("\(id)-photo-map", into: folder)
            note(["step": "\(id) photo map", "route": route?.title ?? "none"])
        }

        let photos = Self.autoPhotos()
        let requests = Self.autoRequests
        // -summit-auto-rounds N: the same sequence N times in one session (memory over a demo-length session).
        let arguments = CommandLine.arguments
        let rounds = arguments.firstIndex(of: "-summit-auto-rounds").flatMap { i in
            i + 1 < arguments.count ? Int(arguments[i + 1]) : nil } ?? 1
        for round in 0..<max(1, rounds) {
            if round > 0 {
                note(["step": "round \(round + 1)", "ms": ms(launched), "sampled_peak_mb": peak,
                      "page_mem": await bridge.pageJSON("window.summit._mem?.()") ?? "-"])
            }
            for text in requests.prefix(4) { await request(text) }
            await photo(photos[0].image, name: photos[0].name)
            for text in requests.dropFirst(4).prefix(3) { await request(text) }
            await photo(photos[1].image, name: photos[1].name)
            for text in requests.dropFirst(7) { await request(text) }
            await photo(photos[2].image, name: photos[2].name)
        }

        note(["step": "done", "ms": ms(launched), "sampled_peak_mb": peak, "network": await Self.network(),
              "page_mem": await bridge.pageJSON("window.summit._mem?.()") ?? "-"])
        print("[summit] auto: finished")
    }

    /// The phone's network right now: "offline" in Airplane Mode with Wi-Fi off, else which interfaces are up.
    static func network() async -> String {
        let monitor = NWPathMonitor()
        monitor.start(queue: DispatchQueue(label: "summit.auto.network"))
        try? await Task.sleep(for: .milliseconds(500))
        let path = monitor.currentPath
        monitor.cancel()
        guard path.status == .satisfied else { return "offline (\(path.status))" }
        let kinds: [(NWInterface.InterfaceType, String)] = [(.wifi, "wifi"), (.cellular, "cellular"), (.wiredEthernet, "wired")]
        return "online: " + kinds.filter { path.usesInterfaceType($0.0) }.map(\.1).joined(separator: ", ")
    }

    private func photoReset() {
        photo = nil
        hazard = nil
    }

    /// Three photos: Documents/SummitAppPhotos/*.jpg (sorted), then the bundled sample for the rest.
    static func autoPhotos() -> [(name: String, image: UIImage?)] {
        let folder = URL.documentsDirectory.appending(path: "SummitAppPhotos", directoryHint: .isDirectory)
        let files = ((try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? [])
            .filter { $0.pathExtension.lowercased() == "jpg" }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
        var out = files.prefix(3).map { ($0.lastPathComponent, UIImage(contentsOfFile: $0.path)) }
        while out.count < 3 { out.append(("sample-crevasse.jpg", CameraCheckView.sample)) }
        return out
    }

    private func snapshot(_ name: String, into folder: URL) {
        guard let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first,
              let window = scene.windows.first(where: \.isKeyWindow) ?? scene.windows.first else { return }
        let image = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
        }
        try? image.jpegData(compressionQuality: 0.7)?.write(to: folder.appending(path: "\(name).jpg"))
    }

    static func footprintMB() -> Int {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let result = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        return result == KERN_SUCCESS ? Int(info.phys_footprint / 1_048_576) : -1
    }
}
/// `-summit-record-sample`: whether the frames are still being taken, and each frame's file and time.
@MainActor final class Film {
    var on = true
    var frames: [[String: Any]] = []
}

/// `-summit-record-sample`: the app's voice while recording, each sentence's audio and when it started playing.
final class VoiceTape: @unchecked Sendable {
    private let lock = NSLock()
    private let start: Date
    private var parts: [Int: (ms: Int, rate: Int, samples: [Float])] = [:]

    init(start: Date) { self.start = start }

    func add(_ generation: Int, _ chunk: AudioChunk) {
        lock.withLock {
            if parts[generation] == nil {
                parts[generation] = (Int(Date().timeIntervalSince(start) * 1000), chunk.sampleRate, [])
            }
            parts[generation]?.samples.append(contentsOf: chunk.samples)
        }
    }

    @MainActor func write(to folder: URL) {
        let list = lock.withLock { parts.sorted { $0.key < $1.key } }
        var info: [[String: Any]] = []
        for (i, part) in list.enumerated() {
            let name = "voice-\(i).wav"
            AppState.writeWav(AudioChunk(samples: part.value.samples, sampleRate: part.value.rate), to: folder.appending(path: name))
            info.append(["file": name, "ms": part.value.ms])
        }
        if let data = try? JSONSerialization.data(withJSONObject: info, options: [.prettyPrinted]) {
            try? data.write(to: folder.appending(path: "voice.json"))
        }
    }
}

#endif
