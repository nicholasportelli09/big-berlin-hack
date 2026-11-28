import AVFoundation
import Observation
import UIKit

#if canImport(SummitEngine)
import SummitEngine
#endif

enum EngineSelection {
    static let engine: any AssistantEngine = select()
    static let simulated = engine is MockEngine

    private static func select() -> any AssistantEngine {
        #if canImport(SummitEngine)
        if let directory = Bundle.main.resourceURL?.appendingPathComponent("Models") {
            let configuration = directory.appendingPathComponent("model-stacks.json")
            if FileManager.default.fileExists(atPath: configuration.path) {
                do {
                    let stacks = try JSONDecoder().decode([SummitModelStack].self, from: Data(contentsOf: configuration))
                    return try OnDeviceEngine(modelDirectory: directory, stacks: stacks)
                } catch {
                    return ConfigurationErrorEngine()
                }
            }
        }
        #endif
        return MockEngine()
    }
}

private struct ConfigurationErrorEngine: AssistantEngine {
    func load() async throws { throw ModelError.modelConfiguration }
    func handle(transcript: String) async throws -> EngineReply { throw ModelError.modelConfiguration }
    func assessHazard(image: CGImage) async throws -> HazardAssessment { throw ModelError.modelConfiguration }
}

struct CameraResult: Identifiable {
    let id = UUID()
    let assessment: HazardAssessment
    let isDemo: Bool
    let positionAtCapture: PositionFix?

    var hazard: String { assessment.hazard }
    var showsPossibleHazard: Bool {
        ["crevasse", "cornice", "icefall_serac", "avalanche", "rockfall", "wet_snow_glide",
         "loose_moraine", "glacier_stream", "whiteout_fog", "slip_hard_snow_ice"].contains(hazard)
    }
    var isLowConfidence: Bool { assessment.confidence.lowercased() == "low" }
    var title: String {
        switch hazard {
        case "none": "No hazard recognised"
        case "crevasse": "Possible crevasse"
        case "cornice": "Possible cornice"
        case "icefall_serac": "Possible icefall"
        case "avalanche": "Possible avalanche signs"
        case "rockfall": "Possible rockfall"
        case "wet_snow_glide": "Possible wet-snow instability"
        case "loose_moraine": "Possible loose moraine"
        case "glacier_stream": "Possible glacial stream"
        case "whiteout_fog": "Possible whiteout"
        case "slip_hard_snow_ice": "Possible hard snow or ice"
        default: "Possible hazard"
        }
    }
}

@MainActor @Observable
final class SummitModel {
    let terrain = TerrainBridge()
    let location = LocationService()
    let bulletin = AvalancheBulletin.bundled()
    private(set) var isDemo: Bool
    private(set) var usesSamplePhoto: Bool
    let simulatedEngine: Bool

    var showsCamera = false
    var showsBulletin = false
    var showsLayers = false
    var report: RescueReport?
    var answer: ContentAnswer?
    /// What the last command said, shown above its answer so the transcript can be checked.
    var heard: String?
    /// The page's reading of the bulletin for the place asked about, shown in the bulletin sheet.
    var bulletinHere: String?
    var cameraResult: CameraResult?
    var commandBusy = false
    var routing = false
    var route: TerrainResult.Route?
    var routeDestination: String?
    var terrainNotice: String?
    var error: String?
    var layers: Set<String> = ["satellite"]

    @ObservationIgnored private let engine: any AssistantEngine
    @ObservationIgnored private let content = LocalContent()
    @ObservationIgnored private let speaker = AVSpeechSynthesizer()
    @ObservationIgnored private var loaded: Task<Void, any Error>?
    @ObservationIgnored private var goal: String?

    init(engine: any AssistantEngine, demo: Bool, samplePhoto: Bool, simulatedEngine: Bool) {
        self.engine = engine
        self.isDemo = demo
        self.usesSamplePhoto = samplePhoto
        self.simulatedEngine = simulatedEngine
        terrain.onCameraRequested = { [weak self] in self?.openCamera() }
    }

    var position: PositionFix? {
        if isDemo { return .demo }
        return location.position.flatMap { $0.isRecent ? $0 : nil }
    }

    /// Demo position: Schwarzsee on the Zermatt map instead of GPS. Remembered across launches.
    func setDemo(_ on: Bool) {
        guard on != isDemo else { return }
        isDemo = on
        UserDefaults.standard.set(on, forKey: DemoSettings.positionKey)
        if on { location.stop() } else { location.start() }
    }

