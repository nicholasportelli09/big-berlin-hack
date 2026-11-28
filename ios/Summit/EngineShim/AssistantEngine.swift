import Foundation
import CoreGraphics

#if canImport(SummitEngine)
import SummitEngine

typealias JSONValue = SummitEngine.JSONValue
typealias ToolCall = SummitEngine.ToolCall
typealias HazardAssessment = SummitEngine.HazardAssessment
typealias EngineReply = SummitEngine.EngineReply
typealias AssistantEngine = SummitEngine.AssistantEngine
#else

public enum JSONValue: Codable, Equatable, Sendable {
    case string(String), number(Double), bool(Bool), object([String: JSONValue]), array([JSONValue]), null

    public init(from decoder: any Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() { self = .null }
        else if let value = try? container.decode(Bool.self) { self = .bool(value) }
        else if let value = try? container.decode(Double.self) { self = .number(value) }
        else if let value = try? container.decode(String.self) { self = .string(value) }
        else if let value = try? container.decode([String: JSONValue].self) { self = .object(value) }
        else { self = .array(try container.decode([JSONValue].self)) }
    }

    public func encode(to encoder: any Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .string(let value): try container.encode(value)
        case .number(let value): try container.encode(value)
        case .bool(let value): try container.encode(value)
        case .object(let value): try container.encode(value)
        case .array(let value): try container.encode(value)
        case .null: try container.encodeNil()
        }
    }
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
#endif

/// What the app runs: one turn's labels, calls and text. SummitEngine's `EngineReply` has no public initializer,
/// so the app's own engines (DemoEngine) return this, and `EngineAdapter` wraps any `AssistantEngine`.
struct EngineTurn: Sendable {
    let labels: [String]
    let calls: [ToolCall]
    let text: String?
}

protocol AppEngine: Sendable {
    func load() async throws
    func handle(transcript: String) async throws -> EngineTurn
    func assessHazard(image: CGImage) async throws -> HazardAssessment
}

/// The engine API as the engine lane ships it (`OnDeviceEngine`), seen as an `AppEngine`.
struct EngineAdapter: AppEngine {
    let engine: any AssistantEngine

    func load() async throws { try await engine.load() }

    func handle(transcript: String) async throws -> EngineTurn {
        let reply = try await engine.handle(transcript: transcript)
        return EngineTurn(labels: reply.labels, calls: reply.calls, text: reply.text)
    }

    func assessHazard(image: CGImage) async throws -> HazardAssessment {
        try await engine.assessHazard(image: image)
    }
}
