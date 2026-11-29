// Reads answers aloud: the backend's voice (Gradium with signal, Phonon offline) when SummitCore is in the app,
// Apple's system voice in the scripted build.

import AVFoundation

/// A voice that speaks a sentence and calls back when it has been played (the backend's Phonon / Gradium).
protocol VoiceOut: AnyObject {
    func say(_ text: String, onFinish: @escaping () -> Void)
    func stop()
}

final class Speaker: NSObject, AVSpeechSynthesizerDelegate {
    private let synth = AVSpeechSynthesizer()
    var onFinish: (() -> Void)?
    /// The on-device voice when the backend is in the app; Apple's voice otherwise.
    var voice: VoiceOut?

    override init() {
        super.init()
        synth.delegate = self
    }

    func say(_ text: String) {
        stop()
        if let voice {
            voice.say(text) { [weak self] in self?.onFinish?() }
            return
        }
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(language: "en-GB")
        utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.96
        synth.speak(utterance)
    }

    func stop() {
        voice?.stop()
        if synth.isSpeaking { synth.stopSpeaking(at: .immediate) }
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        DispatchQueue.main.async { [weak self] in self?.onFinish?() }
    }
}
