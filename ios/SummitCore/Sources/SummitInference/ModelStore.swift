import Foundation
import SummitContract

/// The models on this device: where each artifact lives, whether it is complete, importing trained files, and
/// whether an engine can run fully offline. Downloading is `ModelDownloader`; engines only ever read local files.
///
/// Two places, looked up in order: `directory` (writable: downloads, imports, Aristé's newer adapters) and
/// `bundledDirectory` (read-only: the models shipped inside the app, `SummitAssets/models`). A file in the writable
/// folder wins, so an adapter imported after shipping replaces the bundled one without a new build.
public struct ModelStore: Sendable {
    public let directory: URL
    public let bundledDirectory: URL?
    public let config: ModelConfig

    public init(directory: URL, bundledDirectory: URL? = nil, config: ModelConfig) {
        self.directory = directory
        self.bundledDirectory = bundledDirectory
        self.config = config
    }

    /// Where the artifact is present: the writable folder first, then the app bundle. nil when neither has it.
    public func location(of artifactID: String) throws -> URL? {
        for root in [directory] + [bundledDirectory].compactMap({ $0 }) {
            if try status(of: artifactID, in: root) == .present {
                return root.appending(path: try config.artifact(artifactID).path)
            }
        }
        return nil
    }

    /// True when the artifact is served from the app bundle (read-only).
    public func isBundled(_ artifactID: String) throws -> Bool {
        guard let bundledDirectory, let url = try location(of: artifactID) else { return false }
        return url.path.hasPrefix(bundledDirectory.path)
    }

