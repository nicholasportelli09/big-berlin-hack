import Foundation
import SummitContract

// Agent 2 builds the real ones: WhisperKit (`openai_whisper-base`, Core ML) or Kroko for speech in;
// Gradium Phonon (`~/summit-assets/ios/Models`, PhononCore) offline and the Gradium API online for speech out.

/// Speech in. Samples are 16 kHz mono Float32, as WhisperKit takes them.
public protocol SpeechToText: Sendable {
    func transcribe(_ samples: [Float]) async throws -> String
}

/// Speech out. Returns when the sentence has been spoken (or queued, if the engine queues).
public protocol TextToSpeech: Sendable {
    func speak(_ text: String) async throws
    func stop() async
}

public enum VoiceError: Error, Equatable {
    case notImplemented(String)
    case noSpeech
    case engineFailed(String)
}

/// Online voice when there is signal, offline voice otherwise, and the offline one if the online one fails.
public struct FallbackSpeech: TextToSpeech {
    public let online: TextToSpeech
    public let offline: TextToSpeech
    public let connectivity: Connectivity

    public init(online: TextToSpeech, offline: TextToSpeech, connectivity: Connectivity) {
        self.online = online; self.offline = offline; self.connectivity = connectivity
    }

    public func speak(_ text: String) async throws {
        let checked = Wording.check(text)
        if await connectivity.isOnline() {
            do { return try await online.speak(checked) } catch { /* fall through to offline */ }
        }
        try await offline.speak(checked)
    }

    public func stop() async {
        await online.stop()
        await offline.stop()
    }
}

/// Placeholder until Agent 2 lands WhisperKit / Kroko.
public struct UnavailableSpeechToText: SpeechToText {
    public init() {}
    public func transcribe(_ samples: [Float]) async throws -> String {
        throw VoiceError.notImplemented("speech recognition")
    }
}

/// Collects what would be spoken. For tests and for running without audio.
public actor RecordingSpeech: TextToSpeech {
    public private(set) var spoken: [String] = []
    public init() {}
    public func speak(_ text: String) async throws { spoken.append(text) }
    public func stop() async {}
}
