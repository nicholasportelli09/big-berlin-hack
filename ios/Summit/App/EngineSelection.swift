import CoreGraphics
import Foundation

#if canImport(SummitEngine)
import SummitEngine
#endif

/// Picks the engine once at launch.
///
/// With the SummitEngine package linked (`xcodegen generate --spec project-engine.yml`, device builds only), the
/// first model list found wins:
/// 1. `Documents/Models/model-stacks.json` (copied with `Scripts/iphone.sh models <folder>`),
/// 2. `Documents/SummitBenchmark/benchmark.json` (its `stacks`; the engine lane's benchmark leaves its models
///    there, in this same app container),
/// 3. `Models/model-stacks.json` in the bundle (`SUMMIT_MODEL_DIR` at build time).
/// Otherwise, or with the launch argument `-summit-scripted`, the scripted `DemoEngine` answers.
struct EngineSelection: Sendable {
    let engine: any AppEngine
    let summary: String
    var simulated: Bool { engine is DemoEngine }

    static let current = select()

    private static func select() -> EngineSelection {
        #if canImport(SummitEngine)
        if !ProcessInfo.processInfo.arguments.contains("-summit-scripted") {
            let documents = URL.documentsDirectory
            let candidates: [(folder: URL, file: String, wrapped: Bool)] = [
                (documents.appendingPathComponent("Models", isDirectory: true), "model-stacks.json", false),
                (documents.appendingPathComponent("SummitBenchmark", isDirectory: true), "benchmark.json", true),
                (Bundle.main.bundleURL.appendingPathComponent("Models", isDirectory: true), "model-stacks.json", false)
            ]
            for candidate in candidates {
                let manifest = candidate.folder.appendingPathComponent(candidate.file)
                guard FileManager.default.fileExists(atPath: manifest.path) else { continue }
                let place = candidate.folder.lastPathComponent
                do {
                    let data = try Data(contentsOf: manifest)
                    let stacks = candidate.wrapped
                        ? try JSONDecoder().decode(StackList.self, from: data).stacks
                        : try JSONDecoder().decode([SummitModelStack].self, from: data)
                    let engine = EngineAdapter(engine: try OnDeviceEngine(modelDirectory: candidate.folder, stacks: stacks))
                    return EngineSelection(engine: engine, summary: "On-device models (\(place))")
                } catch {
                    return EngineSelection(engine: ConfigurationErrorEngine(),
                                           summary: "The model files in \(place) could not be opened")
                }
            }
        }
        #endif
        return EngineSelection(engine: DemoEngine(), summary: "Scripted demo engine")
    }
}

#if canImport(SummitEngine)
private struct StackList: Decodable { let stacks: [SummitModelStack] }
#endif

/// Stands in when a model list exists but cannot be used, so every request says so instead of pretending.
private struct ConfigurationErrorEngine: AppEngine {
    func load() async throws { throw ModelError.modelConfiguration }
    func handle(transcript: String) async throws -> EngineTurn { throw ModelError.modelConfiguration }
    func assessHazard(image: CGImage) async throws -> HazardAssessment { throw ModelError.modelConfiguration }
}