    /// Creates the models folder and keeps it out of iCloud / Finder backups (gigabytes of re-downloadable files).
    public func prepareDirectory() throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        var url = directory
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try url.setResourceValues(values)
    }

    /// The artifact's file or folder: where it is present (writable folder first, then the app bundle), else
    /// where it would be downloaded or imported to.
    public func url(of artifactID: String) throws -> URL {
        try location(of: artifactID) ?? directory.appending(path: try config.artifact(artifactID).path)
    }

    public enum Status: Sendable, Equatable {
        case present
        case missing
        /// Exists but a file is missing or has the wrong size (an interrupted download).
        case incomplete(String)
    }

    /// Present if either place has it complete; otherwise the writable folder's status (missing / incomplete).
    public func status(of artifactID: String) throws -> Status {
        if let bundledDirectory, try status(of: artifactID, in: bundledDirectory) == .present,
           try status(of: artifactID, in: directory) != .present {
            return .present
        }
        return try status(of: artifactID, in: directory)
    }

    func status(of artifactID: String, in base: URL) throws -> Status {
        let artifact = try config.artifact(artifactID)
        let root = base.appending(path: artifact.path)
        let fm = FileManager.default
        guard fm.fileExists(atPath: root.path) else { return .missing }
        guard let files = artifact.source?.files else {
            return Self.looksComplete(root, artifact: artifact) ? .present : .incomplete(root.lastPathComponent)
        }
        for file in files {
            let target = Self.destination(of: file, artifact: artifact, root: root)
            guard let size = (try? fm.attributesOfItem(atPath: target.path))?[.size] as? Int else {
                return .incomplete(file.path)
            }
            if let expected = file.size, expected != size { return .incomplete(file.path) }
        }
        return .present
    }

    /// Where a downloaded file goes: the artifact path itself for a single-file artifact, else inside it.
    /// A repo folder shared by all files is dropped (`mlx/router/adapter_config.json` in a repo holding several
    /// adapters lands as `<artifact>/adapter_config.json`, where the engine looks for it).
    static func destination(of file: ModelConfig.SourceFile, artifact: ModelConfig.Artifact, root: URL) -> URL {
        if artifact.source?.files.count == 1, root.pathExtension == "gguf" { return root }
        let prefix = commonFolder(artifact.source?.files.map(\.path) ?? [])
        let relative = prefix.isEmpty ? file.path : String(file.path.dropFirst(prefix.count))
        return root.appending(path: relative)
    }

    /// "mlx/router/" for ["mlx/router/a.json", "mlx/router/b.safetensors"]; "" when files share no folder.
    static func commonFolder(_ paths: [String]) -> String {
        guard let first = paths.first else { return "" }
        var parts = first.split(separator: "/").dropLast().map(String.init)
        for path in paths.dropFirst() {
            let other = path.split(separator: "/").dropLast().map(String.init)
            while !parts.isEmpty && !other.starts(with: parts) { parts.removeLast() }
        }
        return parts.isEmpty ? "" : parts.joined(separator: "/") + "/"
    }

    /// A hand-imported artifact is complete when its format's key files are there.
    static func looksComplete(_ root: URL, artifact: ModelConfig.Artifact) -> Bool {
        let fm = FileManager.default
        func has(_ relative: String) -> Bool { fm.fileExists(atPath: root.appending(path: relative).path) }
        func hasSafetensors() -> Bool {
            ((try? fm.contentsOfDirectory(atPath: root.path)) ?? []).contains { $0.hasSuffix(".safetensors") }
        }
        switch (artifact.engine, artifact.kind) {
        case (_, .speechToText):
            // WhisperKit: the Core ML model folder and its tokenizer, side by side.
            return has("openai_whisper-base/AudioEncoder.mlmodelc")
                && has("tokenizers/models/openai/whisper-base/tokenizer.json")
        case (_, .textToSpeech):
            // Phonon: an exported Core ML bundle with its manifest.
            return has("bundle.json")
        case (.llamaCpp, _):
            return (try? GGUF.isGGUF(root)) == true
        case (.mlx, .adapter):
            return has("adapter_config.json") && hasSafetensors()
        case (.mlx, _), (nil, _):
            return has("config.json") && hasSafetensors()
        }
    }

    /// Ready to run with no network: every base model, the vision model and projector present. Adapters are
    /// optional (a missing one runs the plain base model), so they are listed separately.
    public func offlineReadiness(for engine: EngineKind) throws -> (ready: Bool, missing: [String], adapters: [String: Bool]) {
        var missing: [String] = []
        var adapters: [String: Bool] = [:]
        for id in try config.artifactIDs(for: engine) {
            let present = try status(of: id) == .present
            if try config.artifact(id).kind == .adapter {
                adapters[id] = present
            } else if !present {
                missing.append(id)
            }
        }
        return (missing.isEmpty, missing, adapters)
    }

    /// Engines cache adapters by path: after re-importing an artifact that is in use, call
    /// `ModelManager.unloadAll()` so the next request loads the new file.
    ///
    /// Copies a trained model or adapter (from distil labs, AirDrop, USB) into its place, after checking its
    /// format matches the artifact: a `.gguf` file for llama.cpp, a directory with `adapter_config.json` and
    /// `*.safetensors` (MLX adapter) or `config.json` and `*.safetensors` (MLX model).
    public func importArtifact(_ artifactID: String, from source: URL) throws {
        let artifact = try config.artifact(artifactID)
        guard Self.looksComplete(source, artifact: artifact) else {
            throw StoreError.wrongFormat(artifactID, expected: Self.expectedFormat(artifact))
        }
        try prepareDirectory()
        let target = directory.appending(path: artifact.path)
        let fm = FileManager.default
        try fm.createDirectory(at: target.deletingLastPathComponent(), withIntermediateDirectories: true)
        let staging = target.deletingLastPathComponent().appending(path: ".import-\(UUID().uuidString)")
        defer { try? fm.removeItem(at: staging) }  // nothing is left behind if any step fails
        try fm.copyItem(at: source, to: staging)
        if fm.fileExists(atPath: target.path) {
            _ = try fm.replaceItemAt(target, withItemAt: staging)
        } else {
            try fm.moveItem(at: staging, to: target)
        }
    }

    /// Removes the writable copy only (the app bundle is read-only; the bundled copy then serves again).
    public func remove(_ artifactID: String) throws {
        let target = directory.appending(path: try config.artifact(artifactID).path)
        if FileManager.default.fileExists(atPath: target.path) { try FileManager.default.removeItem(at: target) }
    }

    static func expectedFormat(_ a: ModelConfig.Artifact) -> String {
        switch (a.engine, a.kind) {
        case (_, .speechToText): return "a folder with openai_whisper-base/ and tokenizers/ (WhisperKit)"
        case (_, .textToSpeech): return "an exported Phonon Core ML folder with bundle.json"
        case (.llamaCpp, _): return "a .gguf file"
        case (.mlx, .adapter): return "a folder with adapter_config.json and .safetensors"
        case (.mlx, _), (nil, _): return "a folder with config.json and .safetensors"
        }
    }
}

public enum StoreError: Error, Equatable, CustomStringConvertible {
    case wrongFormat(String, expected: String)
    case missing(String)

    public var description: String {
        switch self {
        case .wrongFormat(let id, let expected): return "\(id) must be \(expected)"
        case .missing(let id): return "\(id) is not on this device; download or import it first"
        }
    }
}

enum GGUF {
    /// GGUF files start with the four bytes "GGUF".
    static func isGGUF(_ url: URL) throws -> Bool {
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }
        return try handle.read(upToCount: 4) == Data("GGUF".utf8)
    }
}
