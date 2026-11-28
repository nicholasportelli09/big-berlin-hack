import Foundation

public enum SummitEngineError: LocalizedError, Sendable {
    case unavailableBackend
    case invalidConfiguration(String)
    case missingFile(String)
    case modelLoad(String)
    case adapterLoad(String)
    case projectionLoad(String)
    case inference(String)
    case invalidRouterReply
    case invalidToolReply(String)

    public var errorDescription: String? {
        switch self {
        case .unavailableBackend: "The llama.cpp framework is missing from this build."
        case .invalidConfiguration(let detail): "Invalid model configuration: \(detail)."
        case .missingFile(let name): "Missing model file: \(name)."
        case .modelLoad(let name): "Could not load model: \(name)."
        case .adapterLoad(let name): "Could not load or apply adapter: \(name)."
        case .projectionLoad(let name): "Could not load image projector: \(name)."
        case .inference(let detail): "On-device inference failed: \(detail)."
        case .invalidRouterReply: "The router returned an invalid label."
        case .invalidToolReply(let label): "The \(label) model returned an invalid tool call."
        }
    }

    var permitsModelFallback: Bool {
        switch self {
        case .missingFile, .modelLoad, .adapterLoad, .projectionLoad: true
        default: false
        }
    }
}

struct ToolDefinition: Decodable {
    let type: String
    let function: Function

    struct Function: Decodable {
        let name: String
        let parameters: Parameters
    }

    struct Parameters: Decodable {
        let properties: [String: Property]
        let required: [String]
    }

    struct Property: Decodable {
        let type: String
        let options: [JSONValue]?
        let defaultValue: JSONValue?

        enum CodingKeys: String, CodingKey {
            case type
            case options = "enum"
            case defaultValue = "default"
        }

        func accepts(_ value: JSONValue) -> Bool {
            let matches = switch (type, value) {
            case ("string", .string), ("boolean", .bool): true
            case ("integer", .number(let number)): Int(exactly: number) != nil
            case ("number", .number(let number)): number.isFinite
            default: false
            }
            return matches && (options?.contains(value) ?? true)
        }

        func decodeParameter(_ rawValue: String) -> JSONValue? {
            // Qwen emits bare strings, numbers and Python/Jinja booleans inside its parameter tags.
            switch type {
            case "string":
                return .string(rawValue)
            case "boolean":
                if rawValue == "true" || rawValue == "True" { return .bool(true) }
                if rawValue == "false" || rawValue == "False" { return .bool(false) }
                return nil
            case "integer", "number":
                return try? JSONDecoder().decode(JSONValue.self, from: Data(rawValue.utf8))
            default:
                return nil
            }
        }
    }
}

struct SummitContract {
    static let noneReply = "I can help with the map, the avalanche bulletin, terrain and emergencies."

    struct Role: Decodable {
        var labels: [String]?
        var tools: [String]?
        var maxCalls: Int?

        enum CodingKeys: String, CodingKey {
            case labels, tools
            case maxCalls = "max_calls"
        }
    }

    let roles: [String: Role]
    private let tools: [String: ToolDefinition]
    private let rawTools: [String: String]
    private let prompts: [String: String]

    init(visionPrompt: String? = nil) throws {
        func data(_ filename: String) throws -> Data {
            guard let url = Bundle.module.resourceURL?.appendingPathComponent("Contract/\(filename)") else {
                throw SummitEngineError.invalidConfiguration("contract bundle is unavailable")
            }
            return try Data(contentsOf: url)
        }

        let decoder = JSONDecoder()
        roles = try decoder.decode([String: Role].self, from: data("specialists.json"))
        let source = try data("tools.json")
        let definitions = try decoder.decode([ToolDefinition].self, from: source)
        let rawDefinitions = Self.renderToolObjects(source)
        guard definitions.count == rawDefinitions.count else {
            throw SummitEngineError.invalidConfiguration("tool definitions could not be rendered")
        }
        tools = Dictionary(uniqueKeysWithValues: definitions.map { ($0.function.name, $0) })
        rawTools = Dictionary(uniqueKeysWithValues: zip(definitions.map(\.function.name), rawDefinitions))

        // The bundled prompts are the model lane's training prompts (PROMPTS.json, Scripts/sync_prompts.py).
        var prompts: [String: String] = [:]
        for role in Self.promptRoles {
            prompts[role] = String(decoding: try data("\(role).txt"), as: UTF8.self)
        }
        if let visionPrompt { prompts["vision"] = visionPrompt }
        self.prompts = prompts
    }

