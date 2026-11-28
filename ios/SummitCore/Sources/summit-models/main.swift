import Foundation
import SummitInference
import SummitContract
import SummitPartners
import SummitTools

// summit-models: manage the on-device model files from the Mac.
//
//   swift run summit-models status                      which artifacts are present, per engine
//   swift run summit-models download llama.cpp|mlx      everything that engine needs (base, vision, projector)
//   swift run summit-models download <artifact-id>      one artifact
//   swift run summit-models import <artifact-id> <path> a trained adapter or model from Aristé
//   swift run summit-models sha256 <file>
//   swift run summit-models bundle llama.cpp|mlx --out <dir>   build <dir>/SummitAssets for the iPhone app
//   swift run summit-models secrets --env <.env.local> --out <dir>/SummitAssets   API keys into the app
//   swift run summit-models bulletin --out <dir>/SummitAssets   today's SLF avalanche bulletin into the app
//   swift run summit-models check-keys --env <.env.local> | --out <dir>/SummitAssets   do the keys work? (names only)
//   swift run summit-models research --env <.env.local> --out <dir>/SummitAssets  pre-trip Tavily briefing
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
        if ["--models", "--config", "--out", "--env", "--repo", "--research"].contains(a) { skip = true; continue }
        out.append(a)
    }
    return out
}()

let environment = ProcessInfo.processInfo.environment
let modelsDirectory = URL(fileURLWithPath: option("--models") ?? environment["SUMMIT_MODELS_DIR"]
    ?? NSHomeDirectory() + "/summit-assets/models/summit")
let configURL = URL(fileURLWithPath: option("--config") ?? "Config/summit-models.json")

