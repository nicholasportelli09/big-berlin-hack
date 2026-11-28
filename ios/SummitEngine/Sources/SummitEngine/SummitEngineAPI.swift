import Foundation
import CoreGraphics

public enum JSONValue: Codable, Equatable, Sendable {
    case string(String)
    case number(Double)
    case bool(Bool)
    case object([String: JSONValue])
    case array([JSONValue])
    case null
}

public struct ToolCall: Codable, Equatable, Sendable {
    public let name: String
    public let arguments: [String: JSONValue]

    public init(name: String, arguments: [String: JSONValue]) {
        self.name = name
        self.arguments = arguments
    }
}

public struct HazardAssessment: Codable, Equatable, Sendable {
    public let hazard: String
    public let confidence: String
    public let seen: String

    public init(hazard: String, confidence: String, seen: String) {
        self.hazard = hazard
        self.confidence = confidence
        self.seen = seen
    }
}

public struct EngineReply: Sendable {
    public let labels: [String]
    public let calls: [ToolCall]
    public let text: String?
    public let latencyMs: Double
}

public protocol AssistantEngine: Sendable {
    func load() async throws
    func handle(transcript: String) async throws -> EngineReply
    func assessHazard(image: CGImage) async throws -> HazardAssessment
}

public final class MockEngine: AssistantEngine {
    public init() {}

    public func load() async throws {}

    public func handle(transcript: String) async throws -> EngineReply {
        let transcript = transcript.lowercased()
        if transcript.contains("fell") || transcript.contains("emergency") {
            return EngineReply(labels: ["emergency"], calls: [
                ToolCall(name: "create_emergency_report", arguments: [
                    "incident_type": .string(transcript.contains("fell") ? "fall" : "other")
                ])
            ], text: nil, latencyMs: 0)
        }
        if transcript.contains("camera") || transcript.contains("scan") {
            return EngineReply(labels: ["vision"], calls: [], text: nil, latencyMs: 0)
        }
        if transcript.contains("how steep") || transcript.contains("slope angle") {
            return EngineReply(labels: ["knowledge"], calls: [
                ToolCall(name: "get_terrain_info", arguments: ["place": .string("my_position")])
            ], text: nil, latencyMs: 0)
        }
        if transcript.contains("slope") {
            return EngineReply(labels: ["controller"], calls: [
                ToolCall(name: "set_layer", arguments: [
                    "layer": .string("slope"), "visible": .bool(!transcript.contains("hide"))
                ])
            ], text: nil, latencyMs: 0)
        }
        if transcript.contains("matterhorn") || transcript.contains("hut") {
            let place = transcript.contains("hut") ? "Hörnli hut" : "Matterhorn"
            return EngineReply(labels: ["controller"], calls: [
                ToolCall(name: "fly_to", arguments: ["place": .string(place)])
            ], text: nil, latencyMs: 0)
        }
        return EngineReply(labels: ["none"], calls: [], text: SummitContract.noneReply, latencyMs: 0)
    }

    public func assessHazard(image: CGImage) async throws -> HazardAssessment {
        HazardAssessment(hazard: "crevasse", confidence: "medium", seen: "Example photo assessment")
    }
}

extension JSONValue {
    public init(from decoder: any Decoder) throws {
        let value = try decoder.singleValueContainer()
        if value.decodeNil() { self = .null }
        else if let decoded = try? value.decode(Bool.self) { self = .bool(decoded) }
        else if let decoded = try? value.decode(Double.self) { self = .number(decoded) }
        else if let decoded = try? value.decode(String.self) { self = .string(decoded) }
        else if let decoded = try? value.decode([String: JSONValue].self) { self = .object(decoded) }
        else { self = .array(try value.decode([JSONValue].self)) }
    }

    public func encode(to encoder: any Encoder) throws {
        var value = encoder.singleValueContainer()
        switch self {
        case .string(let decoded): try value.encode(decoded)
        case .number(let decoded): try value.encode(decoded)
        case .bool(let decoded): try value.encode(decoded)
        case .object(let decoded): try value.encode(decoded)
        case .array(let decoded): try value.encode(decoded)
        case .null: try value.encodeNil()
        }
    }
}
