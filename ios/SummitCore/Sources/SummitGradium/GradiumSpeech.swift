import Foundation
import SummitContract
import SummitVoice

/// Online voice with the Gradium API (`wss://api.gradium.ai/api/speech/tts`), streaming 16-bit PCM over a
/// WebSocket. The server sends 48 kHz; chunks are delivered at 24 kHz like Phonon's. Same protocol as Gradium's own Python client (`gradium` 0.6.5):
///
///     -> {"type": "setup", "model_name": ..., "output_format": "pcm", "voice_id"?: ...}
///     <- {"type": "ready", "sample_rate": ..., "request_id": ...}
///     -> {"type": "text", "text": ...}     -> {"type": "end_of_stream"}
///     <- {"type": "audio", "audio": <base64 PCM16>} ...   <- {"type": "end_of_stream"} (or the socket closes)
///     <- {"type": "error", "message": ...} on failure
///
/// The API key is passed in by the app (Keychain, or `GRADIUM_API_KEY` on the Mac); it is never stored in the repo.
/// Use it through `FallbackSpeech`, so the offline Phonon voice speaks when there is no signal.
public struct GradiumSpeech: TextToSpeech {
    public let name = "gradium"
    public let apiKey: String
    public let voiceID: String?
    public let model: String
    public let endpoint: URL
    /// Longest silence allowed between server messages before giving up.
    public let messageTimeout: TimeInterval
    let session: URLSession

    public init(apiKey: String, voiceID: String? = nil, model: String = "default",
                endpoint: URL = URL(string: "wss://api.gradium.ai/api/speech/tts")!,
                messageTimeout: TimeInterval = 8, session: URLSession = .shared) {
        self.apiKey = apiKey; self.voiceID = voiceID; self.model = model
        self.endpoint = endpoint; self.messageTimeout = messageTimeout; self.session = session
    }

    /// From the environment (`GRADIUM_API_KEY`, optional `GRADIUM_VOICE_ID`); nil when no key is set.
    public static func fromEnvironment(_ env: [String: String] = ProcessInfo.processInfo.environment) -> GradiumSpeech? {
        guard let key = env["GRADIUM_API_KEY"]?.trimmingCharacters(in: .whitespacesAndNewlines), !key.isEmpty else {
            return nil
        }
        return GradiumSpeech(apiKey: key, voiceID: env["GRADIUM_VOICE_ID"].flatMap { $0.isEmpty ? nil : $0 })
    }

    /// The rate every chunk is delivered at, the same as Phonon's, so the app plays both voices the same way.
    public static let outputRate = 24_000

    public func speak(_ text: String, onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        guard !apiKey.isEmpty else { throw VoiceError.missingKey }
        let start = ContinuousClock.now
        var request = URLRequest(url: endpoint, timeoutInterval: messageTimeout)
        request.setValue(apiKey, forHTTPHeaderField: "x-api-key")
        request.setValue(WebIdentity.userAgent, forHTTPHeaderField: "User-Agent")
        let socket = session.webSocketTask(with: request)
        socket.resume()
        defer { socket.cancel(with: .normalClosure, reason: nil) }

        do {
            return try await withTaskCancellationHandler {
                try await run(text, on: socket, start: start, onAudio: onAudio)
            } onCancel: {
                socket.cancel(with: .goingAway, reason: nil)
            }
        } catch {
            // A cancel by the caller surfaces from the socket as a network error; report it as a cancel, so the
            // fallback does not speak the sentence offline after the user stopped it.
            if Task.isCancelled { throw CancellationError() }
            throw error
        }
    }

