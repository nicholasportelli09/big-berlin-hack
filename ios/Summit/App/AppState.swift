// Everything the screens show, and the one place where a spoken turn is run.

import SwiftUI
import UIKit

enum SheetDetent { case peek, half, full }
enum SheetTab: String, CaseIterable { case bulletin = "Bulletin", routes = "Routes", layers = "Layers" }
enum VoiceState { case idle, listening, thinking }

@MainActor
final class AppState: ObservableObject {
    // from the map page
    @Published var mapReady = false
    @Published var bulletin: BulletinInfo?
    @Published var here: HereInfo?
    @Published var layers = LayerState()
    @Published var route: RoutePayload?
    @Published var view = ViewInfo() {
        didSet {
            // Look-around: the phone's motion sensors drive the view while the mode is on, and only then.
            if view.mode == "look_around" { motion.start() } else if oldValue.mode == "look_around" { motion.stop() }
        }
    }
    @Published var picked: PickedPoint?
    @Published var emergency: EmergencyPayload?
    @Published var hazard: HazardPayload?

    // screens
    @Published var detent: SheetDetent = .peek
    @Published var tab: SheetTab = .bulletin
    @Published var cameraOpen = false
    @Published var photo: UIImage?
    @Published var assessing = false

    // the answer card
    @Published var said = ""
    @Published var answer = "Hold the button and ask. Try: “What is the avalanche danger here?”"
    @Published var isHint = true
    @Published var speaking = false

    // voice
    @Published var voice: VoiceState = .idle
    @Published var transcript = ""
    @Published var level = 0.5

    let bridge = MapBridge()
    let speaker = Speaker()
    let location = LocationProvider()
    let motion = MotionProvider()
    /// Set by the camera screen while the system camera is up, so "take the photo" can be said.
    var shutter: (() -> Void)?
    /// Swap in the on-device pipeline here once the models are in the app.
    var pipeline: CommandPipeline = ScriptedPipeline()

    init() {
        bridge.state = self
        speaker.onFinish = { [weak self] in
            Task { @MainActor in self?.speaking = false }
        }
        location.onFix = { [weak self] lat, lon, heading, accuracy in
            Task { @MainActor in self?.bridge.setPosition(lat: lat, lon: lon, heading: heading, accuracy: accuracy) }
        }
        location.start()
        motion.onOrientation = { [weak self] heading, pitch, roll in
            Task { @MainActor in self?.bridge.ui("orient(o)", ["o": ["heading": heading, "pitch": pitch, "roll": roll]]) }
        }
    }

    var firstPerson: Bool { view.mode == "first_person" }
    var lookingAround: Bool { view.mode == "look_around" }

    // MARK: talk

    func talkDown() {
        guard voice == .idle else { return }
        speaker.stop()
        speaking = false
        transcript = ""
        voice = .listening
        // The scripted stand-in says something that fits the screen it is on.
        (pipeline as? ScriptedPipeline)?.screen = emergency != nil ? "emergency" : cameraOpen ? "camera" : "map"
        pipeline.startListening { [weak self] text, level in
            Task { @MainActor in
                self?.transcript = text
                self?.level = level
            }
        }
    }

    func talkUp() {
        guard voice == .listening else { return }
        voice = .thinking
        Task {
            var turn = await pipeline.finishListening()
            // A fixed spoken command (north up, option two, close, call rescue ...) needs no model.
            if let fixed = await bridge.match(turn.transcript) { turn.calls = [fixed] }
            transcript = turn.transcript
            await run(turn)
            voice = .idle
        }
    }

    /// Runs a turn's tool calls in order. Only the last answer is shown and spoken.
    func run(_ turn: Turn) async {
        var last: ToolResult?
        for call in turn.calls {
            last = await bridge.apply(call)
        }
        guard let result = last else { return }
        let isAction = turn.calls.last?.name == "ui_action"
        // A spoken button press with nothing to say leaves the answer card as it is.
        if isAction && result.ok && result.say == nil && result.show == nil { return }
        said = turn.transcript
        isHint = false
        if result.ok {
            answer = result.show ?? result.say ?? "Done."
            if let say = result.say {
                speaking = true
                speaker.say(say)
            }
        } else {
            answer = "That did not work (\(result.error ?? "unknown"))."
        }
        let keepsSheet = ["get_avalanche_forecast", "trace_route", "show_route", "set_layer", "ui_action"]
        if let name = turn.calls.last?.name, !keepsSheet.contains(name) { detent = .peek }
    }

    func run(_ call: ToolCall, said: String = "") {
        Task { await run(Turn(transcript: said, calls: [call])) }
    }

    // MARK: map buttons

    func locate() { bridge.ui("home()") }
    func northUp() { bridge.ui("northUp()") }
    func zoom(_ factor: Double) { bridge.ui("zoom(f)", ["f": factor]) }

    func toggleLookAround() { bridge.ui("look(on)", ["on": !lookingAround]) }

