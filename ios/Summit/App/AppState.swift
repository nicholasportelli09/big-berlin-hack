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
    @Published var view = ViewInfo()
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
    }

    var firstPerson: Bool { view.mode == "first_person" }

    // MARK: talk

    func talkDown() {
        guard voice == .idle else { return }
        speaker.stop()
        speaking = false
        transcript = ""
        voice = .listening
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
            let turn = await pipeline.finishListening()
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
        let keepsSheet = ["get_avalanche_forecast", "trace_route", "show_route", "set_layer"]
        if let name = turn.calls.last?.name, !keepsSheet.contains(name) { detent = .peek }
    }

    func run(_ call: ToolCall, said: String = "") {
        Task { await run(Turn(transcript: said, calls: [call])) }
    }

    // MARK: map buttons

    func locate() { bridge.ui("home()") }
    func northUp() { bridge.ui("northUp()") }
    func zoom(_ factor: Double) { bridge.ui("zoom(f)", ["f": factor]) }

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
            case "topo": await run(script[5])
            case "first-person": toggleFirstPerson()
            case "listening": talkDown()
            case "emergency": await run(script[6])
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
