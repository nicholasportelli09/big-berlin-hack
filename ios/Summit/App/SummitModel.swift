import AVFoundation
import Observation
import UIKit

enum EngineSelection {
    static let engine: any AssistantEngine = MockEngine()
    static let simulated = engine is MockEngine
}

struct CameraResult: Identifiable {
    let id = UUID()
    let assessment: HazardAssessment
    let isDemo: Bool

    var hazard: String { assessment.hazard }
    var isUncertain: Bool { hazard == "none" || assessment.confidence.lowercased() == "low" }
    var title: String {
        if hazard == "none" { return "No hazard recognised" }
        if hazard == "crevasse" { return "Possible crevasse" }
        if hazard == "other" { return "Possible hazard" }
        return "Possible \(AppCopy.approved(hazard.replacingOccurrences(of: "_", with: " ")) ?? "hazard")"
    }
}

@MainActor @Observable
final class SummitModel {
    let terrain = TerrainBridge()
    let location = LocationService()
    let bulletin = AvalancheBulletin.bundled()
    let isDemo: Bool
    let simulatedEngine: Bool

    var showsCamera = false
    var showsBulletin = false
    var showsLayers = false
    var report: RescueReport?
    var answer: ContentAnswer?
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
    @ObservationIgnored private var hazardMarked = false
    @ObservationIgnored private var goal: String?

    init(engine: any AssistantEngine, demo: Bool, simulatedEngine: Bool) {
        self.engine = engine
        self.isDemo = demo
        self.simulatedEngine = simulatedEngine
        terrain.onCameraRequested = { [weak self] in self?.openCamera() }
    }

    var position: PositionFix? { isDemo ? .demo : location.position }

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
        try await loadEngine()
        let assessment = try await engine.assessHazard(image: photo)
        try Task.checkCancellation()
        cameraResult = CameraResult(assessment: assessment, isDemo: simulatedEngine)
        route = nil
        routeDestination = nil
        terrainNotice = nil
        hazardMarked = false
        answer = nil
        if terrain.ready {
            _ = try? await terrain.apply(ToolCall(name: "clear_hazards", arguments: [:]))
            _ = try? await terrain.apply(ToolCall(name: "clear_route", arguments: [:]))
            if let result = cameraResult, !result.isUncertain {
                try? await markHazard(result)
            }
        }
    }

    func goAround() async {
        guard !routing, let cameraResult, !cameraResult.isUncertain else { return }
        guard let destination = goal ?? (isDemo ? "Hörnli hut" : nil) else {
            terrainNotice = "Choose a route destination with a map command first."
            return
        }
        routing = true
        terrainNotice = nil
        defer { routing = false }
        do {
            if !hazardMarked { try await markHazard(cameraResult) }
            let result = try await terrain.apply(ToolCall(name: "trace_route", arguments: [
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
        hazardMarked = false
        guard terrain.ready else { return }
        _ = try? await terrain.apply(ToolCall(name: "clear_route", arguments: [:]))
        _ = try? await terrain.apply(ToolCall(name: "clear_hazards", arguments: [:]))
    }

    func submit(_ transcript: String) async {
        let text = transcript.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, !commandBusy else { return }
        commandBusy = true
        error = nil
        answer = nil
        defer { commandBusy = false }
        do {
            try await loadEngine()
            let reply = try await engine.handle(transcript: text)
            for call in reply.calls {
                try Task.checkCancellation()
                try await execute(call, transcript: text)
            }
            if reply.labels.contains("vision") { openCamera() }
            if reply.calls.isEmpty && !reply.labels.contains("vision") {
                answer = ContentAnswer("SUMMIT", AppCopy.approved(reply.text) ?? AppCopy.fallback)
            }
        } catch is CancellationError {
        } catch {
            self.error = AppCopy.approved(error.localizedDescription) ?? "The command could not be completed."
        }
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

    func readAloud(_ text: String) {
        guard let text = AppCopy.approved(text) else { return }
        speaker.stopSpeaking(at: .immediate)
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(language: "en-GB")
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
        guard let position, let heading = position.heading else { throw ModelError.positionNeeded }
        guard position.isWithinTerrain else { throw ModelError.positionOutsideTerrain }
        await terrain.setPosition(position)
        _ = try await mapCall(ToolCall(name: "mark_hazard", arguments: [
            "hazard": .string(result.hazard), "label": .string(result.title),
            "distance_m": .number(180), "heading_deg": .number(heading), "radius_m": .number(90)
        ]))
        hazardMarked = true
    }

    private func execute(_ call: ToolCall, transcript: String) async throws {
        switch call.name {
        case "fly_to", "set_layer", "set_view", "show_route", "trace_route", "get_terrain_info":
            let result = try await mapCall(call)
            if call.name == "fly_to", let place = call.arguments["place"]?.string, place != "my_position" { goal = place }
            if call.name == "trace_route", let place = call.arguments["to"]?.string, result.routes?.isEmpty == false { goal = place }
            if call.name == "set_layer", let layer = call.arguments["layer"]?.string {
                setLayerState(layer, visible: call.arguments["visible"]?.bool ?? true)
            }
            if let text = AppCopy.approved(result.show) ?? AppCopy.approved(result.say) { answer = ContentAnswer("Terrain", text) }
        case "get_avalanche_forecast":
            if let place = call.arguments["place"]?.string, place != "my_position", terrain.ready {
                let result = try await mapCall(call)
                if let response = AppCopy.approved(result.say) {
                    answer = ContentAnswer("Avalanche bulletin", response)
                }
            }
            showsBulletin = true
        case "get_hazard_advice", "get_first_aid", "get_gear_fix", "get_alpine_info":
            answer = content.lookup(call) ?? ContentAnswer("Offline reference", "No matching entry in the bundled reference.")
            if let answer { readAloud(answer.text) }
        case "get_my_position":
            answer = ContentAnswer("Position", positionText(call.arguments["info"]?.string))
        case "analyze_camera":
            openCamera()
        case "create_emergency_report":
            if !isDemo { location.start() }
            report = RescueReport(arguments: call.arguments, transcript: transcript)
        default:
            answer = ContentAnswer("SUMMIT", AppCopy.fallback)
        }
    }

    private func positionText(_ info: String?) -> String {
        guard let position else { return "Waiting for a GPS fix. Use the location button to enable positioning." }
        if info == "heading" {
            return position.heading.map { "Heading \(Int($0.rounded()))°" } ?? "Waiting for a compass reading."
        }
        if isDemo, info == "location" { return "Demo position near Schwarzsee." }
        return String(format: "%.5f°, %.5f°", position.lat, position.lon)
    }

    private func setLayerState(_ layer: String, visible: Bool) {
        if visible {
            if layer == "satellite" { layers.remove("topo") }
            if layer == "topo" { layers.remove("satellite") }
            layers.insert(layer)
        } else { layers.remove(layer) }
    }

    private func mapCall(_ call: ToolCall) async throws -> TerrainResult {
        let result = try await terrain.apply(call)
        guard result.ok else { throw ModelError.mapAction }
        return result
    }
}

enum ModelError: LocalizedError {
    case mapAction, positionNeeded, positionOutsideTerrain, previewOnly

    var errorDescription: String? {
        switch self {
        case .mapAction: "The map could not complete that action."
        case .positionNeeded: "A GPS fix and compass reading are needed to mark the estimated area."
        case .positionOutsideTerrain: "Your position is outside the bundled Zermatt map."
        case .previewOnly: "Photo assessment is available in the scripted demo."
        }
    }
}
