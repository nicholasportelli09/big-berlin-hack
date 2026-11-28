import Foundation
import SummitInference

// summit-models: manage the on-device model files from the Mac.
//
//   swift run summit-models status                      which artifacts are present, per engine
//   swift run summit-models download llama.cpp|mlx      everything that engine needs (base, vision, projector)
//   swift run summit-models download <artifact-id>      one artifact
//   swift run summit-models import <artifact-id> <path> a trained adapter or model from Aristé
//   swift run summit-models sha256 <file>
//
// Options: --models <dir> (default $SUMMIT_MODELS_DIR or ~/summit-assets/models/summit),
//          --config <file> (default Config/summit-models.json). HF_TOKEN is used for private repos.

let arguments = Array(CommandLine.arguments.dropFirst())

func option(_ name: String) -> String? {
    guard let i = arguments.firstIndex(of: name), i + 1 < arguments.count else { return nil }
    return arguments[i + 1]
}

let positional: [String] = {
    var out: [String] = []
    var skip = false
    for a in arguments {
        if skip { skip = false; continue }
        if a == "--models" || a == "--config" { skip = true; continue }
        out.append(a)
    }
    return out
}()

let environment = ProcessInfo.processInfo.environment
let modelsDirectory = URL(fileURLWithPath: option("--models") ?? environment["SUMMIT_MODELS_DIR"]
    ?? NSHomeDirectory() + "/summit-assets/models/summit")
let configURL = URL(fileURLWithPath: option("--config") ?? "Config/summit-models.json")

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data("error: \(message)\n".utf8))
    exit(1)
}

func status(_ store: ModelStore) throws {
    print("models: \(store.directory.path)")
    for engine in EngineKind.allCases {
        let r = try store.offlineReadiness(for: engine)
        let selected = store.config.selectedEngine() == engine ? "  (selected)" : ""
        print("\n\(engine.rawValue)\(selected): \(r.ready ? "ready offline" : "missing \(r.missing.joined(separator: ", "))")")
        for id in try store.config.artifactIDs(for: engine) {
            print("  \(String(describing: try store.status(of: id)).padding(toLength: 22, withPad: " ", startingAt: 0)) \(id)")
        }
        let trained = r.adapters.filter(\.value).keys.sorted()
        print("  trained adapters present: \(trained.isEmpty ? "none (base model runs every role)" : trained.joined(separator: ", "))")
    }
}

do {
    let config = try ModelConfig.load(from: configURL)
    try config.validate()
    let store = ModelStore(directory: modelsDirectory, config: config)
    switch positional.first {
    case "status", nil:
        try status(store)
    case "download":
        guard positional.count >= 2 else { fail("download llama.cpp|mlx|<artifact-id>") }
        let downloader = ModelDownloader(store: store, token: environment["HF_TOKEN"])
        let report: @Sendable (ModelDownloader.Progress) -> Void = {
            print("  \($0.artifact): \($0.file) (\($0.fileIndex + 1)/\($0.fileCount))")
        }
        let target = positional[1]
        if let engine = EngineKind(rawValue: target) {
            try await downloader.downloadAll(for: engine, progress: report)
        } else {
            try await downloader.download(target, progress: report)
        }
        try status(store)
    case "import":
        guard positional.count >= 3 else { fail("import <artifact-id> <path>") }
        try store.importArtifact(positional[1], from: URL(fileURLWithPath: positional[2]))
        print("imported \(positional[1]) -> \(try store.url(of: positional[1]).path)")
    case "sha256":
        guard positional.count >= 2 else { fail("sha256 <file>") }
        print(try ModelDownloader.sha256(of: URL(fileURLWithPath: positional[1])))
    default:
        print("usage: summit-models status | download <engine|artifact> | import <artifact> <path> | sha256 <file>")
    }
} catch {
    fail("\(error)")
}
