import CryptoKit
import Foundation
import SummitContract

/// Downloads artifacts from Hugging Face before departure, so everything after runs offline. Each file goes to a
/// temporary file first, is checked (size, and sha256 where the config has it), then moved into place, so an
/// interrupted download never leaves a half file where an engine would load it. Files already present with the
/// right size are skipped.
public struct ModelDownloader: Sendable {
    public let store: ModelStore
    /// For private repos (e.g. trained models shared on Hugging Face). From the app's settings, never committed.
    public let token: String?
    public let session: URLSession
    public let host: URL

    public init(store: ModelStore, token: String? = nil, session: URLSession = .shared,
                host: URL = URL(string: "https://huggingface.co")!) {
        self.store = store; self.token = token; self.session = session; self.host = host
    }

    public struct Progress: Sendable, Equatable {
        public let artifact: String
        public let file: String
        public let fileIndex: Int
        public let fileCount: Int
    }

    /// Downloads everything one engine needs (base models, vision model, projector). Adapters have no source.
    public func downloadAll(for engine: EngineKind,
                            progress: @escaping @Sendable (Progress) -> Void = { _ in }) async throws {
        for id in try store.config.artifactIDs(for: engine) where try store.config.artifact(id).source != nil {
            try await download(id, progress: progress)
        }
    }

    public func download(_ artifactID: String,
                         progress: @escaping @Sendable (Progress) -> Void = { _ in }) async throws {
        let artifact = try store.config.artifact(artifactID)
        guard let source = artifact.source else { throw StoreError.missing(artifactID) }
        let root = store.directory.appending(path: artifact.path)
        let fm = FileManager.default
        for (index, file) in source.files.enumerated() {
            progress(Progress(artifact: artifactID, file: file.path, fileIndex: index, fileCount: source.files.count))
            let target = ModelStore.destination(of: file, artifact: artifact, root: root)
            if let size = (try? fm.attributesOfItem(atPath: target.path))?[.size] as? Int,
               file.size == nil || file.size == size { continue }
            let url = host.appending(path: "\(source.repo)/resolve/\(source.revision ?? "main")/\(file.path)")
            var request = URLRequest(url: url)
            if let token, !token.isEmpty { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
            let (temp, response) = try await session.download(for: request)
            defer { try? fm.removeItem(at: temp) }
            guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
                throw DownloadError.http(file.path, (response as? HTTPURLResponse)?.statusCode ?? -1)
            }
            try Self.verify(temp, file: file)
            try store.prepareDirectory()
            try fm.createDirectory(at: target.deletingLastPathComponent(), withIntermediateDirectories: true)
            if fm.fileExists(atPath: target.path) { try fm.removeItem(at: target) }
            try fm.moveItem(at: temp, to: target)
        }
    }

    static func verify(_ url: URL, file: ModelConfig.SourceFile) throws {
        let size = (try FileManager.default.attributesOfItem(atPath: url.path)[.size] as? Int) ?? -1
        if let expected = file.size, expected != size { throw DownloadError.sizeMismatch(file.path, expected, size) }
        guard let expected = file.sha256 else { return }
        let actual = try sha256(of: url)
        guard actual == expected.lowercased() else { throw DownloadError.checksumMismatch(file.path) }
    }

    /// Streams the file, so a 1.7 GB model never sits in memory at once.
    public static func sha256(of url: URL) throws -> String {
        let handle = try FileHandle(forReadingFrom: url)
        defer { try? handle.close() }
        var hasher = SHA256()
        while true {
            // Each 8 MB chunk is released before the next is read (otherwise iOS keeps them all until return).
            let done: Bool = try autoreleasepool {
                guard let chunk = try handle.read(upToCount: 8 << 20), !chunk.isEmpty else { return true }
                hasher.update(data: chunk)
                return false
            }
            if done { break }
        }
        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }
}

public enum DownloadError: Error, Equatable, CustomStringConvertible {
    case http(String, Int)
    case sizeMismatch(String, Int, Int)
    case checksumMismatch(String)

    public var description: String {
        switch self {
        case .http(let f, let code): return "download of \(f) failed (HTTP \(code))"
        case .sizeMismatch(let f, let e, let g): return "\(f): expected \(e) bytes, got \(g)"
        case .checksumMismatch(let f): return "\(f): checksum does not match"
        }
    }
}
