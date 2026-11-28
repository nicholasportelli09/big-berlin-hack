import CoreGraphics
import Darwin
import Dispatch
import Foundation
import ImageIO

public struct ModelFileMeasurement: Codable, Sendable {
    public let path: String
    public let roles: [String]
    public let bytes: UInt64
}

public struct SummitBenchmarkReport: Encodable, Sendable {
    public struct Stage: Encodable, Sendable {
        public let role: String
        public let modelSource: String
        public let loadMs: Double
        public let firstTokenMs: Double?
        public let generatedTokens: Int
        public let decodeMs: Double
        public var tokensPerSecond: Double? {
            decodeMs > 0 ? Double(generatedTokens - 1) * 1000 / decodeMs : nil
        }

        public func encode(to encoder: any Encoder) throws {
            var container = encoder.container(keyedBy: CodingKeys.self)
            try container.encode(role, forKey: .role)
            try container.encode(modelSource, forKey: .modelSource)
            try container.encode(loadMs, forKey: .loadMs)
            try container.encode(firstTokenMs, forKey: .firstTokenMs)
            try container.encode(generatedTokens, forKey: .generatedTokens)
            try container.encode(decodeMs, forKey: .decodeMs)
            try container.encode(tokensPerSecond, forKey: .tokensPerSecond)
        }

        enum CodingKeys: String, CodingKey {
            case role, modelSource, loadMs, firstTokenMs, generatedTokens, decodeMs, tokensPerSecond
        }
    }

    public struct Request: Encodable, Sendable {
        public let id: String
        public let kind: String
        public let loadMs: Double
        public let modelBytes: UInt64
        public let firstTokenMs: Double?
        public let tokensPerSecond: Double?
        public let generatedTokens: Int
        public let latencyMs: Double
        public let peakPhysFootprintBytes: UInt64?
        public let stages: [Stage]
        public let labels: [String]?
        public let calls: [ToolCall]?
        public let text: String?
        public let hazard: HazardAssessment?
        public let error: String?
    }

    public struct Total: Encodable, Sendable {
        public let loadMs: Double
        public let onDemandLoadMs: Double
        public let modelBytes: UInt64
        public let firstTokenMs: Double?
        public let medianRequestFirstTokenMs: Double?
        public let tokensPerSecond: Double?
        public let generatedTokens: Int
        public let latencyMs: Double
        public let peakPhysFootprintBytes: UInt64?
        public let processLifetimePeakPhysFootprintBytes: UInt64?
        public let failedRequests: Int
    }

    public let kind = "summit_on_device_benchmark"
    public let label: String
    public let at: Date
    public let machine: String
    public let os: String
    public let runtime: String
    public let mode: String
    public let projectorPreloaded: Bool
    public let allConfiguredModelsLoadedTogether: Bool
    public let modelFiles: [ModelFileMeasurement]
    public let total: Total
    public let requests: [Request]

    public func jsonLine() throws -> Data {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.keyEncodingStrategy = .convertToSnakeCase
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        var line = try encoder.encode(self)
        line.append(10)
        return line
    }

    public func writeJSONL(to url: URL) throws {
        try jsonLine().write(to: url, options: .atomic)
    }
}

public enum SummitBenchmarkInput: Sendable {
    case transcript(id: String, text: String)
    case photo(id: String, image: CGImage)
    case photoFile(id: String, url: URL)
}