    /// The camera checks the bundled glacier photo instead of a live frame. Remembered across launches.
    func setSamplePhoto(_ on: Bool) {
        usesSamplePhoto = on
        UserDefaults.standard.set(on, forKey: DemoSettings.photoKey)
    }

    func preload() async {
        try? await loadEngine()
    }

    func openCamera() {
        guard !routing else { return }
        if !isDemo, !simulatedEngine { location.start() }
        showsCamera = true
    }

    func checkPhoto(_ photo: CGImage) async throws {
        guard isDemo || !simulatedEngine else {
            throw ModelError.previewOnly
        }
        let positionAtCapture = position
        try await loadEngine()
        let assessment = try await engine.assessHazard(image: photo)
        try Task.checkCancellation()
        cameraResult = CameraResult(assessment: assessment, isDemo: simulatedEngine, positionAtCapture: positionAtCapture)
        route = nil
        routeDestination = nil
        terrainNotice = nil
        answer = nil
        if terrain.ready {
            _ = try? await terrain.apply(ToolCall(name: "clear_route", arguments: [:]))
            if let result = cameraResult, result.showsPossibleHazard {
                try? await markHazard(result)
            } else {
                _ = try? await terrain.apply(ToolCall(name: "clear_hazards", arguments: [:]))
            }
        }
    }

    func goAround() async {
        guard !routing, let cameraResult, cameraResult.showsPossibleHazard else { return }
        guard let destination = goal ?? (isDemo ? "Hörnli hut" : nil) else {
            terrainNotice = "Choose a route destination with a map command first."
            return
        }
        routing = true
        terrainNotice = nil
        defer { routing = false }
        do {
            try await markHazard(cameraResult)
            let result = try await mapCall(ToolCall(name: "trace_route", arguments: [
                "to": .string(destination), "from": .string("my_position"), "avoid_marked_hazards": .bool(true)
            ]))
            guard result.ok, let first = result.routes?.first else {
                terrainNotice = "No detour found around the marked area."
                return
            }
            routeDestination = destination
            route = first
        } catch {
            terrainNotice = AppCopy.approved(error.localizedDescription) ?? "The detour could not be drawn."
        }
    }

    func dismissCameraResult() async {
        cameraResult = nil
        route = nil
        routeDestination = nil
        terrainNotice = nil
        guard terrain.ready else { return }
        _ = try? await terrain.apply(ToolCall(name: "clear_route", arguments: [:]))
        _ = try? await terrain.apply(ToolCall(name: "clear_hazards", arguments: [:]))
    }

    /// One turn: the engine's calls run in order; their answers are shown together and spoken once at the end.
    func submit(_ transcript: String) async {
        let text = transcript.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, !commandBusy else { return }
        commandBusy = true
        error = nil
        answer = nil
        heard = text
        stopSpeaking()
        defer { commandBusy = false }
        var outcomes: [Outcome] = []
        do {
            try await loadEngine()
            let reply = try await engine.handle(transcript: text)
            for call in reply.calls {
                try Task.checkCancellation()
                if let outcome = try await execute(call, transcript: text) { outcomes.append(outcome) }
            }
            if reply.calls.isEmpty && !reply.labels.contains("vision") {
                let line = AppCopy.approved(reply.text) ?? AppCopy.fallback
                outcomes.append(Outcome(title: "SUMMIT", shown: line, spoken: line))
            }
            if let last = outcomes.last {
                answer = ContentAnswer(last.title, outcomes.map(\.shown).joined(separator: "\n"), source: last.source)
            }
            let spoken = outcomes.compactMap(\.spoken).joined(separator: " ")
            if !spoken.isEmpty { readAloud(spoken) }
            if reply.labels.contains("vision") && !reply.calls.contains(where: { $0.name == "analyze_camera" }) {
                openCamera()
            }
        } catch is CancellationError {
        } catch {
            self.error = AppCopy.approved(error.localizedDescription) ?? "The command could not be completed."
        }
    }

    func dismissAnswer() {
        answer = nil
        heard = nil
        stopSpeaking()
    }

    func setLayer(_ layer: String, visible: Bool) async {
        do {
            let result = try await mapCall(ToolCall(name: "set_layer", arguments: ["layer": .string(layer), "visible": .bool(visible)]))
            setLayerState(layer, visible: visible)
            if let show = AppCopy.approved(result.show) { answer = ContentAnswer("Map layers", show) }
        } catch {
            self.error = "The map layer could not be changed."
        }
    }

