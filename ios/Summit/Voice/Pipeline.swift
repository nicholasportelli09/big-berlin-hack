// Where a spoken sentence becomes tool calls. The real pipeline (WhisperKit -> router -> specialist models in
// llama.cpp, context/ARCHITECTURE.md) plugs in behind this protocol. Until it does, ScriptedPipeline steps through
// the same sample sentences as the browser demo, so every screen can be built and shown without the models.

import Foundation
import UIKit

struct Turn {
    var transcript: String
    var calls: [ToolCall]
}

protocol CommandPipeline: AnyObject {
    /// The talk button went down. Report the live transcript (and a microphone level, 0 to 1) while listening.
    func startListening(onPartial: @escaping (String, Double) -> Void)
    /// The talk button was released: return what was said and the tool calls to run, in order.
    func finishListening() async -> Turn
    /// A photo from the camera hazard check: return the vision interpreter's assess_hazards call.
    func assess(photo: UIImage?) async -> Turn
}

final class ScriptedPipeline: CommandPipeline {
    static let script: [Turn] = [
        Turn(transcript: "Where is it steeper than thirty degrees?",
             calls: [ToolCall(name: "set_layer", arguments: ["layer": "slope", "visible": true])]),
        Turn(transcript: "What is the avalanche danger here?",
             calls: [ToolCall(name: "set_layer", arguments: ["layer": "slope", "visible": false]),
                     ToolCall(name: "set_layer", arguments: ["layer": "avalanche", "visible": true]),
                     ToolCall(name: "get_avalanche_forecast", arguments: ["place": "my_position"])]),
        Turn(transcript: "Trace a route to the Hörnli hut",
             calls: [ToolCall(name: "set_layer", arguments: ["layer": "avalanche", "visible": false]),
                     ToolCall(name: "trace_route", arguments: ["to": "Hörnli hut"])]),
        Turn(transcript: "Is there a gentler way, under thirty-five degrees?",
             calls: [ToolCall(name: "trace_route", arguments: ["to": "Hörnli hut", "max_slope_deg": 35])]),
        Turn(transcript: "Fly to the Matterhorn",
             calls: [ToolCall(name: "fly_to", arguments: ["place": "Matterhorn"])]),
        Turn(transcript: "Show the trails on the topo map",
             calls: [ToolCall(name: "set_layer", arguments: ["layer": "topo", "visible": true]),
                     ToolCall(name: "set_layer", arguments: ["layer": "routes", "visible": true])]),
        Turn(transcript: "Emergency. My friend fell, his leg is broken, he is conscious. There are two of us.",
             calls: [ToolCall(name: "create_emergency_report",
                              arguments: ["incident_type": "fall", "casualties": 1, "group_size": 2, "injury": "leg", "conscious": true])]),
    ]
    private var next = 0
    private var current: Turn?
    private var timer: Timer?
    private var shown = 0

    func startListening(onPartial: @escaping (String, Double) -> Void) {
        let turn = Self.script[next % Self.script.count]
        next += 1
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
