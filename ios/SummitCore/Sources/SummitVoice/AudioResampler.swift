import AVFoundation
import Foundation

/// Sample-rate conversion with AVAudioConverter (the microphone gives 44.1 or 48 kHz, WhisperKit wants 16 kHz).
/// Both voices deliver 24 kHz to the app (Phonon natively, Gradium resampled from 48 kHz), so one player plays both.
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

/// Resamples a stream chunk by chunk with one AVAudioConverter, keeping its filter state between chunks (no clicks
/// at chunk edges). Call `finish()` once at the end for the last samples the filter still holds.
public final class StreamingResampler: @unchecked Sendable {
    public let inputRate: Int
    public let outputRate: Int
    private let converter: AVAudioConverter
    private let inFormat: AVAudioFormat
    private let outFormat: AVAudioFormat
    private let lock = NSLock()

    public init(from inputRate: Int, to outputRate: Int) throws {
        guard let inFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(inputRate),
                                           channels: 1, interleaved: false),
              let outFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(outputRate),
                                            channels: 1, interleaved: false),
              let converter = AVAudioConverter(from: inFormat, to: outFormat)
        else { throw VoiceError.engineFailed("could not set up resampling \(inputRate) -> \(outputRate) Hz") }
        self.inputRate = inputRate; self.outputRate = outputRate
        self.inFormat = inFormat; self.outFormat = outFormat; self.converter = converter
    }

    public func process(_ samples: [Float]) throws -> [Float] {
        lock.lock(); defer { lock.unlock() }
        return try run(samples, end: false)
    }

    public func finish() throws -> [Float] {
        lock.lock(); defer { lock.unlock() }
        return try run([], end: true)
    }

    private func run(_ samples: [Float], end: Bool) throws -> [Float] {
        var pending: AVAudioPCMBuffer?
        if !samples.isEmpty {
            guard let b = AVAudioPCMBuffer(pcmFormat: inFormat, frameCapacity: AVAudioFrameCount(samples.count)) else {
                throw VoiceError.engineFailed("could not allocate the audio buffer")
            }
            b.frameLength = AVAudioFrameCount(samples.count)
            samples.withUnsafeBufferPointer { b.floatChannelData![0].update(from: $0.baseAddress!, count: $0.count) }
            pending = b
        }
        let ratio = Double(outputRate) / Double(inputRate)
        let capacity = AVAudioFrameCount(Double(max(samples.count, 1)) * ratio) + 2048
        var out: [Float] = []
        while true {
            guard let buffer = AVAudioPCMBuffer(pcmFormat: outFormat, frameCapacity: capacity) else {
                throw VoiceError.engineFailed("could not allocate the resampled buffer")
            }
            var error: NSError?
            let status = converter.convert(to: buffer, error: &error) { _, inputStatus in
                if let p = pending {
                    pending = nil
                    inputStatus.pointee = .haveData
                    return p
                }
                inputStatus.pointee = end ? .endOfStream : .noDataNow
                return nil
            }
            if status == .error || error != nil {
                throw VoiceError.engineFailed("resampling failed: \(error?.localizedDescription ?? "unknown")")
            }
            out += UnsafeBufferPointer(start: buffer.floatChannelData![0], count: Int(buffer.frameLength))
            // .haveData = the output buffer filled and more may follow; anything else = this call is done.
            if status != .haveData || buffer.frameLength == 0 { break }
        }
        return out
    }
}
