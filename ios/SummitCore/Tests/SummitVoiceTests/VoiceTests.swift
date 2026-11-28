import Foundation
import SummitContract
import SummitGradium
import SummitInference
import SummitPhonon
import SummitVoice
import SummitWhisper
import Testing

enum VoicePaths {
    static let package = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent()
    static let models = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_MODELS_DIR"]
        ?? NSHomeDirectory() + "/summit-assets/models/summit")
    static let config = try! ModelConfig.load(from: package.appending(path: "Config/summit-models.json"))
    static let store = ModelStore(directory: models, config: config)
    static func present(_ id: String) -> Bool { (try? store.status(of: id)) == .present }
    static var whisper: URL { try! store.url(of: "whisper-base-coreml") }
    static var phonon: URL { try! store.url(of: "phonon-31m-en") }
    static let hasVoices = present("whisper-base-coreml") && present("phonon-31m-en")
    static let gradiumKey = ProcessInfo.processInfo.environment["GRADIUM_API_KEY"].map { !$0.isEmpty } ?? false

    static func save(_ text: String) throws {
        let dir = package.appending(path: ".build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try text.write(to: dir.appending(path: "voice.txt"), atomically: true, encoding: .utf8)
    }
}

/// Word overlap between what was said and what was heard (0...1).
func overlap(_ said: String, _ heard: String) -> Double {
    let a = Set(Transcript.normalise(said).split(separator: " ")), b = Set(Transcript.normalise(heard).split(separator: " "))
    return a.isEmpty ? 0 : Double(a.intersection(b).count) / Double(a.count)
}

// MARK: - Fallback rules (fakes, no models)

struct FakeVoice: TextToSpeech {
    enum Behaviour: Sendable { case ok, failBeforeAudio, silentFor(Duration), failAfterAudio }
    let name: String
    let behaviour: Behaviour
    let log: SpokenLog

    func speak(_ text: String, onAudio: @escaping @Sendable (AudioChunk) -> Void) async throws -> SpeechReport {
        switch behaviour {
        case .ok: break
        case .failBeforeAudio: throw VoiceError.engineFailed("\(name) down")
        case .silentFor(let d): try await Task.sleep(for: d)
        case .failAfterAudio:
            onAudio(AudioChunk(samples: [0, 0], sampleRate: 24_000))
            throw VoiceError.engineFailed("\(name) dropped")
        }
        log.add("\(name): \(text)")
        onAudio(AudioChunk(samples: [0, 0], sampleRate: 24_000))
        return SpeechReport(voice: name, audioSeconds: 0, timeToFirstAudioMilliseconds: 0, totalMilliseconds: 0)
    }
}

final class SpokenLog: @unchecked Sendable {
    private let lock = NSLock()
    private var items: [String] = []
    func add(_ s: String) { lock.lock(); items.append(s); lock.unlock() }
    var all: [String] { lock.lock(); defer { lock.unlock() }; return items }
}

@Suite struct FallbackRules {
    func speech(_ online: FakeVoice.Behaviour, online isOnline: Bool = true, log: SpokenLog) -> FallbackSpeech {
        FallbackSpeech(online: FakeVoice(name: "gradium", behaviour: online, log: log),
                       offline: FakeVoice(name: "phonon", behaviour: .ok, log: log),
                       connectivity: FixedConnectivity(online: isOnline), firstAudioTimeout: .milliseconds(200))
    }

    @Test func onlineWhenThereIsSignal() async throws {
        let log = SpokenLog()
        let r = try await speech(.ok, log: log).synthesize("fly to the hut").report
        #expect(r.voice == "gradium" && r.fallbackReason == nil)
        #expect(log.all == ["gradium: fly to the hut"])
    }

    @Test func offlineWithoutSignal() async throws {
        let log = SpokenLog()
        let r = try await speech(.ok, online: false, log: log).synthesize("x").report
        #expect(r.voice == "phonon" && r.fallbackReason == "offline")
    }