    func toggleFirstPerson() {
        if firstPerson { locate() } else { run(ToolCall(name: "set_view", arguments: ["mode": "first_person"])) }
    }

    func clearPicked() {
        picked = nil
        bridge.ui("pin(false)")
    }

    func setLayer(_ layer: String, _ visible: Bool) {
        Task { _ = await bridge.apply(ToolCall(name: "set_layer", arguments: ["layer": layer, "visible": visible])) }
    }

    func selectRoute(_ index: Int) {
        Task { _ = await bridge.apply(ToolCall(name: "select_route", arguments: ["option": index + 1])) }
    }

    func openBulletin() {
        run(ToolCall(name: "get_avalanche_forecast", arguments: ["place": "my_position"]))
    }

    func sos() {
        run(ToolCall(name: "create_emergency_report", arguments: ["incident_type": "other"]))
    }

    // MARK: from the page

    func showRoute(_ payload: RoutePayload?) {
        route = payload
        if payload != nil {
            tab = .routes
            if detent == .peek { detent = .half }
        }
    }

    func showBulletin(_ payload: BulletinPayload?) {
        guard let payload else { return }
        if let b = payload.bulletin { bulletin = b }
        here = payload.here
        tab = .bulletin
        if detent == .peek { detent = .half }
    }

    // MARK: spoken button presses

    /// The page passes on a `ui_action` that belongs to a native screen (CONTRACT section 2, map-only mode).
    func uiAction(_ action: String, option: Int?) {
        switch action {
        case "open_layers":
            tab = .layers
            if detent == .peek { detent = .half }
        case "open_routes":
            tab = .routes
            if detent == .peek { detent = .half }
        case "expand_panel":
            detent = detent == .peek ? .half : .full
        case "close":
            // Whatever is on top goes away: a screen, then the panel, then the tapped point.
            if emergency != nil { emergency = nil }
            else if cameraOpen { cameraOpen = false }
            else if detent != .peek { detent = .peek }
            else { clearPicked() }
        case "call_rescue":
            let number = [144, 1414, 112].contains(option ?? 0) ? option! : 144
            if let url = URL(string: "tel:\(number)") { UIApplication.shared.open(url) }
        case "read_report":
            if let report = emergency {
                speaking = true
                speaker.say(report.readout)
            } else {
                answer = "There is no emergency report open. Say what happened first."
                isHint = false
            }
        case "text_report":
            guard let report = emergency else { return }
            let body = report.readout.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? ""
            if let url = URL(string: "sms:?&body=\(body)") { UIApplication.shared.open(url) }
        case "open_camera":
            photo = nil
            hazard = nil
            cameraOpen = true
        case "take_photo":
            if !cameraOpen {
                photo = nil
                hazard = nil
                cameraOpen = true
            } else if let shutter {
                shutter()
            } else if photo == nil {
                assess(photo: CameraCheckView.sample) // no camera (the Simulator)
            }
        case "retake_photo":
            photo = nil
            hazard = nil
            if !cameraOpen { cameraOpen = true }
        case "stop_speaking":
            speaker.stop()
            speaking = false
        default:
            break
        }
    }

    // MARK: camera hazard check

    func assess(photo: UIImage?) {
        self.photo = photo
        hazard = nil
        assessing = true
        Task {
            let turn = await pipeline.assess(photo: photo)
            await run(turn)
            assessing = false
        }
    }

    // MARK: debug walkthrough

    #if DEBUG
    /// Debug builds only: launch with `-walk <screen>` to open one screen without the microphone, so each one can
    /// be checked in the Simulator (`xcrun simctl launch booted app.summit.alpine -walk bulletin`).
    func walk() {
        let args = CommandLine.arguments
        guard let i = args.firstIndex(of: "-walk"), i + 1 < args.count else { return }
        let screen = args[i + 1]
        let script = ScriptedPipeline.script
        Task {
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            switch screen {
            case "slope": await run(script[0])
            case "bulletin": await run(script[1])
            case "bulletin-full":
                await run(script[1])
                detent = .full
            case "route": await run(script[2])
            case "gentler":
                await run(script[2])
                await run(script[3])
            case "layers":
                tab = .layers
                detent = .half
            case "topo": await run(ScriptedPipeline.topo)
            case "first-person": toggleFirstPerson()
            case "look": toggleLookAround()
            case "say-option-two":
                await run(script[2])
                await run(Turn(transcript: "Option two", calls: [ToolCall(name: "ui_action", arguments: ["action": "select_route", "option": 2])]))
            case "say-show-more":
                await run(script[1])
                if let call = await bridge.match("Show more") { await run(Turn(transcript: "Show more", calls: [call])) }
            case "listening": talkDown()
            case "emergency": await run(ScriptedPipeline.emergency)
            case "camera": cameraOpen = true
            case "camera-result":
                cameraOpen = true
                try? await Task.sleep(nanoseconds: 1_000_000_000)
                assess(photo: CameraCheckView.sample)
            default: print("[summit] unknown -walk screen: \(screen)")
            }
        }
    }
    #endif
}
