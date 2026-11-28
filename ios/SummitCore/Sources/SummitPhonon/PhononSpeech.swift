import Foundation
import PhononTTS
import SummitVoice

/// Offline voice with Gradium Phonon (31M, Core ML, the transformer on the Neural Engine). Streams 80 ms chunks of
/// 24 kHz audio as they are generated. Load once and keep the instance (a few hundred ms; the very first load
/// after install compiles the Core ML models, about 10 s on an iPhone 16 Pro).
///
/// `folder` is an exported Phonon Core ML bundle (`bundle.json`, `*.mlpackage`, `voices/`), e.g.
/// `~/summit-assets/ios/Models`, imported with `summit-models import phonon-31m-en <folder>`. It must be writable
/// (Core ML compiles next to the models): on the phone use the models folder in Application Support, or
/// `PhononModels.install(bundled:)` for a folder inside the app bundle.
public actor PhononSpeech: TextToSpeech {
    public nonisolated let name = "phonon"
    public let folder: URL
    public let language: Language
    public let voice: String?
    private var phonon: Phonon?
    /// The one load in flight: concurrent first calls share it (two loads would compile the models twice in the
    /// same folder).
    private var loading: Task<Phonon, Error>?

    /// - Parameters:
    ///   - language: text normalisation; English for the English model and voices.
    ///   - voice: one of the bundle's voices (`voices/<name>.safetensors`); nil = the bundle's default.
    public init(folder: URL, language: Language = .english, voice: String? = nil) {
        self.folder = folder
        self.language = language
        self.voice = voice
    }

    /// Copies a Phonon export shipped read-only in the app (`SummitAssets/models/...`) to a writable folder once,
    /// because Core ML compiles next to the models. A local copy, no download; does nothing when that export is
    /// already installed there. Returns the folder to pass to `init(folder:)`.
    public static func install(bundled source: URL, to destination: URL) throws -> URL {
        struct Built: Decodable { let built: Int }
        func built(_ dir: URL) -> Int? {
            (try? Data(contentsOf: dir.appending(path: "bundle.json")))
                .flatMap { try? JSONDecoder().decode(Built.self, from: $0) }?.built
        }
        guard let wanted = built(source) else { throw VoiceError.modelMissing(source.appending(path: "bundle.json").path) }
        let fm = FileManager.default
        if built(destination) == wanted, PhononModels.isInstalled(at: destination) { return destination }
        try? fm.removeItem(at: destination)
        try fm.createDirectory(at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
        try fm.copyItem(at: source, to: destination)
        // A copy keeps the bundle's read-only permissions; Core ML must write its compiled models in here.
        try makeWritable(destination)
        var url = destination
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try url.setResourceValues(values)
        return destination
    }

    static func makeWritable(_ root: URL) throws {
        let fm = FileManager.default
        func fix(_ path: String) throws {
            let mode = ((try fm.attributesOfItem(atPath: path))[.posixPermissions] as? Int) ?? 0o644
            try fm.setAttributes([.posixPermissions: mode | 0o200], ofItemAtPath: path)
        }
        try fix(root.path)
        for case let sub as String in fm.enumerator(atPath: root.path) ?? NSEnumerator() {
            try fix(root.appending(path: sub).path)
        }
    }

    /// The voices in the bundle.
    public func voices() async throws -> [String] { try await instance().voices }

    @discardableResult
    public func load() async throws -> Bool {
        _ = try await instance()
        return true
    }

    public func unload() {
        phonon = nil
        loading = nil
    }

    public func speak(_ text: String, onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        let start = ContinuousClock.now
        let tts = try await instance()
        let stats = try await tts.speak(text) { samples in
            onAudio(AudioChunk(samples: samples, sampleRate: Int(Phonon.sampleRate)))
        }
        let total = ContinuousClock.now - start
        return SpeechReport(voice: name, audioSeconds: stats.audioSeconds,
                            timeToFirstAudioMilliseconds: Self.ms(stats.timeToFirstAudio),
                            totalMilliseconds: Self.ms(total))
    }

    private func instance() async throws -> Phonon {
        if let phonon { return phonon }
        let task: Task<Phonon, Error>
        if let loading {
            task = loading
        } else {
            let bundle = folder.appending(path: "bundle.json")
            guard FileManager.default.fileExists(atPath: bundle.path) else { throw VoiceError.modelMissing(bundle.path) }
            let folder = folder, language = language, voice = voice
            // Unstructured on purpose: a cancelled first caller must not cancel the load the others wait for.
            task = Task {
                do {
                    let loaded = try await Phonon.load(models: folder, language: language)
                    if let voice, voice != loaded.voice {
                        guard loaded.voices.contains(voice) else { throw VoiceError.modelMissing("voice \(voice)") }
                        try await loaded.setVoice(voice)
                    }
                    return loaded
                } catch let error as PhononError {
                    throw VoiceError.engineFailed("Phonon: \(error.description)")
                }
            }
            loading = task
        }
        do {
            let loaded = try await task.value
            if loading == task { phonon = loaded; loading = nil }  // an unload() during the load wins
            return loaded
        } catch {
            if loading == task { loading = nil }  // the next call retries
            throw error
        }
    }

    static func ms(_ d: Duration) -> Int {
        Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
    }
}
