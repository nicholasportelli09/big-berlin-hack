import Foundation
import SummitContract
import SummitGradium
import SummitInference
import SummitPhonon
import SummitTools
import SummitVoice
import SummitWhisper

/// Everything the app needs, from the `SummitAssets` folder shipped inside it. Nothing is downloaded:
///
///     let summit = try SummitApp.fromBundle()
///     let models = try summit.makeModels()                    // the shipped engine (llama.cpp by default)
///     let ears = try summit.makeSpeechToText()                // WhisperKit, read from the app bundle
///     let voice = try summit.makeSpeech(connectivity: net)    // Gradium online (bundled key), Phonon offline
///
/// Model files are read straight from the read-only app bundle, except Phonon, which is copied once into
/// Application Support on first launch (Core ML compiles next to it; about 10 s on an iPhone 16 Pro, then 0.6 s).
/// Files imported later into the writable folder win over the bundled ones.
public struct SummitApp: Sendable {
    public let assets: URL
    public let resources: SummitResources
    public let config: ModelConfig
    public let store: ModelStore
    public let secrets: SummitSecrets
    public let writableModels: URL

    /// From the app bundle. `writableModels` defaults to `Application Support/SummitModels`.
    public static func fromBundle(_ bundle: Bundle = .main, writableModels: URL? = nil,
                                  environment: [String: String] = ProcessInfo.processInfo.environment) throws -> SummitApp {
        guard let assets = AppAssets.locate(in: bundle) else {
            throw StoreError.missing("\(AppAssets.folderName) folder in the app bundle (add it as a folder reference)")
        }
        return try fromFolder(assets, writableModels: writableModels, environment: environment)
    }

    /// From any `SummitAssets` folder (the Mac, tests).
    public static func fromFolder(_ assets: URL, writableModels: URL? = nil,
                                  environment: [String: String] = ProcessInfo.processInfo.environment) throws -> SummitApp {
        let config = try ModelConfig.load(from: assets.appending(path: "Config/summit-models.json"))
        try config.validate()
        let writable = writableModels
            ?? URL.applicationSupportDirectory.appending(path: "SummitModels", directoryHint: .isDirectory)
        let store = ModelStore(directory: writable, bundledDirectory: assets.appending(path: "models"), config: config)
        let bulletins = writable.deletingLastPathComponent().appending(path: "SummitBulletins", directoryHint: .isDirectory)
        let resources = SummitResources(root: assets, bulletinCache: bulletins)
        // The map page reads bulletins from this folder too, so both show the same one from the first launch.
        // Not fatal: without it the backend reads the shipped copy.
        _ = try? BulletinRefresher.installShippedBulletin(resources: resources)
        return SummitApp(assets: assets, resources: resources,
                         config: config, store: store,
                         secrets: SummitSecrets.load(bundledFile: assets.appending(path: AppAssets.secretsName),
                                                     environment: environment),
                         writableModels: writable)
    }

    /// Engine and models, from the shipped config (or `SUMMIT_ENGINE`).
    public func makeModels(engine: EngineKind? = nil,
                           environment: [String: String] = ProcessInfo.processInfo.environment) throws -> ModelManager {
        try config.validate()
        let kind = engine ?? config.selectedEngine(environment: environment)
        // A config that swaps the describer in for photos reloads the text model around each one: keep the saved
        // prefixes across that reload.
        let swap = (try? config.models(for: kind).vision?.swapWithText) == true
        return ModelManager(engineKind: kind, config: config, store: store,
                            makeEngine: { SummitEngines.makeEngine(kind, keepSnapshotsOnUnload: swap) })
    }

    /// WhisperKit, primed with the region's place names from `places.json`.
    public func makeSpeechToText(language: String? = "en") throws -> WhisperSpeechToText {
        guard let id = config.voice?.speechToText, let folder = try store.location(of: id) else {
            throw StoreError.missing(config.voice?.speechToText ?? "speech_to_text")
        }
        return WhisperSpeechToText(folder: folder, settings: .init(language: language, vocabulary: placeNames()))
    }

    /// Phonon, installed from the app bundle into the writable folder on first use (a copy, no download).
    public func makeOfflineSpeech() throws -> PhononSpeech {
        guard let id = config.voice?.textToSpeech, let folder = try store.location(of: id) else {
            throw StoreError.missing(config.voice?.textToSpeech ?? "text_to_speech")
        }
        guard try store.isBundled(id) else { return PhononSpeech(folder: folder) }
        let installed = try PhononSpeech.install(bundled: folder,
                                                 to: writableModels.appending(path: try config.artifact(id).path))
        return PhononSpeech(folder: installed)
    }

    /// Gradium online (when a key shipped) with Phonon as the offline fallback; Phonon alone without a key.
    public func makeSpeech(connectivity: Connectivity) throws -> TextToSpeech {
        let offline = try makeOfflineSpeech()
        guard let key = secrets.gradiumAPIKey, !key.isEmpty else { return offline }
        return FallbackSpeech(online: GradiumSpeech(apiKey: key, voiceID: secrets.gradiumVoiceID), offline: offline,
                              connectivity: connectivity)
    }

    /// The turn logic the app's `CommandPipeline` calls: router -> specialists -> local tools, on the shipped models.
    /// Pass the app's one shared `CoreLocationProvider` (GPS + compass).
    public func makePipeline(models: ModelManager, location: LocationProvider) throws -> SummitPipeline {
        try SummitPipeline(models: models, resources: resources, location: location, briefing: { tripBriefing() })
    }

    /// Keeps the SLF bulletin current by itself while the app is open (see `BulletinAutoRefresh`). Refreshed
    /// bulletins go to `Application Support/SummitBulletins`; the pipeline and the map page read them from there.
    public func makeBulletinAutoRefresh(connectivity: Connectivity = NetworkPathConnectivity()) -> BulletinAutoRefresh? {
        BulletinRefresher(resources: resources, connectivity: connectivity).map { BulletinAutoRefresh(refresher: $0) }
    }

    /// "Matterhorn, Hörnli hut, Zermatt, ..." from `terrain/public/data/places.json`, for WhisperKit's prompt.
    func placeNames() -> String? {
        struct Place: Decodable { let name: String }
        guard let data = try? Data(contentsOf: resources.terrainData.appending(path: "places.json")),
              let places = try? JSONDecoder().decode([Place].self, from: data), !places.isEmpty else { return nil }
        return places.map(\.name).joined(separator: ", ") + "."
    }
}