    @Test func onlineErrorFallsBack() async throws {
        let log = SpokenLog()
        let r = try await speech(.failBeforeAudio, log: log).synthesize("x").report
        #expect(r.voice == "phonon")
        #expect(r.fallbackReason?.contains("gradium") == true)
    }

    @Test func slowOnlineFallsBackInTime() async throws {
        let log = SpokenLog()
        let start = ContinuousClock.now
        let r = try await speech(.silentFor(.seconds(5)), log: log).synthesize("x").report
        #expect(r.voice == "phonon")
        #expect(ContinuousClock.now - start < .seconds(2))
        #expect(log.all == ["phonon: x"])
    }

    @Test func failureAfterAudioStartedIsNotRepeated() async throws {
        let log = SpokenLog()
        await #expect(throws: VoiceError.self) { _ = try await speech(.failAfterAudio, log: log).synthesize("x") }
        #expect(log.all.isEmpty)  // phonon did not speak the sentence again
    }

    @Test func afterAnOnlineFailureTheOfflineVoiceIsUsedAtOnce() async throws {
        let log = SpokenLog()
        let speech = speech(.failBeforeAudio, log: log)
        _ = try await speech.synthesize("one")
        let start = ContinuousClock.now
        let second = try await speech.synthesize("two").report
        #expect(second.voice == "phonon" && second.fallbackReason == "online voice failed recently")
        #expect(ContinuousClock.now - start < .milliseconds(100))
    }

    @Test func lateOnlineAudioIsDroppedNotMixedIn() async throws {
        // Online sends its first chunk after the deadline: nothing of it may reach the player.
        let log = SpokenLog()
        let heard = SpokenLog()
        let speech = FallbackSpeech(online: FakeVoice(name: "gradium", behaviour: .silentFor(.milliseconds(300)), log: log),
                                    offline: FakeVoice(name: "phonon", behaviour: .ok, log: log),
                                    connectivity: FixedConnectivity(online: true), firstAudioTimeout: .milliseconds(100))
        let r = try await speech.speak("x") { _ in heard.add("chunk") }
        try await Task.sleep(for: .milliseconds(400))
        #expect(r.voice == "phonon")
        #expect(heard.all.count == 1)  // only phonon's chunk
    }

    @Test func bannedWordsAreNeverSpoken() async throws {
        let log = SpokenLog()
        _ = try await speech(.ok, log: log).synthesize("this slope is safe")
        #expect(log.all.allSatisfy { Wording.violations(in: $0).isEmpty })
    }
}

@Suite struct AudioBasics {
    @Test func resampleKeepsDurationAndPitch() throws {
        let tone = (0..<24_000).map { Float(sin(2 * Double.pi * 440 * Double($0) / 24_000)) }
        let out = try AudioResampler.resample(AudioChunk(samples: tone, sampleRate: 24_000), to: 16_000)
        #expect(abs(out.samples.count - 16_000) < 64)
        let crossings = zip(out.samples, out.samples.dropFirst()).filter { $0 < 0 && $1 >= 0 }.count
        #expect(abs(crossings - 440) <= 3)
    }

    @Test func pcm16Decoding() {
        var d = Data()
        for v: Int16 in [0, 16_384, -32_768] { withUnsafeBytes(of: v.littleEndian) { d.append(contentsOf: $0) } }
        #expect(AudioResampler.floats(fromPCM16: d) == [0, 0.5, -1])
    }

    @Test func transcriptsLookLikeTheTrainingData() {
        #expect(Transcript.normalise(" Fly to the Hörnli hut, please!") == "fly to the hörnli hut please")
    }
}

// MARK: - Real models, offline

/// Phonon speaks each demo command, WhisperKit must hear it back: both voice models, fully offline.
@Suite(.serialized) struct OfflineRoundTrip {
    static let commands = [
        "Fly to the Hörnli hut.",
        "Show me the slopes steeper than thirty degrees.",
        "What's the avalanche danger at Zermatt?",
        "Emergency. My friend fell. He is conscious but his leg is broken. We are two people.",
    ]