public enum SummitBenchmark {
    /// Run a file-based benchmark without a network connection. Files are relative to the suite
    /// directory. benchmark.json names the model stacks, benchmark cases and optional vision prompt.
    public static func runSuite(in directory: URL) async throws -> SummitBenchmarkReport {
        struct Case: Decodable {
            let id: String
            let transcript: String?
            let image: String?
        }
        struct Suite: Decodable {
            let label: String
            let stacks: [SummitModelStack]
            let cases: [Case]
            let preloadVision: Bool?
            let visionInterpreterPromptFile: String?
        }
        let suite = try JSONDecoder().decode(Suite.self, from: Data(
            contentsOf: directory.appendingPathComponent("benchmark.json")
        ))
        let prompt = try suite.visionInterpreterPromptFile.map {
            try String(contentsOf: suiteFile($0, in: directory), encoding: .utf8)
        }
        let inputs: [SummitBenchmarkInput] = try suite.cases.map { item in
            switch (item.transcript, item.image) {
            case (.some(let text), nil):
                return .transcript(id: item.id, text: text)
            case (nil, .some(let name)):
                return .photoFile(id: item.id, url: try suiteFile(name, in: directory))
            default:
                throw SummitEngineError.invalidConfiguration("benchmark case \(item.id) requires one input")
            }
        }
        let engine = try OnDeviceEngine(modelDirectory: directory, stacks: suite.stacks, visionInterpreterPrompt: prompt)
        return try await engine.benchmark(label: suite.label, inputs: inputs, preloadVision: suite.preloadVision ?? true)
    }

    static func image(at url: URL) throws -> CGImage {
        guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                  kCGImageSourceCreateThumbnailFromImageAlways: true,
                  kCGImageSourceCreateThumbnailWithTransform: true,
                  kCGImageSourceThumbnailMaxPixelSize: 1024
              ] as CFDictionary)
        else {
            throw SummitEngineError.invalidConfiguration("could not decode benchmark photo \(url.lastPathComponent)")
        }
        return image
    }

    private static func suiteFile(_ name: String, in directory: URL) throws -> URL {
        guard !name.isEmpty, !name.hasPrefix("/"), !name.contains("\u{0}"), !name.split(separator: "/").contains("..") else {
            throw SummitEngineError.invalidConfiguration("benchmark asset paths must be relative")
        }
        return directory.appendingPathComponent(name)
    }
}

enum BenchmarkMetrics {
    static func tokensPerSecond(_ stages: [SummitBenchmarkReport.Stage]) -> Double? {
        let ms = stages.reduce(0) { $0 + $1.decodeMs }
        let tokens = stages.reduce(0) { $0 + max(0, $1.generatedTokens - 1) }
        return ms > 0 ? Double(tokens) * 1000 / ms : nil
    }

    static func median(_ values: [Double]) -> Double? {
        let sorted = values.sorted()
        guard !sorted.isEmpty else { return nil }
        return (sorted[(sorted.count - 1) / 2] + sorted[sorted.count / 2]) / 2
    }

    static var machine: String {
        var value = utsname()
        guard uname(&value) == 0 else { return "unknown" }
        return withUnsafeBytes(of: &value.machine) { bytes in
            String(decoding: bytes.prefix { $0 != 0 }, as: UTF8.self)
        }
    }
}

final class FootprintSampler: Sendable {
    private final class Peak: @unchecked Sendable {
        private let lock = NSLock()
        private var maximum: UInt64?
        func sample() -> UInt64? {
            let current = FootprintSampler.vmInfo()?.phys_footprint
            return lock.withLock {
                if let current { maximum = max(maximum ?? 0, current) }
                return maximum
            }
        }
    }

    private let peak = Peak()
    private let timer = DispatchSource.makeTimerSource(queue: DispatchQueue(
        label: "SummitEngine.physicalFootprint"
    ))

    init() {
        _ = peak.sample()
        timer.setEventHandler { [peak] in _ = peak.sample() }
        timer.schedule(deadline: .now() + .milliseconds(10), repeating: .milliseconds(10), leeway: .milliseconds(1))
        timer.resume()
    }

    deinit { timer.cancel() }

    func finish() -> UInt64? {
        timer.cancel()
        return peak.sample()
    }

    static var lifetimePeak: UInt64? {
        guard let info = vmInfo(), info.ledger_phys_footprint_peak > 0 else { return nil }
        return UInt64(info.ledger_phys_footprint_peak)
    }

    private static func vmInfo() -> task_vm_info_data_t? {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.size)
        let result = withUnsafeMutablePointer(to: &info) { pointer in
            pointer.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        return result == KERN_SUCCESS ? info : nil
    }
}
