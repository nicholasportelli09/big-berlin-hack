import Foundation
import SummitVoice
import WhisperKit

/// Offline speech recognition with WhisperKit (Core ML, `openai_whisper-base`). Reads only local files: the model
/// folder and its tokenizer must be on the device (`summit-models import whisper-base-coreml <folder>`).
///
/// Folder layout (as in `~/summit-assets/ios/whisperkit`):
///
///     <folder>/openai_whisper-base/{AudioEncoder,MelSpectrogram,TextDecoder}.mlmodelc, config.json
///     <folder>/tokenizers/models/openai/whisper-base/tokenizer.json, ...
public actor WhisperSpeechToText: SpeechToText {
    public struct Settings: Sendable, Equatable {
        /// nil = detect the language (the app speaks English, German, French and Italian).
        public var language: String?
        /// Words to bias recognition towards: place names the base model mishears ("Hörnli", "Gornergrat").
        public var vocabulary: String?

        public init(language: String? = nil, vocabulary: String? = nil) {
            self.language = language
            self.vocabulary = vocabulary
        }
    }

    public let folder: URL
    public let settings: Settings
    private var kit: WhisperKit?
    private var promptTokens: [Int]?
    /// The one load in flight: concurrent first calls wait on it instead of each loading WhisperKit.
    private var loading: Task<Loaded, Error>?

    struct Loaded: @unchecked Sendable {
        let kit: WhisperKit
        let promptTokens: [Int]?
    }

    /// WhisperKit only decodes while more than its 1 s end clip (`windowClipTime`) is left, so a clip of 1 s or
    /// less ("fly to zermatt") came back empty. Shorter recordings are padded with silence to this length.
    static let minimumSamples = 24_000  // 1.5 s at 16 kHz

    public init(folder: URL, settings: Settings = Settings()) {
        self.folder = folder
        self.settings = settings
    }

    /// Loads the models (about 1 s after the first launch; Core ML compiles once per device). Optional: the first
    /// `transcribe` loads them too. Returns the load time in milliseconds.
    @discardableResult
    public func load() async throws -> Int {
        let start = ContinuousClock.now
        _ = try await instance()
        let d = ContinuousClock.now - start
        return Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
    }

    public func unload() async {
        loading?.cancel()
        loading = nil
        await kit?.unloadModels()
        kit = nil
        promptTokens = nil
    }

    public func transcribe(_ audio: SummitVoice.AudioChunk) async throws -> Transcript {
        let start = ContinuousClock.now
        let kit = try await instance()
        let input = try AudioResampler.resample(audio, to: 16_000)
        guard input.samples.count >= 1_600 else { throw VoiceError.noSpeech }  // under 0.1 s
        let samples = input.samples.count < Self.minimumSamples
            ? input.samples + [Float](repeating: 0, count: Self.minimumSamples - input.samples.count)
            : input.samples
        // WhisperKit's own defaults (as whisperkit-cli) except language, prompt and special tokens: with
        // suppressBlank or withoutTimestamps forced on, the place-name prompt made it stop after the first word
        // on Gradium's voice ("fly").
        let options = DecodingOptions(
            verbose: false, task: .transcribe, language: settings.language, temperature: 0,
            usePrefillPrompt: true, detectLanguage: settings.language == nil, skipSpecialTokens: true,
            promptTokens: promptTokens)
        // Push-to-talk: the user meant to speak, so an empty answer is retried once without the place-name
        // prompt, which can make Whisper base stop at once on some voices. (WhisperKit 1.1.1 does not compute a
        // no-speech probability, so a retry with the no-speech threshold off would change nothing.)
        var unprompted = options
        unprompted.promptTokens = nil
        var results: [TranscriptionResult] = []
        for attempt in promptTokens == nil ? [options] : [options, unprompted] {
            results = try await kit.transcribe(audioArray: samples, decodeOptions: attempt)
            if !Self.text(of: results).isEmpty { break }
        }
        let raw = Self.text(of: results)
        let text = Transcript.normalise(raw)
        guard !text.isEmpty else { throw VoiceError.noSpeech }
        let d = ContinuousClock.now - start
        return Transcript(text: text, raw: raw, language: results.first?.language,
                          audioSeconds: audio.seconds,
                          milliseconds: Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000))
    }

    static func text(of results: [TranscriptionResult]) -> String {
        results.map(\.text).joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private func instance() async throws -> WhisperKit {
        if let kit { return kit }
        let task: Task<Loaded, Error>
        if let loading {
            task = loading
        } else {
            let folder = folder, vocabulary = settings.vocabulary
            task = Task { try await Self.load(folder: folder, vocabulary: vocabulary) }
            loading = task
        }
        do {
            let loaded = try await task.value
            if loading == task {  // still current: no unload() happened meanwhile
                kit = loaded.kit
                promptTokens = loaded.promptTokens
                loading = nil
            }
            return loaded.kit
        } catch {
            if loading == task { loading = nil }  // a later call retries
            throw error
        }
    }

    private static func load(folder: URL, vocabulary: String?) async throws -> Loaded {
        let model = folder.appending(path: "openai_whisper-base")
        let tokenizers = folder.appending(path: "tokenizers")
        for required in [model.appending(path: "AudioEncoder.mlmodelc"),
                         tokenizers.appending(path: "models/openai/whisper-base/tokenizer.json")]
        where !FileManager.default.fileExists(atPath: required.path) {
            throw VoiceError.modelMissing(required.path)
        }
        let config = WhisperKitConfig(modelFolder: model.path, tokenizerFolder: tokenizers, verbose: false,
                                      logLevel: .error, prewarm: false, load: true, download: false)
        let kit = try await WhisperKit(config)
        var prompt: [Int]?
        if let vocabulary, !vocabulary.isEmpty, let tokenizer = kit.tokenizer {
            // Whisper's "initial prompt": earlier text the decoder conditions on, without special tokens.
            prompt = tokenizer.encode(text: " " + vocabulary.trimmingCharacters(in: .whitespaces))
                .filter { $0 < tokenizer.specialTokens.specialTokenBegin }
        }
        return Loaded(kit: kit, promptTokens: prompt)
    }
}
