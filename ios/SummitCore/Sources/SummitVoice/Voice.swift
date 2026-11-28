import Foundation
import SummitContract

// The voice interfaces. Implementations: SummitWhisper (WhisperKit, offline speech in), SummitPhonon (Gradium
// Phonon, offline speech out), SummitGradium (Gradium API, online speech out). `FallbackSpeech` picks online or
// offline speech per sentence. The app plays the audio (e.g. with PhononPlayer) and records the microphone.

// MARK: - Audio

/// Mono Float32 samples in [-1, 1] at `sampleRate` Hz.
public struct AudioChunk: Sendable, Equatable {
    public let samples: [Float]
    public let sampleRate: Int

    public init(samples: [Float], sampleRate: Int) {
        self.samples = samples
        self.sampleRate = sampleRate
    }

    public var seconds: Double { Double(samples.count) / Double(sampleRate) }
}

// MARK: - Speech in

public struct Transcript: Sendable, Equatable {
    /// Lowercased, trimmed, as the router's training data looks (speech-recognition style).
    public let text: String
    /// The text as the recogniser wrote it.
    public let raw: String
    /// Detected or forced language code ("en", "de", "fr", "it").
    public let language: String?
    public let audioSeconds: Double
    public let milliseconds: Int

    public init(text: String, raw: String, language: String?, audioSeconds: Double, milliseconds: Int) {
        self.text = text; self.raw = raw; self.language = language
        self.audioSeconds = audioSeconds; self.milliseconds = milliseconds
    }

    /// Lowercase, no punctuation except apostrophes and hyphens, single spaces: the transcript shape the router
    /// and specialists were trained on ("lowercase, little punctuation").
    public static func normalise(_ raw: String) -> String {
        let kept = raw.lowercased().unicodeScalars.map { c -> Character in
            CharacterSet.letters.contains(c) || CharacterSet.decimalDigits.contains(c) || c == "'" || c == "-"
                ? Character(c) : " "
        }
        return String(kept).split(separator: " ").joined(separator: " ")
    }
}

/// Speech in. Takes any sample rate; implementations resample as they need (WhisperKit wants 16 kHz).
public protocol SpeechToText: Sendable {
    func transcribe(_ audio: AudioChunk) async throws -> Transcript
}

// MARK: - Speech out

public struct SpeechReport: Sendable, Equatable {
    /// "phonon" or "gradium".
    public let voice: String
    public let audioSeconds: Double
    public let timeToFirstAudioMilliseconds: Int
    public let totalMilliseconds: Int
    /// Why the online voice was not used, when it was not.
    public let fallbackReason: String?

    public init(voice: String, audioSeconds: Double, timeToFirstAudioMilliseconds: Int, totalMilliseconds: Int,
                fallbackReason: String? = nil) {
        self.voice = voice; self.audioSeconds = audioSeconds
        self.timeToFirstAudioMilliseconds = timeToFirstAudioMilliseconds
        self.totalMilliseconds = totalMilliseconds; self.fallbackReason = fallbackReason
    }
}

/// Speech out, streamed: `onAudio` gets chunks as they are generated (play them as they come), the call returns
/// when the sentence is complete. Cancelling the calling task stops it.
public protocol TextToSpeech: Sendable {
    var name: String { get }
    func speak(_ text: String, onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport
}

extension TextToSpeech {
    /// The whole sentence at once (tests, saving to a file).
    public func synthesize(_ text: String) async throws -> (audio: AudioChunk, report: SpeechReport) {
        let collector = ChunkCollector()
        let report = try await speak(text) { collector.add($0) }
        return (collector.joined(), report)
    }
}

final class ChunkCollector: @unchecked Sendable {
    private let lock = NSLock()
    private var chunks: [AudioChunk] = []
    func add(_ c: AudioChunk) { lock.lock(); chunks.append(c); lock.unlock() }
    func joined() -> AudioChunk {
        lock.lock(); defer { lock.unlock() }
        return AudioChunk(samples: chunks.flatMap(\.samples), sampleRate: chunks.first?.sampleRate ?? 24_000)
    }
}

public enum VoiceError: Error, Equatable, CustomStringConvertible {
    case notImplemented(String)
    case noSpeech
    case modelMissing(String)
    case engineFailed(String)
    case offline
    case missingKey
    case timedOut(String)