/// The repo root: the first folder upwards from here with shared/tools.json.
func findRepoRoot() -> String {
    var url = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
    while url.path != "/" {
        if FileManager.default.fileExists(atPath: url.appending(path: "shared/tools.json").path) { return url.path }
        url = url.deletingLastPathComponent()
    }
    return FileManager.default.currentDirectoryPath
}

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
    case "bundle":
        guard positional.count >= 2, let engine = EngineKind(rawValue: positional[1]), let out = option("--out") else {
            fail("bundle llama.cpp|mlx --out <dir>")
        }
        let repo = URL(fileURLWithPath: option("--repo") ?? findRepoRoot())
        let manifest = try AppAssets.build(engine: engine, store: store, repoRoot: repo,
                                           into: URL(fileURLWithPath: out))
        print("\(out)/\(AppAssets.folderName): \(manifest.engine.rawValue), \(manifest.bytes / 1_048_576) MB")
        print("  packed: \(manifest.artifacts.joined(separator: ", "))")
        if !manifest.skippedAdapters.isEmpty {
            print("  not trained yet (base model runs): \(manifest.skippedAdapters.joined(separator: ", "))")
        }
        print("  next: summit-models secrets --env <repo>/.env.local --out \(out)/\(AppAssets.folderName)")
    case "secrets":
        guard let env = option("--env"), let out = option("--out") else { fail("secrets --env <file> --out <SummitAssets>") }
        let folder = URL(fileURLWithPath: out)
        guard FileManager.default.fileExists(atPath: folder.appending(path: AppAssets.manifestName).path) else {
            fail("\(out) is not a SummitAssets folder (run bundle first)")
        }
        let text = try String(contentsOf: URL(fileURLWithPath: env), encoding: .utf8)
        let secrets = SummitSecrets.from(variables: SummitSecrets.parseEnvFile(text))
        try secrets.write(to: folder.appending(path: AppAssets.secretsName))
        // Names only, never values.
        print("wrote \(AppAssets.secretsName) with: \(secrets.presentNames.isEmpty ? "no keys" : secrets.presentNames.joined(separator: ", "))")
    case "research":
        guard let out = option("--out") else { fail("research --env <file> --out <SummitAssets>") }
        var key = environment["TAVILY_API_KEY"] ?? ""
        if let env = option("--env") {
            let vars = SummitSecrets.parseEnvFile(try String(contentsOf: URL(fileURLWithPath: env), encoding: .utf8))
            key = vars["TAVILY_API_KEY"] ?? key
        }
        guard !key.isEmpty else { fail("no TAVILY_API_KEY (in --env file or the environment)") }
        let folder = URL(fileURLWithPath: out)
        let config = try TripResearchConfig.load(from: URL(fileURLWithPath: option("--research")
            ?? "Config/trip-research.json"))
        let file = folder.appending(path: AppAssets.briefingPath)
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        let briefing = try await TripBriefingBuilder(searcher: TavilyClient(apiKey: key), config: config)
            .refresh(saveTo: file, connectivity: FixedConnectivity(online: true))
        print("wrote \(file.path): \(briefing.items.count) topics, \(briefing.items.reduce(0) { $0 + $1.notes.count }) snippets")
        for item in briefing.items { print("  \(item.title): \(item.notes.count) sources") }
        for e in briefing.errors { print("  failed \(e.id): \(e.message)") }
    case "bulletin":
        guard let out = option("--out") else { fail("bulletin --out <SummitAssets>") }
        let folder = URL(fileURLWithPath: out)
        guard FileManager.default.fileExists(atPath: folder.appending(path: AppAssets.manifestName).path) else {
            fail("\(out) is not a SummitAssets folder (run bundle first)")
        }
        // Into the app's own copy only: the repo's slf_*.json are the tests' fixture and stay as they are.
        let resources = SummitResources(root: folder, bulletinCache: folder.appending(path: "terrain/public/data"))
        guard let refresher = BulletinRefresher(resources: resources, connectivity: FixedConnectivity(online: true)) else {
            fail("no bulletin folder")
        }
        switch await refresher.refreshIfDue() {
        case .updated(let date): print("new bulletin, published \(date.formatted(.iso8601))")
        case .notDue(let next): print("already current, next update \(next?.formatted(.iso8601) ?? "unknown")")
        case .unchanged: print("the SLF has nothing newer yet")
        case let other: fail("bulletin not refreshed: \(other)")
        }
    case "check-keys":
        let secrets: SummitSecrets
        if let env = option("--env") {
            let text = try String(contentsOf: URL(fileURLWithPath: env), encoding: .utf8)
            secrets = SummitSecrets.from(variables: SummitSecrets.parseEnvFile(text))
        } else if let out = option("--out") {
            secrets = SummitSecrets.load(bundledFile: URL(fileURLWithPath: out).appending(path: AppAssets.secretsName),
                                         environment: [:])
        } else {
            fail("check-keys --env <file> | --out <SummitAssets>")
        }
        let check = KeyCheck()
        let results = [("TAVILY_API_KEY", await check.tavily(secrets.tavilyAPIKey)),
                       ("GRADIUM_API_KEY", await check.gradium(secrets.gradiumAPIKey)),
                       ("VONAGE_API_KEY + VONAGE_API_SECRET",
                        await check.vonage(key: secrets.vonageAPIKey, secret: secrets.vonageAPISecret))]
        for (name, status) in results {
            switch status {
            case .works(let detail): print("works       \(name)  \(detail)")
            case .missing: print("MISSING     \(name)")
            case .rejected: print("REJECTED    \(name)  (wrong, revoked or expired)")
            case .unreachable(let why): print("UNREACHABLE \(name)  \(why)")
            }
        }
        if results.contains(where: { $0.1.isProblem }) { exit(1) }
    case "sha256":
        guard positional.count >= 2 else { fail("sha256 <file>") }
        print(try ModelDownloader.sha256(of: URL(fileURLWithPath: positional[1])))
    default:
        print("usage: summit-models status | download <engine|artifact> | import <artifact> <path> | sha256 <file>"
              + " | bundle <engine> --out <dir> | secrets --env <file> --out <SummitAssets> | bulletin --out <SummitAssets>"
              + " | research --env <file> --out <SummitAssets>")
    }
} catch {
    fail("\(error)")
}