    private func run(_ text: String, on socket: URLSessionWebSocketTask, start: ContinuousClock.Instant,
                     onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        var setup: [String: Any] = ["type": "setup", "model_name": model, "output_format": "pcm"]
        if let voiceID { setup["voice_id"] = voiceID }
        try await send(setup, on: socket)
        let ready = try await receive(on: socket)
        guard ready["type"] as? String == "ready" else { throw Self.failure(ready, expected: "ready") }
        let rate = (ready["sample_rate"] as? Int) ?? 48_000
        let resampler = rate == Self.outputRate ? nil : try StreamingResampler(from: rate, to: Self.outputRate)
        try await send(["type": "text", "text": text], on: socket)
        try await send(["type": "end_of_stream"], on: socket)

        var seconds = 0.0
        var firstAudio: Int?
        var leftover = Data()  // a PCM16 sample split across two messages
        func deliver(_ samples: [Float]) {
            guard !samples.isEmpty else { return }
            let chunk = AudioChunk(samples: samples, sampleRate: Self.outputRate)
            if firstAudio == nil { firstAudio = Self.ms(since: start) }
            seconds += chunk.seconds
            onAudio(chunk)
        }
        streaming: while true {
            let message: [String: Any]
            do {
                message = try await receive(on: socket)
            } catch where seconds > 0 && socket.closeCode == .normalClosure {
                break streaming  // the server closes the socket after the last audio
            }
            switch message["type"] as? String {
            case "audio":
                guard let b64 = message["audio"] as? String, let pcm = Data(base64Encoded: b64) else { continue }
                var bytes = leftover + pcm
                leftover = bytes.count % 2 == 1 ? Data([bytes.removeLast()]) : Data()
                let samples = AudioResampler.floats(fromPCM16: bytes)
                deliver(try resampler?.process(samples) ?? samples)
            case "end_of_stream":
                break streaming
            case "error":
                throw Self.failure(message, expected: "audio")
            default:
                continue  // "text" timings, "log"
            }
        }
        if let resampler { deliver(try resampler.finish()) }
        // No audio at all is a failure, so the fallback speaks the sentence offline instead of staying silent.
        guard seconds > 0 else { throw VoiceError.engineFailed("Gradium returned no audio") }
        return SpeechReport(voice: name, audioSeconds: seconds,
                            timeToFirstAudioMilliseconds: firstAudio ?? Self.ms(since: start),
                            totalMilliseconds: Self.ms(since: start))
    }

    private func send(_ object: [String: Any], on socket: URLSessionWebSocketTask) async throws {
        let data = try JSONSerialization.data(withJSONObject: object)
        try await socket.send(.string(String(decoding: data, as: UTF8.self)))
    }

    /// One server message, or `timedOut` after `messageTimeout`. The timeout closes the socket, which is what
    /// actually ends a pending `receive()` (cancelling the task alone does not).
    private func receive(on socket: URLSessionWebSocketTask) async throws -> [String: Any] {
        let timeout = messageTimeout
        let fired = TimeoutFlag()
        let message: URLSessionWebSocketTask.Message
        do {
            message = try await withThrowingTaskGroup(of: URLSessionWebSocketTask.Message?.self) { group in
                group.addTask { try await socket.receive() }
                group.addTask {
                    try await Task.sleep(for: .seconds(timeout))
                    fired.set()
                    socket.cancel(with: .goingAway, reason: nil)
                    return nil
                }
                defer { group.cancelAll() }
                while let next = try await group.next() {
                    if let m = next { return m }
                }
                throw VoiceError.timedOut("Gradium sent nothing for \(Int(timeout)) s")
            }
        } catch {
            if fired.value { throw VoiceError.timedOut("Gradium sent nothing for \(Int(timeout)) s") }
            throw error
        }
        let data: Data
        switch message {
        case .string(let s): data = Data(s.utf8)
        case .data(let d): data = d
        @unknown default: throw VoiceError.engineFailed("Gradium: unknown message")
        }
        guard let object = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            throw VoiceError.engineFailed("Gradium: message is not a JSON object")
        }
        return object
    }

    static func failure(_ message: [String: Any], expected: String) -> VoiceError {
        let detail = (message["message"] as? String) ?? (message["error"] as? String) ?? "\(message["type"] ?? "?")"
        let lower = detail.lowercased()
        if lower.contains("api key") || lower.contains("unauthor") || lower.contains("401") { return .missingKey }
        return .engineFailed("Gradium: expected \(expected), got \(detail)")
    }

    static func ms(since start: ContinuousClock.Instant) -> Int {
        let d = ContinuousClock.now - start
        return Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
    }
}

final class TimeoutFlag: @unchecked Sendable {
    private let lock = NSLock()
    private var fired = false
    func set() { lock.lock(); fired = true; lock.unlock() }
    var value: Bool { lock.lock(); defer { lock.unlock() }; return fired }
}
