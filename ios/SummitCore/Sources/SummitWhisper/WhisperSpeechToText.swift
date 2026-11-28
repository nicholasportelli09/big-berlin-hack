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
        await kit?.unloadModels()
        kit = nil
        promptTokens = nil
    }

    public func transcribe(_ audio: SummitVoice.AudioChunk) async throws -> Transcript {
        let start = ContinuousClock.now
        let kit = try await instance()
        let input = try AudioResampler.resample(audio, to: 16_000)
        guard input.samples.count >= 1_600 else { throw VoiceError.noSpeech }  // under 0.1 s
        let options = DecodingOptions(
            verbose: false, task: .transcribe, language: settings.language, temperature: 0,
            usePrefillPrompt: true, detectLanguage: settings.language == nil, skipSpecialTokens: true,
            withoutTimestamps: true, promptTokens: promptTokens, suppressBlank: true)
        let results = try await kit.transcribe(audioArray: input.samples, decodeOptions: options)
        let raw = results.map(\.text).joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines)
        let text = Transcript.normalise(raw)
        guard !text.isEmpty else { throw VoiceError.noSpeech }
        let d = ContinuousClock.now - start
        return Transcript(text: text, raw: raw, language: results.first?.language,
                          audioSeconds: audio.seconds,
                          milliseconds: Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000))
    }

    private func instance() async throws -> WhisperKit {
        if let kit { return kit }
        let model = folder.appending(path: "openai_whisper-base")
        let tokenizers = folder.appending(path: "tokenizers")
        for required in [model.appending(path: "AudioEncoder.mlmodelc"),
                         tokenizers.appending(path: "models/openai/whisper-base/tokenizer.json")]
        where !FileManager.default.fileExists(atPath: required.path) {
            throw VoiceError.modelMissing(required.path)
        }
        let config = WhisperKitConfig(modelFolder: model.path, tokenizerFolder: tokenizers, verbose: false,
                                      logLevel: .error, prewarm: false, load: true, download: false)
        let loaded = try await WhisperKit(config)
        if let vocabulary = settings.vocabulary, !vocabulary.isEmpty, let tokenizer = loaded.tokenizer {
            // Whisper's "initial prompt": earlier text the decoder conditions on, without special tokens.
            promptTokens = tokenizer.encode(text: " " + vocabulary.trimmingCharacters(in: .whitespaces))
                .filter { $0 < tokenizer.specialTokens.specialTokenBegin }
        }
        kit = loaded
        return loaded
    }
}
