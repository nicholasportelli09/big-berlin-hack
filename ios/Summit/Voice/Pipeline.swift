// Where a spoken sentence becomes tool calls. The real pipeline (WhisperKit -> router -> specialist models in
// llama.cpp, context/ARCHITECTURE.md) plugs in behind this protocol. Until it does, ScriptedPipeline steps through
// the same sample sentences as the browser demo, so every screen can be built and shown without the models.

import Foundation
import UIKit

/// Launched for an unattended check (`-summit-auto`, `-summit-view`): ask for no permission (no GPS, no microphone).
let unattendedRun = ["-summit-auto", "-summit-view", "-summit-photos", "-summit-online-check", "-summit-shots", "-summit-record-sample"]
    .contains { CommandLine.arguments.contains($0) }

/// The demo-position switch (review F1): on only when set on purpose, with the launch argument
/// `-demo-position on|off` (kept until changed) or Settings > Summit > Demo position, and in the unattended checks. Off: the phone's own GPS, or its error.
enum DemoPosition {
    static let key = "SummitDemoPosition"
    static var enabled: Bool { unattendedRun || UserDefaults.standard.bool(forKey: key) }
    static func applyLaunchArgument() {
        let arguments = CommandLine.arguments
        if let i = arguments.firstIndex(of: "-demo-position"), i + 1 < arguments.count {
            UserDefaults.standard.set(arguments[i + 1] == "on", forKey: key)
        }
    }
}

struct Turn {
    var transcript: String
    var calls: [ToolCall]
    /// The backend's answer (SummitPipeline), said instead of the page's own sentence; nil: the page answers.
    var sentence: String? = nil
    /// The backend's rescue report: opens the emergency screen even when the page's own report does not arrive.
    var report: EmergencyPayload? = nil
}

protocol CommandPipeline: AnyObject {
    /// The talk button went down. Report the live transcript (and a microphone level, 0 to 1) while listening.
    func startListening(onPartial: @escaping (String, Double) -> Void)
    /// The talk button was released: return what was said and the tool calls to run, in order.
    /// The app first checks the transcript against the fixed spoken commands (north up, option two, close,
    /// call rescue ...; `terrain/src/phrases.js`) and runs that instead, so those never need a model.
    func finishListening() async -> Turn
    /// A photo from the camera hazard check: return the vision interpreter's assess_hazards call.
    func assess(photo: UIImage?) async -> Turn
}

final class ScriptedPipeline: CommandPipeline {
    static let topo = Turn(transcript: "Show the trails on the topo map",
                           calls: [ToolCall(name: "set_layer", arguments: ["layer": "topo", "visible": true]),
                                   ToolCall(name: "set_layer", arguments: ["layer": "routes", "visible": true])])
    static let emergency = Turn(transcript: "Emergency. My friend fell, his leg is broken, he is conscious. There are two of us.",
                                calls: [ToolCall(name: "create_emergency_report",
                                                 arguments: ["incident_type": "fall", "casualties": 1, "group_size": 2, "injury": "leg", "conscious": true])])
    private static func action(_ said: String, _ action: String, option: Int? = nil) -> Turn {
        var arguments: [String: Any] = ["action": action]
        if let option { arguments["option"] = option }
        return Turn(transcript: said, calls: [ToolCall(name: "ui_action", arguments: arguments)])
    }

    static let route = Turn(transcript: "Find a route to the Gandegg hut",
                            calls: [ToolCall(name: "set_layer", arguments: ["layer": "avalanche", "visible": false]),
                                    ToolCall(name: "trace_route", arguments: ["to": "Gandegg hut"])])
    static let through = Turn(transcript: "Not that way. Go through Trockener Steg, nothing steeper than twenty-five degrees.",
                              calls: [ToolCall(name: "trace_route", arguments: ["to": "Gandegg hut", "via": "Trockener Steg", "max_slope_deg": 25])])

    /// The first two keep their places (the debug walkthrough uses them by index).
    static let script: [Turn] = [
        Turn(transcript: "Where is it steeper than thirty degrees?",
             calls: [ToolCall(name: "set_layer", arguments: ["layer": "slope", "visible": true])]),
        Turn(transcript: "What is the avalanche danger here?",
             calls: [ToolCall(name: "set_layer", arguments: ["layer": "slope", "visible": false]),
                     ToolCall(name: "set_layer", arguments: ["layer": "avalanche", "visible": true]),
                     ToolCall(name: "get_avalanche_forecast", arguments: ["place": "my_position"])]),
        route,
        ScriptedPipeline.action("Option two", "select_route", option: 2),
        through,
        ScriptedPipeline.action("Let’s go", "start_route"),
        ScriptedPipeline.action("Look around", "look_around"),
        ScriptedPipeline.action("Back to the map", "map_view"),
        Turn(transcript: "Fly to the Matterhorn",
             calls: [ToolCall(name: "fly_to", arguments: ["place": "Matterhorn"])]),
        ScriptedPipeline.action("North up", "north_up"),
        topo,
        emergency,
    ]
    /// On the emergency and camera screens the scripted voice presses their buttons instead.
    var screen = "map"
    private static let onScreen: [String: [Turn]] = [
        "emergency": [ScriptedPipeline.action("Read the report aloud", "read_report"), ScriptedPipeline.action("Close", "close")],
        "camera": [ScriptedPipeline.action("Take the photo", "take_photo"), ScriptedPipeline.action("Close", "close")],
    ]
    private var screenStep: [String: Int] = [:]
    private var next = 0
    private var current: Turn?
    private var timer: Timer?
    private var shown = 0

    func startListening(onPartial: @escaping (String, Double) -> Void) {
        let turn: Turn
        if let lines = Self.onScreen[screen] {
            let step = screenStep[screen, default: 0]
            turn = lines[step % lines.count]
            screenStep[screen] = step + 1
        } else {
            turn = Self.script[next % Self.script.count]
            next += 1
            screenStep = [:]
        }
        current = turn
        let words = turn.transcript.split(separator: " ").map(String.init)
        shown = 0
        timer?.invalidate()
        timer = Timer.scheduledTimer(withTimeInterval: 0.17, repeats: true) { [weak self] timer in
            guard let self else { return timer.invalidate() }
            self.shown += 1
            onPartial(words.prefix(self.shown).joined(separator: " "), Double.random(in: 0.5...1))
            if self.shown >= words.count { timer.invalidate() }
        }
    }

    func finishListening() async -> Turn {
        timer?.invalidate()
        try? await Task.sleep(nanoseconds: 450_000_000)
        return current ?? Turn(transcript: "", calls: [])
    }

    func assess(photo: UIImage?) async -> Turn {
        try? await Task.sleep(nanoseconds: 900_000_000)
        return Turn(transcript: "",
                    calls: [ToolCall(name: "assess_hazards",
                                     arguments: ["hazard": "crevasse", "level": "avoid", "action": "go_around", "reroute_to": "Hörnli hut"])])
    }
}
