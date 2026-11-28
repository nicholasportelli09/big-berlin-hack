@preconcurrency import AVFoundation
@preconcurrency import Speech
import Observation

@MainActor @Observable
final class VoiceInput {
    enum State: Equatable { case idle, starting, listening, finishing }

    private(set) var state = State.idle
    private(set) var transcript = ""
    private(set) var error: String?

    @ObservationIgnored private let audio = AVAudioEngine()
    @ObservationIgnored private var task: SFSpeechRecognitionTask?
    @ObservationIgnored private var request: SFSpeechAudioBufferRecognitionRequest?
    @ObservationIgnored private var recognizer: SFSpeechRecognizer?
    @ObservationIgnored private var runID: UUID?
    @ObservationIgnored private var hasTap = false
    @ObservationIgnored private var completed = false

    func begin() async {
        guard state == .idle else { return }
        let run = UUID()
        runID = run
        state = .starting
        error = nil
        transcript = ""
        completed = false
        do {
            guard let recognizer = SFSpeechRecognizer(locale: Self.recognitionLocale),
                  recognizer.supportsOnDeviceRecognition else { throw VoiceFailure.offlineUnavailable }
            let permission = await withCheckedContinuation { continuation in
                SFSpeechRecognizer.requestAuthorization { continuation.resume(returning: $0) }
            }
            guard runID == run else { return }
            guard permission == .authorized else { throw VoiceFailure.permission }
            let microphone = await AVAudioApplication.requestRecordPermission()
            guard runID == run else { return }
            guard microphone else { throw VoiceFailure.permission }
            guard recognizer.isAvailable else { throw VoiceFailure.offlineUnavailable }
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.record, mode: .measurement)
            try session.setActive(true)

            let request = SFSpeechAudioBufferRecognitionRequest()
            request.requiresOnDeviceRecognition = true
            request.shouldReportPartialResults = true
            let input = audio.inputNode
            let format = input.outputFormat(forBus: 0)
            guard format.channelCount > 0, format.sampleRate > 0 else { throw VoiceFailure.microphone }
            input.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in request.append(buffer) }
            hasTap = true
            self.request = request
            self.recognizer = recognizer
            task = recognizer.recognitionTask(with: request) { [weak self] result, error in
                let words = result?.bestTranscription.formattedString
                let final = result?.isFinal == true
                let failed = error != nil
                Task { @MainActor in
                    guard let self, self.runID == run else { return }
                    if let words { self.transcript = words }
                    if final || failed {
                        self.completed = true
                        if self.state == .listening {
                            self.stopAudio()
                            if failed, self.transcript.isEmpty {
                                self.error = VoiceFailure.recognition.localizedDescription
                                self.cancel()
                            }
                        }
                    }
                }
            }
            audio.prepare()
            try audio.start()
            state = .listening
        } catch {
            cancel()
            self.error = AppCopy.approved((error as? VoiceFailure)?.localizedDescription) ?? VoiceFailure.microphone.localizedDescription
        }
    }

    func finish() async -> String? {
        if state == .starting {
            cancel()
            return nil
        }
        guard state == .listening else { return nil }
        state = .finishing
        let run = runID
        stopAudio()
        request?.endAudio()
        for _ in 0..<12 {
            if completed { break }
            try? await Task.sleep(for: .milliseconds(75))
            if runID != run { return nil }
        }
        let result = transcript.trimmingCharacters(in: .whitespacesAndNewlines)
        cancel()
        guard !result.isEmpty else {
            error = "No speech captured. Try again or type a command."
            return nil
        }
        return result
    }

    func cancel() {
        runID = nil
        stopAudio()
        task?.cancel()
        task = nil
        recognizer = nil
        request = nil
        state = .idle
    }

    private func stopAudio() {
        if audio.isRunning { audio.stop() }
        if hasTap {
            audio.inputNode.removeTap(onBus: 0)
            hasTap = false
        }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    private static var recognitionLocale: Locale {
        let locale = Locale.current
        return ["en", "de", "fr", "it"].contains(locale.language.languageCode?.identifier ?? "") ? locale : Locale(identifier: "en_US")
    }
}

private enum VoiceFailure: LocalizedError {
    case permission, offlineUnavailable, microphone, recognition

    var errorDescription: String? {
        switch self {
        case .permission: "Allow microphone and speech access in Settings, or type a command."
        case .offlineUnavailable: "Offline speech is unavailable for this language. Type a command."
        case .microphone: "The microphone could not start. Type a command."
        case .recognition: "Speech could not be recognised. Try again or type a command."
        }
    }
}
