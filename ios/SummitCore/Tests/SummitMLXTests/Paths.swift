import Foundation
import SummitContract
import SummitInference

/// Where the repo, the config and the model files are for real-model tests.
enum Paths {
    /// ios/SummitCore/Tests/<target>/Paths.swift -> repo root.
    static let repo = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
    static let package = repo.appending(path: "ios/SummitCore")
    static let resources = SummitResources(root: repo)
    static let models = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_MODELS_DIR"]
        ?? NSHomeDirectory() + "/summit-assets/models/summit")
    static let config = try! ModelConfig.load(from: package.appending(path: "Config/summit-models.json"))
    static let store = ModelStore(directory: models, config: config)

    static func present(_ artifact: String) -> Bool { (try? store.status(of: artifact)) == .present }
    static func exists(_ relative: String) -> Bool {
        FileManager.default.fileExists(atPath: models.appending(path: relative).path)
    }
    static func fixture(_ name: String) -> URL {
        package.appending(path: "Tests/SummitCoreTests/Fixtures/\(name)")
    }

    /// Keeps each engine's latest report next to the build (`.build/engine-reports/<engine>.txt`).
    static func save(_ text: String, as engine: String) throws {
        let dir = package.appending(path: ".build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try text.write(to: dir.appending(path: "\(engine).txt"), atomically: true, encoding: .utf8)
    }
}
