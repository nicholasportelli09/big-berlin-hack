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
    @Published var places: [String] = []
    @Published var storedRoutes: [String] = []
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
    @Published var cameraOpen = false {
        didSet {
            #if canImport(SummitCore)
            // The describer is only needed while the camera is up.
            if oldValue && !cameraOpen { (pipeline as? CorePipeline)?.cameraClosed() }
            #endif
        }
    }
    @Published var photo: UIImage?
    @Published var assessing = false

    // navigation: where to, through where, what to keep away from, how steep at most (0 = any)
    @Published var navTo = ""
    @Published var navVia = ""
    @Published var navAvoid = ""
    @Published var navMax = 0
    @Published var navEditing = false
    /// The chosen traced line's card is up (opened from its numbered button on the map).
    @Published var lineCard = false
    /// The map is replaying its route search: every control steps aside so the map is alone on the screen.
    @Published var searching = false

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
    /// Online extras (Vonage SMS, Tavily live conditions): act only with signal, quiet without it.
    let online = OnlineExtras()
    /// Set by the camera screen while the system camera is up, so "take the photo" can be said.
    var shutter: (() -> Void)?
    /// The on-device backend (SummitCore) when its assets are in the app, else the scripted stand-in.
    #if canImport(SummitCore)
    var pipeline: CommandPipeline = CorePipeline.make()
    #else
    var pipeline: CommandPipeline = ScriptedPipeline()
    #endif
    /// True while a turn that opened its own report runs (the page's report for the same turn must not replace it).
    var reportTurnOpen = false
    /// The destination of the last traced route: the camera check routes around a hazard towards it.
    var lastRouteGoal: String?

    init() {
        bridge.state = self
        speaker.onFinish = { [weak self] in
            Task { @MainActor in self?.speaking = false }
        }
        location.onFix = { [weak self] lat, lon, heading, accuracy in
            Task { @MainActor in self?.bridge.setPosition(lat: lat, lon: lon, heading: heading, accuracy: accuracy) }
        }
        // An unattended run (-summit-auto) asks for no permission: the map and the backend use the demo position.
        if !unattendedRun { location.start() }
        #if canImport(SummitCore)
        if let core = pipeline as? CorePipeline { speaker.voice = CoreVoice(tts: core.tts) }
        #endif
        online.attach(pipeline)
        motion.onOrientation = { [weak self] heading, pitch, roll in
            Task { @MainActor in self?.bridge.ui("orient(o)", ["o": ["heading": heading, "pitch": pitch, "roll": roll]]) }
        }
        #if canImport(SummitCore)
        autoRunIfRequested()
        #endif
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

    /// The scripted stand-in is meant only in the Simulator preview and with `-scripted`; anywhere else it is a
    /// fallback (the backend failed to load) and must not pretend to answer (review F2).
    var scriptedFallback: Bool {
        #if canImport(SummitCore)
        return pipeline is ScriptedPipeline && !CommandLine.arguments.contains("-scripted")
        #else
        return false
        #endif
    }
    var isScripted: Bool { pipeline is ScriptedPipeline }
    static let noModels = "The on-device models are not in this build, so I can't answer that. The buttons still work."

    /// A fixed spoken command (north up, option two, close, call rescue ...) runs without the models. A long sentence
    /// that only contains "call ... help" is an emergency to report, not a button press (review F6).
    func fixedCommand(for heard: String) async -> ToolCall? {
        // "my friend can't move his left leg" is an emergency, not "move left" (review F13).
        let lower = heard.lowercased()
        let urgent = ["can't", "cant", "cannot", "can not", "fell", "fallen", "hurt", "broken", "broke", "injur",
                      "unconscious", "not breathing", "bleed", "stuck", "trapped", "buried", "help"]
        if urgent.contains(where: { lower.contains($0) }) { return nil }
        guard let fixed = await bridge.match(heard) else { return nil }
        if fixed.name == "ui_action", (fixed.arguments["action"] as? String) == "call_rescue",
           heard.split(separator: " ").count > 5 { return nil }
        return fixed
    }

    func talkUp() {
        guard voice == .listening else { return }
        voice = .thinking
        Task {
            #if canImport(SummitCore)
            if let core = pipeline as? CorePipeline {
                // What WhisperKit heard; a fixed spoken command (north up, option two, close, call rescue ...) runs
                // without the models, anything else goes through the router and the specialists.
                let heard = await core.finishRecording()
                transcript = heard
                if let fixed = await fixedCommand(for: heard) {
                    await run(Turn(transcript: heard, calls: [fixed]))
                } else {
                    await run(await core.turn(for: heard))
                }
                voice = .idle
                return
            }
            #endif
            var turn = await pipeline.finishListening()
            if scriptedFallback {
                // No sentence from the script, no fixed command matched on words nobody said (review F2).
                transcript = ""
                await run(Turn(transcript: "", calls: [], sentence: Self.noModels))
                voice = .idle
                return
            }
            // A fixed spoken command (north up, option two, close, call rescue ...) needs no model.
            if let fixed = await fixedCommand(for: turn.transcript) {
                turn.calls = [fixed]
                turn.sentence = nil
                turn.report = nil
            }
            transcript = turn.transcript
            await run(turn)
            voice = .idle
        }
    }

    /// Runs a turn's tool calls in order. Only the last answer is shown and spoken.
    func run(_ turn: Turn) async {
        let reportCall = turn.calls.contains { $0.name == "create_emergency_report" }
        if (turn.report != nil || reportCall) && cameraOpen {
            cameraOpen = false  // one full-screen cover at a time: the emergency screen waits for the camera's (F5)
            try? await Task.sleep(for: .milliseconds(700))
        }
        if let report = turn.report {
            emergency = report
            reportTurnOpen = true
        } else if reportCall {
            #if canImport(SummitCore)
            if let core = pipeline as? CorePipeline {
                emergency = await core.nativeReport(transcript: turn.transcript)
                reportTurnOpen = true
            }
            #endif
        }
        var last: ToolResult?
        for call in turn.calls {
            if call.name == "trace_route", let to = call.arguments["to"] as? String { lastRouteGoal = to }
            // The page replays its search before it answers a trace_route (not with reduced motion).
            if call.name == "trace_route" && !UIAccessibility.isReduceMotionEnabled {
                detent = .peek
                lineCard = false
                searching = true
            }
            last = await bridge.apply(call)
            searching = false
        }
        // The page's own report for this turn arrives just after its answer: it does not replace ours (F12); a later
        // turn's does.
        if reportTurnOpen {
            try? await Task.sleep(for: .milliseconds(500))
            reportTurnOpen = false
        }
        // The backend's own answer (bulletin, knowledge, report, fixed sentence) is shown and said instead of the
        // page's sentence; the page still draws.
        if let sentence = turn.sentence, !sentence.isEmpty {
            said = turn.transcript
            isHint = false
            answer = last?.show ?? sentence
            if voice != .listening {
                speaking = true
                speaker.say(sentence)
            }
            let keepsSheet = ["get_avalanche_forecast", "trace_route", "show_route", "set_layer", "ui_action"]
            if let name = turn.calls.last?.name, !keepsSheet.contains(name) { detent = .peek }
            return
        }
        guard let result = last else { return }
        let isAction = turn.calls.last?.name == "ui_action"
        // A spoken button press with nothing to say leaves the answer card as it is.
        if isAction && result.ok && result.say == nil && result.show == nil { return }
        said = turn.transcript
        isHint = false
        if result.ok {
            answer = result.show ?? result.say ?? "Done."
            if let say = result.say, voice != .listening {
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

    /// The navigation button: "Where to?" when there is no route, the route's lines when there is one.
    func openNavigation() {
        if detent != .peek && tab == .routes {
            detent = .peek
        } else {
            tab = .routes
            detent = route == nil ? .full : .half
        }
    }

    /// "Show possible lines": the same trace_route call a spoken request ends in.
    func traceNav() {
        guard !navTo.isEmpty else { return }
        var arguments: [String: Any] = ["to": navTo]
        if !navVia.isEmpty && navVia != navTo { arguments["via"] = navVia }
        if !navAvoid.isEmpty && navAvoid != navTo && navAvoid != navVia { arguments["avoid"] = navAvoid }
        if navMax > 0 { arguments["max_slope_deg"] = navMax }
        navEditing = false
        detent = .peek // the lines come as numbered buttons on the map, which stays in view
        run(ToolCall(name: "trace_route", arguments: arguments))
    }

    /// "Go": keep the chosen line. It stays on the map in every view, look-around too.
    func startRoute() {
        run(ToolCall(name: "ui_action", arguments: ["action": "start_route"]))
    }

    func endRoute() {
        Task {
            _ = await bridge.apply(ToolCall(name: "clear_route"))
            route = nil
            navEditing = false
        }
    }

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

    /// A numbered line button on the map: its card comes up from the bottom; the same button again puts it away.
    func tapLine(_ index: Int) {
        guard let options = route?.options, options.indices.contains(index) else { return }
        if options[index].selected && lineCard { lineCard = false; return }
        lineCard = true
        if !options[index].selected { selectRoute(index) }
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
        if let payload {
            navEditing = false
            tab = .routes
            // Traced lines show as numbered buttons on the map; a stored route opens its notes.
            if payload.options != nil { detent = .peek }
            else if detent == .peek { detent = .half }
        }
        if payload?.options == nil { lineCard = false }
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
        case "start_route":
            detent = .peek // on the way: the map gets the screen back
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
        #if canImport(SummitCore)
        if let core = pipeline as? CorePipeline { core.goal = navTo.isEmpty ? lastRouteGoal : navTo }
        #endif
        Task {
            // The scripted fallback never invents a hazard (review F2).
            let turn = scriptedFallback ? Turn(transcript: "", calls: [], sentence: Self.noModels)
                                        : await pipeline.assess(photo: photo)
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
            case "route": await run(ScriptedPipeline.route)
            case "through":
                await run(ScriptedPipeline.route)
                await run(ScriptedPipeline.through)
            case "navigation": openNavigation()
            case "navigation-filled":
                navTo = "Gandegg hut"
                navVia = "Trockener Steg"
                navMax = 25
                openNavigation()
            case "go", "go-look":
                await run(ScriptedPipeline.route)
                await run(ScriptedPipeline.through)
                if let call = await bridge.match("Let’s go") { await run(Turn(transcript: "Let’s go", calls: [call])) }
                if screen == "go-look" {
                    try? await Task.sleep(nanoseconds: 1_000_000_000)
                    toggleLookAround()
                }
            case "known": await run(Turn(transcript: "", calls: [ToolCall(name: "show_route", arguments: ["route": "Monte Rosa hut trail"])]))
            case "layers":
                tab = .layers
                detent = .half
            case "topo": await run(ScriptedPipeline.topo)
            case "first-person": toggleFirstPerson()
            case "look": toggleLookAround()
            case "say-option-two":
                await run(ScriptedPipeline.route)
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
