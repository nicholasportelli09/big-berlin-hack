import CoreGraphics
import Darwin
import Dispatch
import Foundation
import ImageIO
#if os(iOS)
import os
#endif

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
        public let promptTokens: Int
        /// Prompt tokens restored from the role's cached prefix instead of decoded.
        public let reusedPromptTokens: Int
        public let prefillMs: Double
        public let firstTokenMs: Double?
        public let generatedTokens: Int
        public let decodeMs: Double
        public let output: String
        public var tokensPerSecond: Double? {
            decodeMs > 0 ? Double(generatedTokens - 1) * 1000 / decodeMs : nil
        }

        public func encode(to encoder: any Encoder) throws {
            var container = encoder.container(keyedBy: CodingKeys.self)
            try container.encode(role, forKey: .role)
            try container.encode(modelSource, forKey: .modelSource)
            try container.encode(loadMs, forKey: .loadMs)
            try container.encode(promptTokens, forKey: .promptTokens)
            try container.encode(reusedPromptTokens, forKey: .reusedPromptTokens)
            try container.encode(prefillMs, forKey: .prefillMs)
            try container.encode(firstTokenMs, forKey: .firstTokenMs)
            try container.encode(generatedTokens, forKey: .generatedTokens)
            try container.encode(decodeMs, forKey: .decodeMs)
            try container.encode(tokensPerSecond, forKey: .tokensPerSecond)
            try container.encode(output, forKey: .output)
        }

        enum CodingKeys: String, CodingKey {
            case role, modelSource, loadMs, promptTokens, reusedPromptTokens, prefillMs, firstTokenMs
            case generatedTokens, decodeMs
            case tokensPerSecond, output
        }
    }

    public struct Request: Encodable, Sendable {
        public let id: String
        public let kind: String
        public let group: String?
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
        public let describerFormatOk: Bool?
        /// Exact match against the case's expected answer, scored like model/specialists/eval_llama.py.
        public let correct: Bool?
        /// Specialist replies dropped as invalid while the request went on.
        public let issues: [String]?
        public let error: String?
    }

    public struct Total: Encodable, Sendable {
        public let loadMs: Double
        public let onDemandLoadMs: Double
        public let modelBytes: UInt64
        public let firstTokenMs: Double?
        public let medianRequestFirstTokenMs: Double?
        public let medianLatencyMs: Double?
        public let tokensPerSecond: Double?
        public let prefillTokensPerSecond: Double?
        public let generatedTokens: Int
        public let latencyMs: Double
        public let physFootprintAfterLoadBytes: UInt64?
        public let peakPhysFootprintBytes: UInt64?
        public let processLifetimePeakPhysFootprintBytes: UInt64?
        /// Memory held by the cached prompt-prefix states at the end of the run (part of the footprint).
        public let cachedPrefixStateBytes: Int
        /// iOS only: os_proc_available_memory(), the headroom before the system ends the app.
        public let availableMemoryAtStartBytes: UInt64?
        public let availableMemoryAtEndBytes: UInt64?
        public let failedRequests: Int
        public let requestsWithIssues: Int
        public let scoredRequests: Int
        public let correctRequests: Int
        public let exactMatch: Double?
        public let perGroup: [String: String]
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
    /// SHA-256 of the prompt each role sent (bundled training prompts or the stack's prompt files).
    public let prompts: [String: String]
    public let cachePromptPrefixes: Bool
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

/// The answer a benchmark case expects. Transcript cases compare `labels` for the router and `calls` (or
/// `text`, the fixed sentence) for a specialist or the whole pipeline. Photo cases compare `calls` with the
/// validated `assess_hazards` call.
public struct SummitBenchmarkExpectation: Codable, Equatable, Sendable {
    public var labels: [String]?
    public var calls: [ToolCall]?
    public var text: String?

    public init(labels: [String]? = nil, calls: [ToolCall]? = nil, text: String? = nil) {
        self.labels = labels
        self.calls = calls
        self.text = text
    }
}

public struct SummitBenchmarkInput: Sendable {
    public enum Source: Sendable {
        /// The whole pipeline (router, then the specialists it picks), or one model when `role` is set.
        case transcript(String, role: String?)
        case photo(CGImage, context: HazardContext?)
        case photoFile(URL, context: HazardContext?)
    }

    public let id: String
    public let source: Source
    public let group: String?
    public let expected: SummitBenchmarkExpectation?

    public init(id: String, source: Source, group: String? = nil, expected: SummitBenchmarkExpectation? = nil) {
        self.id = id
        self.source = source
        self.group = group
        self.expected = expected
    }

    public static func transcript(
        id: String, text: String, role: String? = nil, group: String? = nil, expected: SummitBenchmarkExpectation? = nil
    ) -> Self {
        Self(id: id, source: .transcript(text, role: role), group: group, expected: expected)
    }

    public static func photo(
        id: String, image: CGImage, context: HazardContext? = nil, group: String? = nil,
        expected: SummitBenchmarkExpectation? = nil
    ) -> Self {
        Self(id: id, source: .photo(image, context: context), group: group, expected: expected)
    }

    public static func photoFile(
        id: String, url: URL, context: HazardContext? = nil, group: String? = nil,
        expected: SummitBenchmarkExpectation? = nil
    ) -> Self {
        Self(id: id, source: .photoFile(url, context: context), group: group, expected: expected)
    }

    var role: String? {
        if case .transcript(_, let role) = source { return role }
        return nil
    }

    var kind: String {
        switch source {
        case .transcript(_, let role): role.map { "transcript:\($0)" } ?? "transcript"
        case .photo, .photoFile: "photo"
        }
    }
}

public enum SummitBenchmark {
    /// Run a file-based benchmark without a network connection. Files are relative to the suite
    /// directory. benchmark.json names the model stacks, benchmark cases and optional vision prompt.
    public static func runSuite(in directory: URL) async throws -> SummitBenchmarkReport {
        try await runSuite(in: directory, manifest: "benchmark.json")
    }

    /// Same as `runSuite(in:)` with another manifest in the suite directory, such as a paired base run.
    public static func runSuite(in directory: URL, manifest: String) async throws -> SummitBenchmarkReport {
        struct Case: Decodable {
            let id: String
            let transcript: String?
            let role: String?
            let image: String?
            let context: HazardContext?
            let group: String?
            let expected: SummitBenchmarkExpectation?
        }
        struct Suite: Decodable {
            let label: String
            let stacks: [SummitModelStack]
            let cases: [Case]?
            let caseFiles: [String]?
            let preloadVision: Bool?
            let visionInterpreterPromptFile: String?
            let cachePromptPrefixes: Bool?
            /// Keep prompt states in the suite's .prompt-states folder across runs (default off: cold runs).
            let persistPromptStates: Bool?
        }
        let suite = try JSONDecoder().decode(Suite.self, from: Data(
            contentsOf: try suiteFile(manifest, in: directory)
        ))
        let prompt = try suite.visionInterpreterPromptFile.map {
            try String(contentsOf: suiteFile($0, in: directory), encoding: .utf8)
        }
        // Case files hold one JSON case per line, so large test sets stay out of the manifest.
        var cases = suite.cases ?? []
        for name in suite.caseFiles ?? [] {
            let text = try String(contentsOf: suiteFile(name, in: directory), encoding: .utf8)
            for line in text.split(whereSeparator: \.isNewline) where !line.trimmingCharacters(in: .whitespaces).isEmpty {
                cases.append(try JSONDecoder().decode(Case.self, from: Data(line.utf8)))
            }
        }
        let inputs: [SummitBenchmarkInput] = try cases.map { item in
            switch (item.transcript, item.image) {
            case (.some(let text), nil):
                return .transcript(id: item.id, text: text, role: item.role, group: item.group, expected: item.expected)
            case (nil, .some(let name)) where item.role == nil:
                return .photoFile(
                    id: item.id, url: try suiteFile(name, in: directory), context: item.context, group: item.group,
                    expected: item.expected
                )
            default:
                throw SummitEngineError.invalidConfiguration("benchmark case \(item.id) requires one input")
            }
        }
        let engine = try OnDeviceEngine(
            modelDirectory: directory, stacks: suite.stacks, visionInterpreterPrompt: prompt,
            cachePromptPrefixes: suite.cachePromptPrefixes ?? true,
            promptStateDirectory: suite.persistPromptStates == true
                ? directory.appendingPathComponent(".prompt-states", isDirectory: true) : nil
        )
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

enum BenchmarkScoring {
    /// Exact match as model/specialists/eval_llama.py scores llama-server's replies, read from each stage's raw
    /// output: the router's label text; a specialist's calls in order, where an argument left at its schema
    /// default counts as given, or else the fixed sentence; end to end, the calls of every label in order,
    /// the camera as analyze_camera, and "none" alone for a row with no call. Photo cases compare the
    /// validated assess_hazards call.
    static func score(
        _ expected: SummitBenchmarkExpectation, role: String?, stages: [SummitBenchmarkReport.Stage],
        photo: PhotoInterpretation?, contract: SummitContract
    ) -> Bool {
        if let photo {
            guard let call = photo.call, let calls = expected.calls else { return false }
            return contract.normalized([call]) == contract.normalized(calls)
        }
        func output(_ role: String) -> String? {
            stages.first { $0.role == role }?.output.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        func calls(_ role: String) -> [ToolCall]? {
            output(role).flatMap { ToolCallParser.extract($0, tools: contract.definitions(for: role)) }
        }
        let wanted = contract.normalized(expected.calls ?? [])
        switch role {
        case "router":
            return output("router") == expected.labels?.joined(separator: " ")
        case .some(let role):
            if let got = calls(role) { return !wanted.isEmpty && contract.normalized(got) == wanted }
            return wanted.isEmpty && output(role) == (expected.text ?? SummitContract.noneReply)
        case nil:
            let labels = (output("router") ?? "").split(whereSeparator: \.isWhitespace).map(String.init)
            if wanted.isEmpty { return labels == ["none"] }
            if labels == ["none"] { return false }
            var got: [ToolCall] = []
            for label in labels {
                if label == "vision" { got.append(ToolCall(name: "analyze_camera", arguments: [:])) }
                else if contract.isSpecialist(label) { got += calls(label) ?? [] }
            }
            return contract.normalized(got) == wanted
        }
    }

    /// Correct/total per kind (for example transcript:router) and per kind and test group.
    static func perGroup(_ requests: [SummitBenchmarkReport.Request]) -> [String: String] {
        var groups: [String: (correct: Int, total: Int)] = [:]
        for request in requests {
            guard let correct = request.correct else { continue }
            var keys = [request.kind]
            if let group = request.group { keys.append("\(request.kind)/\(group)") }
            for key in keys {
                groups[key, default: (0, 0)].correct += correct ? 1 : 0
                groups[key, default: (0, 0)].total += 1
            }
        }
        return groups.mapValues { "\($0.correct)/\($0.total)" }
    }
}

enum BenchmarkMetrics {
    static func tokensPerSecond(_ stages: [SummitBenchmarkReport.Stage]) -> Double? {
        let ms = stages.reduce(0) { $0 + $1.decodeMs }
        let tokens = stages.reduce(0) { $0 + max(0, $1.generatedTokens - 1) }
        return ms > 0 ? Double(tokens) * 1000 / ms : nil
    }

    static func prefillTokensPerSecond(_ stages: [SummitBenchmarkReport.Stage]) -> Double? {
        let ms = stages.reduce(0) { $0 + $1.prefillMs }
        let tokens = stages.reduce(0) { $0 + $1.promptTokens - $1.reusedPromptTokens }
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

    static var footprint: UInt64? { FootprintSampler.current }

    static var availableMemory: UInt64? {
        #if os(iOS)
        let available = os_proc_available_memory()
        return available > 0 ? UInt64(available) : nil
        #else
        return nil
        #endif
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

    static var current: UInt64? { vmInfo()?.phys_footprint }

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