    @Test(.enabled(if: VoicePaths.hasVoices))
    func phononToWhisper() async throws {
        let tts = PhononSpeech(folder: VoicePaths.phonon)
        let places = "Hörnli hut, Matterhorn, Zermatt, Gornergrat, Breithorn, Monte Rosa hut, Schwarzsee, Riffelsee."
        let stt = WhisperSpeechToText(folder: VoicePaths.whisper,
                                      settings: .init(language: "en", vocabulary: places))
        let loadMs = try await stt.load()
        var report = "voice round trip (Phonon -> WhisperKit base), whisper load \(loadMs) ms\n"
        var scores: [Double] = []
        for command in Self.commands {
            let (audio, spoken) = try await tts.synthesize(command)
            #expect(audio.sampleRate == 24_000)
            #expect(audio.seconds > 0.5)
            let heard = try await stt.transcribe(audio)
            let score = overlap(command, heard.text)
            scores.append(score)
            report += String(format: "  %.0f%%  said: %@\n       heard: %@\n       phonon %.1f s audio, first audio %d ms, total %d ms; whisper %d ms\n",
                             score * 100, command, heard.text, spoken.audioSeconds,
                             spoken.timeToFirstAudioMilliseconds, spoken.totalMilliseconds, heard.milliseconds)
        }
        // A one-word command under 1 s (WhisperKit skips the last second of every clip unless it is padded).
        let padded = try await tts.synthesize("Zermatt.").audio
        // Trim Phonon's leading and trailing silence so the clip is just the word.
        let loud = padded.samples.indices.filter { abs(padded.samples[$0]) > 0.02 }
        let short = AudioChunk(samples: Array(padded.samples[(loud.first ?? 0)...(loud.last ?? 0)]),
                               sampleRate: padded.sampleRate)
        let heardShort = try await stt.transcribe(short)
        report += String(format: "  short clip %.2f s (trimmed from %.2f s) -> %@\n", short.seconds, padded.seconds, heardShort.text)
        #expect(short.seconds < 1.0)
        #expect(heardShort.text.contains("zermatt"))
        await stt.unload()
        print(report)
        try VoicePaths.save(report)
        #expect(scores.allSatisfy { $0 >= 0.6 }, "\(report)")
    }
}

// MARK: - Gradium (online; only with GRADIUM_API_KEY)

@Suite(.serialized) struct GradiumOnline {
    @Test(.enabled(if: VoicePaths.gradiumKey))
    func speaksAndWhisperHearsIt() async throws {
        let gradium = try #require(GradiumSpeech.fromEnvironment())
        let (audio, report) = try await gradium.synthesize("Fly to the Hörnli hut.")
        let peak = audio.samples.map(abs).max() ?? 0
        let rms = (audio.samples.map { $0 * $0 }.reduce(0, +) / Float(max(1, audio.samples.count))).squareRoot()
        print("gradium: \(audio.seconds) s at \(audio.sampleRate) Hz, \(audio.samples.count) samples, peak \(peak), rms \(rms), first audio \(report.timeToFirstAudioMilliseconds) ms, total \(report.totalMilliseconds) ms")
        try WAV.write(audio, to: VoicePaths.package.appending(path: ".build/engine-reports/gradium.wav"))
        #expect(audio.seconds > 0.4)
        #expect(audio.sampleRate == 24_000)  // resampled from Gradium's 48 kHz, same as Phonon
        if VoicePaths.hasVoices {
            let stt = WhisperSpeechToText(folder: VoicePaths.whisper,
                                          settings: .init(language: "en", vocabulary: "Hörnli hut, Matterhorn, Zermatt."))
            let heard = try await stt.transcribe(audio)
            print("gradium -> whisper: \(heard.text)")
            #expect(overlap("fly to the hornli hut", heard.text) >= 0.6)
        }
    }

    /// A wrong key fails, and the fallback speaks with Phonon instead.
    @Test(.enabled(if: VoicePaths.present("phonon-31m-en")))
    func badKeyFallsBackToPhonon() async throws {
        let speech = FallbackSpeech(online: GradiumSpeech(apiKey: "not-a-real-key", messageTimeout: 5),
                                    offline: PhononSpeech(folder: VoicePaths.phonon),
                                    connectivity: FixedConnectivity(online: true), firstAudioTimeout: .seconds(4))
        let (audio, report) = try await speech.synthesize("Fly to the Hörnli hut.")
        print("bad key -> \(report.voice), reason: \(report.fallbackReason ?? "-")")
        #expect(report.voice == "phonon")
        #expect(report.fallbackReason != nil)
        #expect(audio.seconds > 0.5)
    }
}