    static let promptRoles = ["router", "controller", "emergency", "knowledge", "vision", "vision_describer"]

    func systemPrompt(for role: String) throws -> String {
        guard let system = prompts[role] else {
            throw SummitEngineError.invalidConfiguration("unknown role \(role)")
        }
        return system
    }

    func toolSchemas(for role: String) throws -> [String] {
        try (roles[role]?.tools ?? []).map { name in
            guard let schema = rawTools[name] else {
                throw SummitEngineError.invalidConfiguration("unknown tool \(name)")
            }
            return schema
        }
    }

    func parseLabels(_ output: String) throws -> [String] {
        let labels = output.split(whereSeparator: \.isWhitespace).map(String.init)
        let known = roles["router"]?.labels ?? []
        guard (1...2).contains(labels.count), Set(labels).count == labels.count,
              labels.allSatisfy(known.contains),
              labels.count == 1 || (!labels.contains("emergency") && !labels.contains("none"))
        else { throw SummitEngineError.invalidRouterReply }
        return labels
    }

    func allowedTools(for role: String) throws -> (definitions: [String: ToolDefinition], limit: Int) {
        guard let spec = roles[role], let names = spec.tools, let limit = spec.maxCalls else {
            throw SummitEngineError.invalidToolReply(role)
        }
        let definitions = tools.filter { names.contains($0.key) }
        guard definitions.count == names.count else {
            throw SummitEngineError.invalidConfiguration("unknown tool for \(role)")
        }
        return (definitions, limit)
    }

    /// The tool definitions a role may call (none for the router).
    func definitions(for role: String) -> [String: ToolDefinition] {
        let names = Set(roles[role]?.tools ?? [])
        return tools.filter { names.contains($0.key) }
    }

    /// The specialists whose calls end-to-end scoring collects (eval_llama.py's SPECIALIST_TOOLS).
    func isSpecialist(_ label: String) -> Bool {
        ["controller", "emergency", "knowledge"].contains(label)
    }

    /// Calls without the arguments left at their schema default, so "from: my_position" equals no "from".
    func normalized(_ calls: [ToolCall]) -> [ToolCall] {
        calls.map { call in
            let properties = tools[call.name]?.function.parameters.properties ?? [:]
            return ToolCall(name: call.name, arguments: call.arguments.filter { key, value in
                properties[key]?.defaultValue != value
            })
        }
    }

    /// The pipeline's calls in the router's label order, with the camera step as analyze_camera, the way
    /// model/specialists/eval_llama.py scores a whole request.
    func endToEndCalls(_ reply: EngineReply) -> [ToolCall] {
        reply.labels.flatMap { label -> [ToolCall] in
            if label == "vision" { return [ToolCall(name: "analyze_camera", arguments: [:])] }
            let owned = Set(roles[label]?.tools ?? [])
            return reply.calls.filter { owned.contains($0.name) }
        }
    }

    // Keep the tools' key order and literal Unicode when rendering the Qwen tool list.
    private static func renderToolObjects(_ data: Data) -> [String] {
        var objects: [String] = []
        var object: [UInt8] = []
        var depth = 0
        var quoted = false
        var escaped = false

        for byte in data {
            if quoted {
                object.append(byte)
                if escaped { escaped = false }
                else if byte == 92 { escaped = true }
                else if byte == 34 { quoted = false }
                continue
            }
            switch byte {
            case 123, 91:
                depth += 1
                if depth > 1 { object.append(byte) }
            case 125, 93:
                if depth > 1 { object.append(byte) }
                depth -= 1
                if depth == 1 {
                    objects.append(String(decoding: object, as: UTF8.self))
                    object.removeAll(keepingCapacity: true)
                }
            case 34:
                quoted = true
                object.append(byte)
            case 44, 58:
                if depth > 1 { object.append(contentsOf: [byte, 32]) }
            case 9, 10, 13, 32:
                continue
            default:
                if depth > 1 { object.append(byte) }
            }
        }
        return objects
    }
}
