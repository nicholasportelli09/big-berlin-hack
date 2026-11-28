import Foundation
import SummitContract

/// The folder the iPhone app ships with: every model, voice and data file the backend needs, so nothing is
/// downloaded on the phone. Add `SummitAssets/` to the app target as a folder reference.
///
///     SummitAssets/
///       assets-manifest.json            what was packed, for which engine, sizes
///       Config/summit-models.json       the config, with "engine" set to the packed engine
///       models/<artifact paths>         base model, vision model + projector, adapters present, WhisperKit, Phonon
///       shared/                         tools.json, specialists.json, prompts/
///       terrain/public/data/            terrain, places, routes, SLF bulletin
///       data/content/                   knowledge packs (when present on this checkout)
///       secrets.json                    API keys, written at build time from .env.local (never in git)
///
/// Built with `summit-models bundle <engine> --out <dir>`. Files are copied with APFS clones on the Mac, so a
/// 2.5 GB bundle costs no extra disk space.
public enum AppAssets {
    public static let folderName = "SummitAssets"
    public static let manifestName = "assets-manifest.json"
    public static let secretsName = "secrets.json"
    /// The Tavily pre-trip briefing fetched on the Mac before departure (`summit-models research`), if any.
    public static let briefingPath = "research/trip-briefing.json"

    public struct Manifest: Codable, Sendable, Equatable {
        public let engine: EngineKind
        public let builtAt: String
        public let artifacts: [String]
        public let skippedAdapters: [String]
        public let bytes: Int64

        enum CodingKeys: String, CodingKey {
            case engine, builtAt = "built_at", artifacts, skippedAdapters = "skipped_adapters", bytes
        }
    }

    public enum BuildError: Error, Equatable, CustomStringConvertible {
        case missing([String])
        case notOurFolder(String)

        public var description: String {
            switch self {
            case .missing(let ids): return "not on this Mac, download or import first: \(ids.joined(separator: ", "))"
            case .notOurFolder(let p): return "\(p) exists and is not a SummitAssets folder; not overwriting it"
            }
        }
    }

    /// The `SummitAssets` folder inside an app bundle, if the app ships one.
    public static func locate(in bundle: Bundle = .main) -> URL? {
        guard let url = bundle.url(forResource: folderName, withExtension: nil),
              FileManager.default.fileExists(atPath: url.appending(path: manifestName).path) else { return nil }
        return url
    }

    /// Packs everything one engine needs into `<parent>/SummitAssets`. Missing base / vision / voice models stop
    /// the build; missing adapters are fine (those roles run the base model) and are listed in the manifest.
    @discardableResult
    public static func build(engine: EngineKind, store: ModelStore, repoRoot: URL, into parent: URL,
                             now: Date = Date()) throws -> Manifest {
        let config = store.config
        let fm = FileManager.default
        let dest = parent.appending(path: folderName, directoryHint: .isDirectory)
        if fm.fileExists(atPath: dest.path) {
            guard fm.fileExists(atPath: dest.appending(path: manifestName).path) else {
                throw BuildError.notOurFolder(dest.path)
            }
            // Keep secrets.json and the research briefing (written by separate steps), replace everything else.
            for item in try fm.contentsOfDirectory(atPath: dest.path) where item != secretsName && item != "research" {
                try fm.removeItem(at: dest.appending(path: item))
            }
        }
        try fm.createDirectory(at: dest, withIntermediateDirectories: true)

        var packed: [String] = [], skipped: [String] = [], missing: [String] = []
        for id in try config.artifactIDs(for: engine) {
            let artifact = try config.artifact(id)
            guard try store.status(of: id) == .present else {
                if artifact.kind == .adapter { skipped.append(id) } else { missing.append(id) }
                continue
            }
            let source = try store.url(of: id)
            let target = dest.appending(path: "models/\(artifact.path)")
            try fm.createDirectory(at: target.deletingLastPathComponent(), withIntermediateDirectories: true)
            if artifact.kind == .textToSpeech {
                try copyPhononBundle(from: source, to: target)  // the export only, not the Mac's compiled copies
            } else {
                try fm.copyItem(at: source, to: target)
            }
            packed.append(id)
        }
        guard missing.isEmpty else {
            try? fm.removeItem(at: dest)
            throw BuildError.missing(missing)
        }

        for folder in ["shared", "terrain/public/data", "data/content"] {
            let source = repoRoot.appending(path: folder)
            guard fm.fileExists(atPath: source.path) else { continue }
            let target = dest.appending(path: folder)
            try fm.createDirectory(at: target.deletingLastPathComponent(), withIntermediateDirectories: true)
            try fm.copyItem(at: source, to: target)
        }

        var shipped = config
        shipped.engine = engine
        try fm.createDirectory(at: dest.appending(path: "Config"), withIntermediateDirectories: true)
        // The research query list (so the phone can refresh the briefing with signal).
        let research = repoRoot.appending(path: "ios/SummitCore/Config/trip-research.json")
        if fm.fileExists(atPath: research.path) {
            try fm.copyItem(at: research, to: dest.appending(path: "Config/trip-research.json"))
        }
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        try encoder.encode(shipped).write(to: dest.appending(path: "Config/summit-models.json"))

        let manifest = Manifest(engine: engine, builtAt: ISO8601DateFormatter().string(from: now), artifacts: packed,
                                skippedAdapters: skipped, bytes: try size(of: dest))
        try encoder.encode(manifest).write(to: dest.appending(path: manifestName))
        return manifest
    }

