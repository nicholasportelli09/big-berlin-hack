import Foundation
import SummitContract

/// `Config/summit-models.json`: which engine runs, and which files every model role needs on each engine.
/// Switching engines is a config change (or `SUMMIT_ENGINE=mlx`); no code changes.
public struct ModelConfig: Codable, Sendable, Equatable {
    public var engine: EngineKind
    public var engines: [String: EngineModels]
    /// Speech models, shared by both engines (they run on Core ML, not on llama.cpp or MLX).
    public var voice: VoiceModels?
    public var artifacts: [String: Artifact]

    public struct VoiceModels: Codable, Sendable, Equatable {
        /// Artifact id of the speech-recognition model folder (WhisperKit).
        public var speechToText: String?
        /// Artifact id of the offline voice folder (Gradium Phonon).
        public var textToSpeech: String?

        enum CodingKeys: String, CodingKey { case speechToText = "speech_to_text", textToSpeech = "text_to_speech" }
    }

    public struct EngineModels: Codable, Sendable, Equatable {
        /// The shared base model every text role runs on.
        public var textBase: String
        /// Per role (`ModelRole` raw value): an adapter on the base, or a whole model of its own.
        public var roles: [String: RoleModel]
        public var vision: VisionModel?

        enum CodingKeys: String, CodingKey { case textBase = "text_base", roles, vision }
    }

    public struct RoleModel: Codable, Sendable, Equatable {
        /// Artifact id of a LoRA adapter on `text_base`.
        public var adapter: String?
        /// Artifact id of a standalone (merged) model; replaces `text_base` for this role.
        public var model: String?
    }

    public struct VisionModel: Codable, Sendable, Equatable {
        public var model: String
        public var projector: String?
        /// The camera's photo step (`PhotoCheck` raw value). Absent or unknown = `describer`.
        public var photoCheck: String?

        enum CodingKeys: String, CodingKey { case model, projector, photoCheck = "photo_check" }

        public init(model: String, projector: String? = nil, photoCheck: String? = nil) {
            self.model = model; self.projector = projector; self.photoCheck = photoCheck
        }
    }

    /// The camera's photo step: `SUMMIT_PHOTO_CHECK` when set to a known value, else the engine's
    /// `vision.photo_check`, else the describer. A typo never stops the app: it means the describer.
    public func photoCheck(for engine: EngineKind,
                           environment: [String: String] = ProcessInfo.processInfo.environment) -> PhotoCheck {
        environment["SUMMIT_PHOTO_CHECK"].flatMap(PhotoCheck.init(rawValue:))
            ?? (try? models(for: engine))?.vision?.photoCheck.flatMap(PhotoCheck.init(rawValue:))
            ?? .describer
    }

    public struct Artifact: Codable, Sendable, Equatable {
        public enum Kind: String, Codable, Sendable {
            case model, adapter, projector
            case speechToText = "speech_to_text", textToSpeech = "text_to_speech"
        }
        /// nil for voice models, which both engines share.
        public var engine: EngineKind?
        public var kind: Kind
        /// Relative to the models directory. A file (GGUF) or a directory (MLX model or adapter).
        public var path: String
        /// Where to download it; nil = imported by hand (trained adapters).
        public var source: Source?
    }

    public struct Source: Codable, Sendable, Equatable {
        public var repo: String
        /// A commit hash pins the exact files; "main" follows the repo.
        public var revision: String?
        public var files: [SourceFile]
    }

    public struct SourceFile: Codable, Sendable, Equatable {
        /// Path inside the repo.
        public var path: String
        public var size: Int?
        /// Checked after download when present (Hugging Face gives it for LFS files).
        public var sha256: String?
    }

    public init(engine: EngineKind, engines: [String: EngineModels], voice: VoiceModels? = nil,
                artifacts: [String: Artifact]) {
        self.engine = engine; self.engines = engines; self.voice = voice; self.artifacts = artifacts
    }

    /// The voice artifacts in use (both engines need them to run offline).
    public var voiceArtifactIDs: [String] { [voice?.speechToText, voice?.textToSpeech].compactMap { $0 } }