    func beginEmergency() {
        speaker.stopSpeaking(at: .immediate)
        if !isDemo { location.start() }
        report = RescueReport(arguments: ["incident_type": .string("other")], transcript: "")
    }

    /// System voice, offline. `slow` is for coordinates read to a dispatcher.
    func readAloud(_ text: String, slow: Bool = false) {
        guard let text = AppCopy.approved(text) else { return }
        speaker.stopSpeaking(at: .immediate)
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(language: "en-GB")
        if slow { utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.85 }
        speaker.speak(utterance)
    }

    func stopSpeaking() { speaker.stopSpeaking(at: .immediate) }

    private func loadEngine() async throws {
        if let loaded { try await loaded.value; return }
        let engine = self.engine
        let task = Task { try await engine.load() }
        loaded = task
        do { try await task.value }
        catch { loaded = nil; throw error }
    }

    private func markHazard(_ result: CameraResult) async throws {
        _ = try await mapCall(ToolCall(name: "clear_hazards", arguments: [:]))
        guard let position = result.positionAtCapture, let marker = position.coordinateAhead(metres: 180) else {
            throw ModelError.positionNeeded
        }
        guard position.isWithinTerrain else { throw ModelError.positionOutsideTerrain }
        _ = try await mapCall(ToolCall(name: "mark_hazard", arguments: [
            "hazard": .string(result.hazard), "label": .string(result.title),
            "lat": .number(marker.lat), "lon": .number(marker.lon), "radius_m": .number(90)
        ]))
    }

    /// What one call adds to the turn's answer card and to the spoken reply.
    private struct Outcome {
        let title: String
        let shown: String
        let spoken: String?
        var source: URL?
    }

    private func execute(_ call: ToolCall, transcript: String) async throws -> Outcome? {
        switch call.name {
        case "fly_to", "set_layer", "set_view", "show_route", "trace_route", "get_terrain_info":
            let result = try await mapCall(call)
            if call.name == "fly_to", let place = call.arguments["place"]?.string, place != "my_position" { goal = place }
            if call.name == "trace_route", let place = call.arguments["to"]?.string, result.routes?.isEmpty == false { goal = place }
            if call.name == "set_layer", let layer = call.arguments["layer"]?.string {
                setLayerState(layer, visible: call.arguments["visible"]?.bool ?? true)
            }
            let spoken = AppCopy.approved(result.say)
            guard let shown = AppCopy.approved(result.show) ?? spoken else { return nil }
            return Outcome(title: Self.title(for: call), shown: shown, spoken: spoken ?? shown)
        case "get_avalanche_forecast":
            var spoken = bulletin?.spokenSummary
            if terrain.ready, let result = try? await mapCall(call), let say = AppCopy.approved(result.say) { spoken = say }
            bulletinHere = spoken
            showsBulletin = true
            let line = spoken ?? "No avalanche bulletin is stored on this phone. Check the SLF bulletin when you have signal."
            return Outcome(title: "Avalanche bulletin", shown: line, spoken: line)
        case "get_hazard_advice", "get_first_aid", "get_gear_fix", "get_alpine_info":
            let found = content.lookup(call) ?? ContentAnswer("Offline reference", "No matching entry in the bundled reference.")
            return Outcome(title: found.title, shown: found.text, spoken: found.text, source: found.source)
        case "get_my_position":
            return positionAnswer(call.arguments["info"]?.string)
        case "analyze_camera":
            openCamera()
            return nil
        case "create_emergency_report":
            if !isDemo { location.start() }
            report = RescueReport(arguments: call.arguments, transcript: transcript)
            return Outcome(title: "Rescue report", shown: "Rescue report ready.",
                           spoken: "Rescue report ready. Call Rega on 1 4 1 4 or 1 1 2.")
        default:
            return Outcome(title: "SUMMIT", shown: AppCopy.fallback, spoken: AppCopy.fallback)
        }
    }

    private static func title(for call: ToolCall) -> String {
        let place = call.arguments["place"]?.string
        switch call.name {
        case "fly_to": return place == "my_position" ? "Your position" : place ?? "Map"
        case "set_layer": return "Map layers"
        case "set_view": return "Map view"
        case "show_route": return call.arguments["route"]?.string ?? "Route"
        case "trace_route": return call.arguments["to"]?.string.map { "Route to \($0)" } ?? "Route"
        default: return "Terrain"
        }
    }

