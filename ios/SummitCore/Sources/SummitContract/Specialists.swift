import Foundation

/// The router's labels (`shared/specialists.json` -> `router.labels`).
public enum RouteLabel: String, Sendable, CaseIterable {
    case controller, emergency, knowledge, vision, none
}

/// Every model the backend runs. Each trained one is a LoRA adapter on the shared Qwen3.5-2B base;
/// the describer is the separate Qwen3.5-0.8B vision model.
public enum ModelRole: String, Sendable, CaseIterable {
    case router, controller, emergency, knowledge, vision
    case visionDescriber = "vision_describer"
}

/// One specialist's settings from `shared/specialists.json`.
public struct SpecialistSpec: Sendable, Equatable {
    public let role: ModelRole
    public let tools: [String]
    public let maxCalls: Int
    /// Path relative to the repo root, e.g. `shared/prompts/controller.txt`.
    public let promptPath: String
    /// Adapter file name, e.g. `controller.gguf`. Missing file = run the plain base model.
    public let adapter: String?
}

public struct SpecialistCatalog: Sendable {
    public let router: SpecialistSpec
    public let specialists: [ModelRole: SpecialistSpec]
    /// The fixed sentence for `none` and for specialists that find nothing to do.
    public let noneReply: String

    public init(json: JSONValue) throws {
        func spec(_ role: ModelRole, _ key: String) throws -> SpecialistSpec {
            guard let entry = json[key] else { throw SchemaError.malformed("specialists.json has no \(key)") }
            let prompt = entry["prompt"]?.stringValue ?? "shared/prompts/\(key).txt"
            return SpecialistSpec(
                role: role,
                tools: entry["tools"]?.arrayValue?.compactMap(\.stringValue) ?? [],
                maxCalls: entry["max_calls"]?.intValue ?? 1,
                // Some entries add a note after the path ("shared/prompts/vision.txt (written when ...)").
                promptPath: String(prompt.split(separator: " ").first ?? Substring(prompt)),
                adapter: entry["adapter"]?.stringValue
            )
        }
        router = try spec(.router, "router")
        specialists = [
            .controller: try spec(.controller, "controller"),
            .emergency: try spec(.emergency, "emergency"),
            .knowledge: try spec(.knowledge, "knowledge"),
            .vision: try spec(.vision, "vision"),
        ]
        guard let reply = json["none"]?["reply"]?.stringValue else {
            throw SchemaError.malformed("specialists.json has no none.reply")
        }
        noneReply = reply
    }

    public init(contentsOf url: URL) throws {
        try self.init(json: JSONValue.parse(contentsOf: url))
    }

    public func spec(for label: RouteLabel) -> SpecialistSpec? {
        switch label {
        case .controller: return specialists[.controller]
        case .emergency: return specialists[.emergency]
        case .knowledge: return specialists[.knowledge]
        case .vision: return specialists[.vision]
        case .none: return nil
        }
    }
}