    public var description: String {
        switch self {
        case .notImplemented(let w): return "not implemented yet: \(w)"
        case .noSpeech: return "no speech in the recording"
        case .modelMissing(let m): return "voice model missing: \(m)"
        case .engineFailed(let m): return m
        case .offline: return "no network"
        case .missingKey: return "no API key"
        case .timedOut(let w): return "timed out: \(w)"
        }
    }
}

// MARK: - Online with offline fallback

/// Online voice when there is signal, offline voice otherwise. Online is abandoned for this sentence, and the
/// offline voice speaks it whole, when it fails or sends no audio within `firstAudioTimeout`. If the online voice
/// fails after audio has started, the error is thrown (the app must not repeat half a sentence twice).
/// Every sentence passes the wording rule (`Wording.check`) first.
public struct FallbackSpeech: TextToSpeech {
    public let online: TextToSpeech
    public let offline: TextToSpeech
    public let connectivity: Connectivity
    public let firstAudioTimeout: Duration
    public var name: String { "\(online.name) / \(offline.name)" }

    public init(online: TextToSpeech, offline: TextToSpeech, connectivity: Connectivity,
                firstAudioTimeout: Duration = .milliseconds(1500)) {
        self.online = online; self.offline = offline
        self.connectivity = connectivity; self.firstAudioTimeout = firstAudioTimeout
    }

    public func speak(_ text: String, onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        let checked = Wording.check(text)
        guard await connectivity.isOnline() else {
            return try await offlineSpeak(checked, reason: "offline", onAudio: onAudio)
        }
        let started = StartedFlag()
        do {
            return try await withFirstAudioDeadline(started: started) {
                try await online.speak(checked) { chunk in started.set(); onAudio(chunk) }
            }
        } catch is CancellationError {
            throw CancellationError()
        } catch {
            if started.value { throw error }
            return try await offlineSpeak(checked, reason: "\(online.name): \(error)", onAudio: onAudio)
        }
    }

    private func offlineSpeak(_ text: String, reason: String,
                              onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        let r = try await offline.speak(text, onAudio: onAudio)
        return SpeechReport(voice: r.voice, audioSeconds: r.audioSeconds,
                            timeToFirstAudioMilliseconds: r.timeToFirstAudioMilliseconds,
                            totalMilliseconds: r.totalMilliseconds, fallbackReason: reason)
    }

    /// Runs `work`; if no audio has started after `firstAudioTimeout`, cancels it and throws `timedOut`.
    private func withFirstAudioDeadline(started: StartedFlag,
                                        _ work: @escaping @Sendable () async throws -> SpeechReport)
        async throws -> SpeechReport {
        try await withThrowingTaskGroup(of: SpeechReport?.self) { group in
            group.addTask { try await work() }
            group.addTask {
                try await Task.sleep(for: firstAudioTimeout)
                if !started.value { throw VoiceError.timedOut("first audio") }
                return nil  // audio started in time: let the speech finish
            }
            while let next = try await group.next() {
                if let report = next { group.cancelAll(); return report }
            }
            throw VoiceError.engineFailed("online voice ended without a report")
        }
    }
}

final class StartedFlag: @unchecked Sendable {
    private let lock = NSLock()
    private var started = false
    func set() { lock.lock(); started = true; lock.unlock() }
    var value: Bool { lock.lock(); defer { lock.unlock() }; return started }
}

// MARK: - Placeholders and test doubles

/// Stands in until a speech recogniser is configured.
public struct UnavailableSpeechToText: SpeechToText {
    public init() {}
    public func transcribe(_ audio: AudioChunk) async throws -> Transcript {
        throw VoiceError.notImplemented("speech recognition")
    }
}

/// Records what would be spoken, with silent audio. For tests and running without sound.
public actor RecordingSpeech: TextToSpeech {
    public nonisolated let name = "recording"
    public private(set) var spoken: [String] = []
    public init() {}
    public func speak(_ text: String, onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        spoken.append(text)
        onAudio(AudioChunk(samples: [Float](repeating: 0, count: 2400), sampleRate: 24_000))
        return SpeechReport(voice: name, audioSeconds: 0.1, timeToFirstAudioMilliseconds: 0, totalMilliseconds: 0)
    }
}