    private func positionAnswer(_ info: String?) -> Outcome {
        guard let position else {
            if !isDemo { location.start() }
            let line = "Waiting for a GPS fix."
            return Outcome(title: "Position", shown: line, spoken: line)
        }
        switch info {
        case "heading":
            guard let heading = position.heading else {
                return Outcome(title: "Heading", shown: "Waiting for a compass reading.", spoken: "Waiting for a compass reading.")
            }
            let degrees = Int(heading.rounded()) % 360
            let word = Spoken.compassWord(heading)
            return Outcome(title: "Heading", shown: "\(degrees)° · \(word)", spoken: "Heading \(degrees) degrees, \(word).")
        case "coordinates":
            let gps = String(format: "%.5f", position.lat) + " N, " + String(format: "%.5f", position.lon) + " E"
            guard let grid = position.lv95 else {
                return Outcome(title: "Coordinates", shown: "GPS \(gps)", spoken: "Latitude \(Spoken.digits(String(format: "%.5f", position.lat))) north, longitude \(Spoken.digits(String(format: "%.5f", position.lon))) east.")
            }
            let east = Spoken.grid(grid[0])
            let north = Spoken.grid(grid[1])
            return Outcome(title: "Coordinates", shown: "LV95 E \(east) · N \(north)\nGPS \(gps)",
                           spoken: "Swiss grid east \(Spoken.digits(east)). North \(Spoken.digits(north)).")
        default:
            let elevation = position.elevation.map { "\(Int($0.rounded()).formatted()) m" }
            guard let near = Place.nearest(to: position) else {
                let shown = [isDemo ? "Demo position" : "Your position", elevation].compactMap { $0 }.joined(separator: " · ")
                return Outcome(title: "Position", shown: shown, spoken: shown)
            }
            let distance = near.metres < 150 ? "at \(near.place.name)" : "\(Int((near.metres / 50).rounded() * 50)) m from \(near.place.name)"
            let lead = isDemo ? "Demo position" : "You are"
            let shown = [lead + " " + distance, elevation].compactMap { $0 }.joined(separator: " · ")
            let spoken = "\(lead) \(distance)" + (position.elevation.map { ", at \(Int($0.rounded())) metres." } ?? ".")
            return Outcome(title: "Position", shown: shown, spoken: spoken)
        }
    }

    private func setLayerState(_ layer: String, visible: Bool) {
        if visible {
            if layer == "satellite" { layers.remove("topo") }
            if layer == "topo" { layers.remove("satellite") }
            layers.insert(layer)
        } else { layers.remove(layer) }
    }

    private func mapCall(_ call: ToolCall) async throws -> TerrainResult {
        let defaultsToMe = ["get_terrain_info", "get_avalanche_forecast"].contains(call.name)
        let place = call.arguments["place"]?.string ?? (defaultsToMe ? "my_position" : nil)
        let asksForPosition = place == "my_position"
            || (call.name == "trace_route" && (call.arguments["from"]?.string ?? "my_position") == "my_position")
            || (call.name == "set_view" && ["first_person", "follow_me"].contains(call.arguments["mode"]?.string ?? ""))
        if asksForPosition {
            guard let position else {
                if !isDemo { location.start() }
                throw ModelError.gpsNeeded
            }
            guard position.isWithinTerrain else { throw ModelError.positionOutsideTerrain }
            await terrain.setPosition(position)
        }
        let result = try await terrain.apply(call)
        guard result.ok else { throw ModelError.mapAction }
        return result
    }
}

enum ModelError: LocalizedError {
    case mapAction, gpsNeeded, positionNeeded, positionOutsideTerrain, previewOnly, modelConfiguration

    var errorDescription: String? {
        switch self {
        case .mapAction: "The map could not complete that action."
        case .gpsNeeded: "Waiting for your GPS position. Try again when a fix is available."
        case .positionNeeded: "The photo has no GPS fix and compass reading. Retake it after your position is available."
        case .positionOutsideTerrain: "Your position is outside the bundled Zermatt map."
        case .previewOnly: "Photo assessment is available in the scripted demo."
        case .modelConfiguration: "The bundled model configuration could not be opened."
        }
    }
}