enum WAV {
    /// 16-bit mono WAV, for listening to or inspecting test audio.
    static func write(_ audio: AudioChunk, to url: URL) throws {
        var d = Data()
        func u32(_ v: UInt32) { withUnsafeBytes(of: v.littleEndian) { d.append(contentsOf: $0) } }
        func u16(_ v: UInt16) { withUnsafeBytes(of: v.littleEndian) { d.append(contentsOf: $0) } }
        let n = UInt32(audio.samples.count * 2)
        d.append(contentsOf: Array("RIFF".utf8)); u32(36 + n); d.append(contentsOf: Array("WAVEfmt ".utf8))
        u32(16); u16(1); u16(1); u32(UInt32(audio.sampleRate)); u32(UInt32(audio.sampleRate * 2)); u16(2); u16(16)
        d.append(contentsOf: Array("data".utf8)); u32(n)
        for s in audio.samples { withUnsafeBytes(of: Int16(max(-1, min(1, s)) * 32767).littleEndian) { d.append(contentsOf: $0) } }
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try d.write(to: url)
    }
}

@Suite struct StreamingResample {
    @Test func chunkedOutputMatchesTheLengthOfTheWhole() throws {
        let rate = 48_000
        let tone = (0..<(rate * 2)).map { Float(sin(2 * Double.pi * 300 * Double($0) / Double(rate))) * 0.5 }
        let r = try StreamingResampler(from: rate, to: 24_000)
        var out: [Float] = []
        var i = 0
        while i < tone.count { let n = min(3_841, tone.count - i); out += try r.process(Array(tone[i..<(i + n)])); i += n }
        out += try r.finish()
        #expect(abs(out.count - 48_000) < 64)
    }
}

@Suite struct ResampleLengths {
    @Test(arguments: [24_000, 44_100, 48_000])
    func longAudioKeepsItsLength(_ rate: Int) throws {
        let seconds = 2.24
        let input = (0..<Int(seconds * Double(rate))).map { Float(sin(2 * Double.pi * 300 * Double($0) / Double(rate))) * 0.5 }
        let out = try AudioResampler.resample(AudioChunk(samples: input, sampleRate: rate), to: 16_000)
        print("\(rate) Hz -> \(out.samples.count) samples (expected \(Int(seconds * 16_000)))")
        #expect(abs(out.samples.count - Int(seconds * 16_000)) < 200)
    }
}

import AVFoundation

/// The saved Gradium take (.build/engine-reports/gradium.wav, written by the live test) through WhisperKit five
/// times: decoding must be stable, with the place-name prompt on.
@Suite(.serialized) struct SavedGradiumTake {
    static let file = VoicePaths.package.appending(path: ".build/engine-reports/gradium.wav")

    @Test(.enabled(if: VoicePaths.hasVoices && FileManager.default.fileExists(atPath: file.path)))
    func stableWithThePrompt() async throws {
        let f = try AVAudioFile(forReading: Self.file)
        let buffer = try #require(AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: AVAudioFrameCount(f.length)))
        try f.read(into: buffer)
        let audio = AudioChunk(samples: Array(UnsafeBufferPointer(start: buffer.floatChannelData![0], count: Int(buffer.frameLength))),
                               sampleRate: Int(f.processingFormat.sampleRate))
        let stt = WhisperSpeechToText(folder: VoicePaths.whisper,
                                      settings: .init(language: "en", vocabulary: "Hörnli hut, Matterhorn, Zermatt."))
        for i in 1...5 {
            let heard = try await stt.transcribe(audio)
            print("take \(i): \(heard.text)")
            #expect(overlap("fly to the hornli hut", heard.text) >= 0.6)
        }
        await stt.unload()
    }
}
