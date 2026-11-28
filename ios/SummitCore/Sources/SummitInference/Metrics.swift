import Foundation
#if canImport(Darwin)
import Darwin
#endif

/// Memory at one moment. `processFootprint` is what iOS counts against the app's memory limit (the same number
/// Xcode's memory gauge shows), so it is the one to watch on the iPhone.
public struct MemorySnapshot: Sendable, Equatable, Codable {
    /// Bytes the engine itself reports for model + context (llama.cpp: model + KV/state; MLX: active GPU memory).
    public let engineBytes: Int
    /// The engine's own peak since load, where it reports one (MLX), else equal to `engineBytes`.
    public let enginePeakBytes: Int
    /// The whole process (`phys_footprint`).
    public let processFootprint: Int
    /// The process's peak footprint so far.
    public let processPeakFootprint: Int

    public init(engineBytes: Int, enginePeakBytes: Int, processFootprint: Int, processPeakFootprint: Int) {
        self.engineBytes = engineBytes; self.enginePeakBytes = enginePeakBytes
        self.processFootprint = processFootprint; self.processPeakFootprint = processPeakFootprint
    }

    public static func process(engineBytes: Int = 0, enginePeakBytes: Int? = nil) -> MemorySnapshot {
        let probe = MemoryProbe.read()
        return MemorySnapshot(engineBytes: engineBytes, enginePeakBytes: enginePeakBytes ?? engineBytes,
                              processFootprint: probe.footprint, processPeakFootprint: probe.peak)
    }
}

/// Timing and memory for one generation.
public struct GenerationMetrics: Sendable, Equatable, Codable {
    public let engine: String
    public let promptTokens: Int
    public let generatedTokens: Int
    /// Time to read the prompt (prefill), then to write the answer (decode).
    public let prefillMilliseconds: Int
    public let decodeMilliseconds: Int
    public let memory: MemorySnapshot
    /// Prompt tokens taken from the cache instead of read again (the same role's long system prompt).
    public let reusedPromptTokens: Int

    public init(engine: String, promptTokens: Int, generatedTokens: Int, prefillMilliseconds: Int,
                decodeMilliseconds: Int, memory: MemorySnapshot, reusedPromptTokens: Int = 0) {
        self.engine = engine; self.promptTokens = promptTokens; self.generatedTokens = generatedTokens
        self.prefillMilliseconds = prefillMilliseconds; self.decodeMilliseconds = decodeMilliseconds
        self.memory = memory; self.reusedPromptTokens = reusedPromptTokens
    }

    public var totalMilliseconds: Int { prefillMilliseconds + decodeMilliseconds }

    public var decodeTokensPerSecond: Double {
        decodeMilliseconds > 0 ? Double(generatedTokens) * 1000 / Double(decodeMilliseconds) : 0
    }

    public var prefillTokensPerSecond: Double {
        prefillMilliseconds > 0 ? Double(promptTokens) * 1000 / Double(prefillMilliseconds) : 0
    }
}

public enum MemoryProbe {
    /// The process footprint and its peak, in bytes (0 where the platform has no such call).
    public static func read() -> (footprint: Int, peak: Int) {
        #if canImport(Darwin)
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let result = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        guard result == KERN_SUCCESS else { return (0, 0) }
        return (Int(info.phys_footprint), Int(info.ledger_phys_footprint_peak))
        #else
        return (0, 0)
        #endif
    }
}

/// Milliseconds since `start`.
public func millisecondsSince(_ start: ContinuousClock.Instant) -> Int {
    let d = ContinuousClock.now - start
    return Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
}
