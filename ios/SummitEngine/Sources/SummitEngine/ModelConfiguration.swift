import Foundation
import CoreGraphics

public struct SummitModelStack: Codable, Sendable {
    public enum Mode: String, Codable, Sendable {
        case shared2B = "shared_2b"
        case merged2B = "merged_2b"
        case student08B = "student_0.8b"
    }

    public struct Vision: Codable, Sendable {
        public let projector: String
        public let model: String?

        public init(projector: String, model: String? = nil) {
            self.projector = projector
            self.model = model
        }
    }

    public let mode: Mode
    public let base: String?
    public let adapters: [String: String]?
    public let merged: [String: String]?
    public let vision: Vision?
    /// Optional prompt files (role -> UTF-8 text file in the model directory) for models trained on a prompt
    /// other than the bundled one. Roles: router, controller, emergency, knowledge, vision, vision_describer.
    public let prompts: [String: String]?

    public init(
        mode: Mode, base: String? = nil, adapters: [String: String]? = nil,
        merged: [String: String]? = nil, vision: Vision? = nil, prompts: [String: String]? = nil
    ) {
        self.mode = mode
        self.base = base
        self.adapters = adapters
        self.merged = merged
        self.vision = vision
        self.prompts = prompts
    }

    func validated() throws -> Self {
        let textRoles: Set<String> = ["router", "controller", "emergency", "knowledge", "vision"]
        let adapters = adapters ?? [:]
        let merged = merged ?? [:]
        let prompts = prompts ?? [:]
        guard Set(adapters.keys).isSubset(of: textRoles), Set(merged.keys).isSubset(of: textRoles),
              Set(prompts.keys).isSubset(of: textRoles.union(["vision_describer"])),
              adapters.isEmpty || base != nil,
              Set(adapters.keys).isDisjoint(with: merged.keys),
              base != nil || merged["router"] != nil,
              vision == nil || vision?.model != nil || base != nil
        else { throw SummitEngineError.invalidConfiguration(mode.rawValue) }

        let files = [base, vision?.model, vision?.projector].compactMap { $0 }
            + Array(adapters.values) + Array(merged.values) + Array(prompts.values)
        guard files.allSatisfy({ name in
            !name.isEmpty && !name.hasPrefix("/") && !name.contains("\u{0}")
                && !name.split(separator: "/").contains("..")
        }) else { throw SummitEngineError.invalidConfiguration("model paths must be relative to the model directory") }
        return self
    }

    func files(in directory: URL) throws -> [ModelFileMeasurement] {
        var roles: [String: [String]] = [:]
        if let base { roles[base, default: []].append("base") }
        if let vision {
            roles[vision.projector, default: []].append("mmproj")
            if let model = vision.model ?? base { roles[model, default: []].append("describer") }
        }
        for (role, file) in adapters ?? [:] { roles[file, default: []].append("adapter:\(role)") }
        for (role, file) in merged ?? [:] { roles[file, default: []].append("merged:\(role)") }

        return try roles.keys.sorted().map { path in
            let url = directory.appendingPathComponent(path).resolvingSymlinksInPath()
            let values = try? url.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey])
            guard let values, values.isRegularFile == true, let size = values.fileSize, size > 0 else {
                throw SummitEngineError.missingFile(path)
            }
            return ModelFileMeasurement(path: path, roles: roles[path, default: []].sorted(), bytes: UInt64(size))
        }
    }
}

struct GenerationRequest {
    let role: String
    let system: String
    let user: String
    let tools: [String]
    let image: CGImage?
    let maxTokens: Int
}

struct GenerationResult {
    let text: String
    let modelSource: String
    let loadMs: Double
    var promptTokens = 0
    var reusedPromptTokens = 0
    var prefillMs: Double = 0
    let firstTokenMs: Double?
    let generatedTokens: Int
    let decodeMs: Double
}

protocol SummitBackend: AnyObject {
    func load(includeVision: Bool) throws
    func generate(_ request: GenerationRequest) throws -> GenerationResult
    var runtime: String { get }
    /// Bytes held by cached prompt-prefix states.
    var cachedStateBytes: Int { get }
    /// Computes and keeps the request's prompt-prefix state without generating.
    func warmPrefix(_ request: GenerationRequest) throws
}

extension SummitBackend {
    var cachedStateBytes: Int { 0 }
    func warmPrefix(_ request: GenerationRequest) throws {}
}