    public static func load(from url: URL) throws -> ModelConfig {
        try JSONDecoder().decode(ModelConfig.self, from: Data(contentsOf: url))
    }

    /// The engine to run: `SUMMIT_ENGINE` when set to a known engine, else the file's `engine`.
    public func selectedEngine(environment: [String: String] = ProcessInfo.processInfo.environment) -> EngineKind {
        environment["SUMMIT_ENGINE"].flatMap(EngineKind.init(rawValue:)) ?? engine
    }

    public func models(for engine: EngineKind) throws -> EngineModels {
        guard let models = engines[engine.rawValue] else { throw ConfigError.noEngineEntry(engine.rawValue) }
        return models
    }

    public func artifact(_ id: String) throws -> Artifact {
        guard let artifact = artifacts[id] else { throw ConfigError.unknownArtifact(id) }
        return artifact
    }

    /// Every artifact one engine needs, base models first (adapters last: they are optional).
    public func artifactIDs(for engine: EngineKind) throws -> [String] {
        let m = try models(for: engine)
        var ids = [m.textBase]
        if let v = m.vision { ids.append(v.model); if let p = v.projector { ids.append(p) } }
        for role in ModelRole.allCases {
            if let r = m.roles[role.rawValue] { ids += [r.model, r.adapter].compactMap { $0 } }
        }
        ids += voiceArtifactIDs
        var seen = Set<String>()
        return ids.filter { seen.insert($0).inserted }
    }

    /// Checks every reference points at an artifact of the right engine and kind.
    public func validate() throws {
        if let stt = voice?.speechToText {
            let a = try artifact(stt)
            guard a.engine == nil, a.kind == .speechToText else {
                throw ConfigError.wrongArtifact(id: stt, expected: "speech_to_text (no engine)")
            }
        }
        if let tts = voice?.textToSpeech {
            let a = try artifact(tts)
            guard a.engine == nil, a.kind == .textToSpeech else {
                throw ConfigError.wrongArtifact(id: tts, expected: "text_to_speech (no engine)")
            }
        }
        for (name, models) in engines {
            guard let engine = EngineKind(rawValue: name) else { throw ConfigError.noEngineEntry(name) }
            func check(_ id: String, _ kind: Artifact.Kind) throws {
                let a = try artifact(id)
                guard a.engine == engine, a.kind == kind else {
                    throw ConfigError.wrongArtifact(id: id, expected: "\(engine.rawValue) \(kind.rawValue)")
                }
            }
            try check(models.textBase, .model)
            if let v = models.vision {
                try check(v.model, .model)
                if let p = v.projector { try check(p, .projector) }
            }
            for (role, r) in models.roles {
                guard ModelRole(rawValue: role) != nil else { throw ConfigError.unknownRole(role) }
                if let a = r.adapter { try check(a, .adapter) }
                if let m = r.model { try check(m, .model) }
            }
        }
    }
}

/// How the camera turns a photo into the vision interpreter's photo line.
public enum PhotoCheck: String, Sendable, Equatable, CaseIterable {
    /// The describer writes three free lines (the path since 28 Nov; the default).
    case describer
    /// `YesNoPhotoCheck` at its strict operating point: "no hazard" only at P >= 0.94.
    case yesNoStrict = "yesno_strict"
    /// `YesNoPhotoCheck` at its default operating point: "no hazard" at P >= 0.5.
    case yesNoDefault = "yesno_default"

    /// The operating point in `calibration.json`; nil for the describer.
    public var operatingPoint: String? {
        switch self {
        case .describer: return nil
        case .yesNoStrict: return "strict"
        case .yesNoDefault: return "default"
        }
    }
}

public enum ConfigError: Error, Equatable, CustomStringConvertible {
    case noEngineEntry(String)
    case unknownArtifact(String)
    case unknownRole(String)
    case wrongArtifact(id: String, expected: String)

    public var description: String {
        switch self {
        case .noEngineEntry(let e): return "summit-models.json has no engine \(e)"
        case .unknownArtifact(let a): return "summit-models.json has no artifact \(a)"
        case .unknownRole(let r): return "unknown model role \(r)"
        case .wrongArtifact(let id, let expected): return "\(id) is not a \(expected)"
        }
    }
}
