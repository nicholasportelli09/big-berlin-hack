import AVFoundation
import Foundation

/// Sample-rate conversion with AVAudioConverter (the microphone gives 44.1 or 48 kHz, WhisperKit wants 16 kHz,
/// both voices produce 24 kHz).
public enum AudioResampler {
    public static func resample(_ audio: AudioChunk, to rate: Int) throws -> AudioChunk {
        guard audio.sampleRate != rate, !audio.samples.isEmpty else {
            return AudioChunk(samples: audio.samples, sampleRate: rate)
        }
        guard let inFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(audio.sampleRate),
                                           channels: 1, interleaved: false),
              let outFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(rate),
                                            channels: 1, interleaved: false),
              let converter = AVAudioConverter(from: inFormat, to: outFormat),
              let input = AVAudioPCMBuffer(pcmFormat: inFormat, frameCapacity: AVAudioFrameCount(audio.samples.count))
        else { throw VoiceError.engineFailed("could not set up resampling \(audio.sampleRate) -> \(rate) Hz") }
        input.frameLength = AVAudioFrameCount(audio.samples.count)
        audio.samples.withUnsafeBufferPointer { input.floatChannelData![0].update(from: $0.baseAddress!, count: $0.count) }

        let capacity = AVAudioFrameCount(Double(audio.samples.count) * Double(rate) / Double(audio.sampleRate)) + 1024
        guard let output = AVAudioPCMBuffer(pcmFormat: outFormat, frameCapacity: capacity) else {
            throw VoiceError.engineFailed("could not allocate the resampled buffer")
        }
        var consumed = false
        var error: NSError?
        let status = converter.convert(to: output, error: &error) { _, inputStatus in
            if consumed { inputStatus.pointee = .endOfStream; return nil }
            consumed = true
            inputStatus.pointee = .haveData
            return input
        }
        guard status != .error, error == nil else {
            throw VoiceError.engineFailed("resampling failed: \(error?.localizedDescription ?? "unknown")")
        }
        let samples = Array(UnsafeBufferPointer(start: output.floatChannelData![0], count: Int(output.frameLength)))
        return AudioChunk(samples: samples, sampleRate: rate)
    }

    /// 16-bit little-endian PCM bytes (Gradium's `pcm` output) to Float32 in [-1, 1].
    public static func floats(fromPCM16 data: Data) -> [Float] {
        let count = data.count / 2
        return data.withUnsafeBytes { raw in
            (0..<count).map { i in Float(Int16(littleEndian: raw.loadUnaligned(fromByteOffset: i * 2, as: Int16.self))) / 32768 }
        }
    }
}