    /// Copies the files a Phonon export lists in its `bundle.json`, plus `bundle.json` itself.
    static func copyPhononBundle(from source: URL, to target: URL) throws {
        struct Listing: Decodable { struct File: Decodable { let path: String }; let files: [File] }
        let fm = FileManager.default
        let manifest = source.appending(path: "bundle.json")
        let listing = try JSONDecoder().decode(Listing.self, from: Data(contentsOf: manifest))
        try fm.createDirectory(at: target, withIntermediateDirectories: true)
        try fm.copyItem(at: manifest, to: target.appending(path: "bundle.json"))
        for file in listing.files {
            let to = target.appending(path: file.path)
            try fm.createDirectory(at: to.deletingLastPathComponent(), withIntermediateDirectories: true)
            try fm.copyItem(at: source.appending(path: file.path), to: to)
        }
    }

    static func size(of folder: URL) throws -> Int64 {
        let keys: [URLResourceKey] = [.fileSizeKey, .isRegularFileKey]
        var total: Int64 = 0
        let walker = FileManager.default.enumerator(at: folder, includingPropertiesForKeys: keys)
        while let url = walker?.nextObject() as? URL {
            let values = try url.resourceValues(forKeys: Set(keys))
            if values.isRegularFile == true { total += Int64(values.fileSize ?? 0) }
        }
        return total
    }
}

/// The API keys the online extras use. They ship inside the app as `SummitAssets/secrets.json`, written at build
/// time from the build Mac's `.env.local`; they are never committed. Environment variables of the same name win
/// (Mac tests, Xcode scheme). Anyone with the app file can extract them: rotate the keys after the event.
public struct SummitSecrets: Codable, Sendable, Equatable {
    public var gradiumAPIKey: String?
    public var gradiumVoiceID: String?
    public var tavilyAPIKey: String?
    public var vonageAPIKey: String?
    public var vonageAPISecret: String?

    public init(gradiumAPIKey: String? = nil, gradiumVoiceID: String? = nil, tavilyAPIKey: String? = nil,
                vonageAPIKey: String? = nil, vonageAPISecret: String? = nil) {
        self.gradiumAPIKey = gradiumAPIKey; self.gradiumVoiceID = gradiumVoiceID; self.tavilyAPIKey = tavilyAPIKey
        self.vonageAPIKey = vonageAPIKey; self.vonageAPISecret = vonageAPISecret
    }

    /// Variable name -> field. Only these names are ever read from `.env.local` or written to the app.
    public static var variables: [(name: String, key: WritableKeyPath<SummitSecrets, String?>)] {
        [("GRADIUM_API_KEY", \.gradiumAPIKey), ("GRADIUM_VOICE_ID", \.gradiumVoiceID),
         ("TAVILY_API_KEY", \.tavilyAPIKey), ("VONAGE_API_KEY", \.vonageAPIKey),
         ("VONAGE_API_SECRET", \.vonageAPISecret)]
    }

    enum CodingKeys: String, CodingKey {
        case gradiumAPIKey = "GRADIUM_API_KEY", gradiumVoiceID = "GRADIUM_VOICE_ID", tavilyAPIKey = "TAVILY_API_KEY"
        case vonageAPIKey = "VONAGE_API_KEY", vonageAPISecret = "VONAGE_API_SECRET"
    }

    /// The names that have a value (for logs: never print the values).
    public var presentNames: [String] {
        Self.variables.filter { (self[keyPath: $0.key] ?? "").isEmpty == false }.map(\.name)
    }

    public static func from(variables: [String: String]) -> SummitSecrets {
        var s = SummitSecrets()
        for v in Self.variables where !(variables[v.name] ?? "").isEmpty { s[keyPath: v.key] = variables[v.name] }
        return s
    }

    /// `KEY=value` lines; `#` comments, `export `, and single or double quotes are handled.
    public static func parseEnvFile(_ text: String) -> [String: String] {
        var out: [String: String] = [:]
        for raw in text.split(whereSeparator: \.isNewline) {
            var line = raw.trimmingCharacters(in: .whitespaces)
            if line.isEmpty || line.hasPrefix("#") { continue }
            if line.hasPrefix("export ") { line = String(line.dropFirst(7)) }
            guard let eq = line.firstIndex(of: "=") else { continue }
            let key = line[..<eq].trimmingCharacters(in: .whitespaces)
            var value = line[line.index(after: eq)...].trimmingCharacters(in: .whitespaces)
            if value.count >= 2, let q = value.first, q == "\"" || q == "'", value.last == q {
                value = String(value.dropFirst().dropLast())
            }
            out[key] = value
        }
        return out
    }

    /// The bundled file (if any), with environment variables taking precedence.
    public static func load(bundledFile: URL?, environment: [String: String] = ProcessInfo.processInfo.environment)
        -> SummitSecrets {
        var s = SummitSecrets()
        if let bundledFile, let data = try? Data(contentsOf: bundledFile),
           let decoded = try? JSONDecoder().decode(SummitSecrets.self, from: data) {
            s = decoded
        }
        for v in Self.variables {
            if let value = environment[v.name], !value.isEmpty { s[keyPath: v.key] = value }
        }
        return s
    }

    /// Writes `secrets.json` readable only by the owner.
    public func write(to file: URL) throws {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(self).write(to: file, options: .atomic)
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: file.path)
    }
}
