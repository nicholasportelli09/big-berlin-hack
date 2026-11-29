// Reads answers aloud with the backend's voice only: Gradium with signal, Phonon offline (SummitCore). Never Apple's
// voice: without the backend (the Simulator preview, or no SummitAssets) the answer is shown and not spoken.

import Foundation

/// A voice that speaks a sentence and calls back when it has been played (the backend's Gradium / Phonon).
protocol VoiceOut: AnyObject {
    func say(_ text: String, onFinish: @escaping () -> Void)
    func stop()
}

final class Speaker {
    var onFinish: (() -> Void)?
    /// The backend's voice; nil: nothing is spoken (the text is on screen).
    var voice: VoiceOut?

    func say(_ text: String) {
        stop()
        guard let voice else {
            DispatchQueue.main.async { [weak self] in self?.onFinish?() }
            return
        }
        voice.say(text) { [weak self] in self?.onFinish?() }
    }

    func stop() {
        voice?.stop()
    }
}
