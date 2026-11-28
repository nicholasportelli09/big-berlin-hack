import Foundation
import CoreGraphics

public actor OnDeviceEngine: AssistantEngine {
    private let makeBackends: [(stack: SummitModelStack?, make: () -> any SummitBackend)]
    private let contract: SummitContract
    private let directory: URL?
    private var activeBackend: (index: Int, backend: any SummitBackend)?

    public init(modelDirectory: URL, stacks: [SummitModelStack], visionInterpreterPrompt: String? = nil) throws {
        guard !stacks.isEmpty else { throw SummitEngineError.invalidConfiguration("no model stacks") }
        let candidates = try stacks.map { try $0.validated() }
        makeBackends = candidates.map { stack in
            (stack, { LlamaBackend(directory: modelDirectory, stack: stack) })
        }
        contract = try SummitContract(visionPrompt: visionInterpreterPrompt)
        directory = modelDirectory
    }

    init(backend: sending @escaping () -> any SummitBackend) throws {
        makeBackends = [(nil, backend)]
        contract = try SummitContract()
        directory = nil
    }

    init(backends: sending [() -> any SummitBackend]) throws {
        makeBackends = backends.map { (nil, $0) }
        contract = try SummitContract()
        directory = nil
    }

    public func load() async throws {
        try withFallback { _, _ in () }
    }

    public func handle(transcript: String) async throws -> EngineReply {
        let start = SummitClock.now
        return try withFallback { backend, _ in
            try processTranscript(transcript, start: start, backend: backend, record: nil)
        }
    }

    public func assessHazard(image: CGImage) async throws -> HazardAssessment {
        try withFallback { backend, _ in
            try processPhoto(image, backend: backend, record: nil).assessment
        }
    }

    private func withFallback<T>(_ operation: (any SummitBackend, Int) throws -> T) throws -> T {
        let first = activeBackend?.index ?? 0
        for index in first..<makeBackends.count {
            if activeBackend == nil {
                activeBackend = (index, makeBackends[index].make())
            }
            guard let backend = activeBackend?.backend else {
                throw SummitEngineError.unavailableBackend
            }
            do {
                try Task.checkCancellation()
                try backend.load(includeVision: false)
                return try operation(backend, index)
            } catch let error as SummitEngineError where error.permitsModelFallback {
                activeBackend = nil
                if index + 1 == makeBackends.count { throw error }
            }
        }
        throw SummitEngineError.unavailableBackend
    }

    private func processTranscript(
        _ transcript: String, start: UInt64, backend: any SummitBackend,
        record: ((String, UInt64, GenerationResult) -> Void)?
    ) throws -> EngineReply {
        let routed = try generate("router", user: transcript, backend: backend, record: record)
        let labels = try contract.parseLabels(routed)
        if labels == ["none"] {
            return EngineReply(labels: labels, calls: [], text: SummitContract.noneReply, latencyMs: SummitClock.ms(since: start))
        }

        var calls: [ToolCall] = []
        for label in labels where label != "vision" {
            let output = try generate(label, user: transcript, backend: backend, record: record)
            calls.append(contentsOf: try ToolCallParser.parse(output, role: label, contract: contract))
        }
        let text = calls.isEmpty && !labels.contains("vision") ? SummitContract.noneReply : nil
        return EngineReply(labels: labels, calls: calls, text: text, latencyMs: SummitClock.ms(since: start))
    }

    private func processPhoto(
        _ image: CGImage, backend: any SummitBackend, record: ((String, UInt64, GenerationResult) -> Void)?
    ) throws -> (assessment: HazardAssessment, validationError: String?) {
        let output = try generate("vision_describer", user: "", image: image, backend: backend, record: record)
        guard let description = Self.photoDescription(output) else {
            let assessment = HazardAssessment(hazard: "other", confidence: "low", seen: "The photo description was unclear.")
            return (assessment, "The photo describer returned an invalid description.")
        }

        let interpretation = try generate(
            "vision", user: "said: check this photo\nphoto: \(description)",
            backend: backend, record: record
        )
        guard let call = try? ToolCallParser.parse(interpretation, role: "vision", contract: contract).first,
              case .string(let label) = call.arguments["hazard"]
        else {
            return (
                HazardAssessment(hazard: "other", confidence: "low", seen: description),
                SummitEngineError.invalidToolReply("vision").localizedDescription
            )
        }
        // The specialist's severity enum is not a confidence score.
        return (HazardAssessment(hazard: label, confidence: "low", seen: description), nil)
    }

    private static func photoDescription(_ text: String) -> String? {
        let lines = text.split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        let fields = ["ground:", "shapes:", "people:"]
        guard lines.count == fields.count,
              zip(lines, fields).allSatisfy({ line, field in
                  line.lowercased().hasPrefix(field) && line.count > field.count
              })
        else { return nil }
        return lines.joined(separator: "\n")
    }

    private func generate(
        _ role: String, user: String, image: CGImage? = nil, backend: any SummitBackend,
        record: ((String, UInt64, GenerationResult) -> Void)?
    ) throws -> String {
        try Task.checkCancellation()
        let request = try GenerationRequest(
            role: role, system: contract.systemPrompt(for: role), user: user,
            tools: contract.toolSchemas(for: role), image: image,
            maxTokens: role == "router" ? 16 : (role == "vision_describer" ? 128 : 256)
        )
        let start = SummitClock.now
        let result = try backend.generate(request)
        record?(role, start, result)
        return result.text
    }
}

extension OnDeviceEngine {
    /// Starts a cold benchmark. Use a dedicated engine, since its loaded stack is reset at entry.
    public func benchmark(
        label: String, inputs: [SummitBenchmarkInput], preloadVision: Bool = true
    ) async throws -> SummitBenchmarkReport {
        guard !inputs.isEmpty else { throw SummitEngineError.invalidConfiguration("benchmark has no cases") }
        activeBackend = nil
        let at = Date()
        let timeline = FootprintSampler()
        let runStart = SummitClock.now

        let (backend, stack, files) = try withFallback { backend, index in
            let stack = makeBackends[index].stack
            let files = try directory.map { directory in try stack?.files(in: directory) ?? [] } ?? []
            try backend.load(includeVision: preloadVision)
            return (backend, stack, files)
        }
        let loadMs = SummitClock.ms(since: runStart)
        let modelBytes = files.reduce(UInt64(0)) { $0 + $1.bytes }

        var requests: [SummitBenchmarkReport.Request] = []
        var firstTokenMs: Double?
        for input in inputs {
            try Task.checkCancellation()
            let footprint = FootprintSampler()
            let requestStart = SummitClock.now
            var stages: [SummitBenchmarkReport.Stage] = []
            var requestFirstTokenMs: Double?
            let record: (String, UInt64, GenerationResult) -> Void = { role, stageStart, result in
                if requestFirstTokenMs == nil, let first = result.firstTokenMs {
                    requestFirstTokenMs = SummitClock.ms(since: requestStart, until: stageStart) + first
                }
                if firstTokenMs == nil, let first = result.firstTokenMs {
                    firstTokenMs = SummitClock.ms(since: runStart, until: stageStart) + first
                }
                stages.append(.init(
                    role: role, modelSource: result.modelSource, loadMs: result.loadMs,
                    firstTokenMs: result.firstTokenMs, generatedTokens: result.generatedTokens, decodeMs: result.decodeMs
                ))
            }

            let id: String
            let kind: String
            var reply: EngineReply?
            var hazard: HazardAssessment?
            var failure: String?
            switch input {
            case .transcript(let identifier, let text):
                id = identifier
                kind = "transcript"
                do { reply = try processTranscript(text, start: requestStart, backend: backend, record: record) }
                catch is CancellationError { throw CancellationError() }
                catch { failure = error.localizedDescription }
            case .photo(let identifier, let image):
                id = identifier
                kind = "photo"
                do { (hazard, failure) = try processPhoto(image, backend: backend, record: record) }
                catch is CancellationError { throw CancellationError() }
                catch { failure = error.localizedDescription }
            case .photoFile(let identifier, let url):
                id = identifier
                kind = "photo"
                do {
                    let image = try SummitBenchmark.image(at: url)
                    (hazard, failure) = try processPhoto(image, backend: backend, record: record)
                }
                catch is CancellationError { throw CancellationError() }
                catch { failure = error.localizedDescription }
            }
            let latencyMs = SummitClock.ms(since: requestStart)
            requests.append(.init(
                id: id, kind: kind, loadMs: stages.reduce(0) { $0 + $1.loadMs }, modelBytes: modelBytes,
                firstTokenMs: requestFirstTokenMs, tokensPerSecond: BenchmarkMetrics.tokensPerSecond(stages),
                generatedTokens: stages.reduce(0) { $0 + $1.generatedTokens }, latencyMs: latencyMs,
                peakPhysFootprintBytes: footprint.finish(), stages: stages, labels: reply?.labels,
                calls: reply?.calls, text: reply?.text, hazard: hazard, error: failure
            ))
        }

        let total = SummitBenchmarkReport.Total(
            loadMs: loadMs, onDemandLoadMs: requests.reduce(0) { $0 + $1.loadMs }, modelBytes: modelBytes,
            firstTokenMs: firstTokenMs,
            medianRequestFirstTokenMs: BenchmarkMetrics.median(requests.compactMap(\.firstTokenMs)),
            tokensPerSecond: BenchmarkMetrics.tokensPerSecond(requests.flatMap(\.stages)),
            generatedTokens: requests.reduce(0) { $0 + $1.generatedTokens },
            latencyMs: SummitClock.ms(since: runStart), peakPhysFootprintBytes: timeline.finish(),
            processLifetimePeakPhysFootprintBytes: FootprintSampler.lifetimePeak,
            failedRequests: requests.count { $0.error != nil }
        )
        let projectorPreloaded = preloadVision && stack?.vision != nil
        return SummitBenchmarkReport(
            label: label, at: at, machine: BenchmarkMetrics.machine, os: ProcessInfo.processInfo.operatingSystemVersionString,
            runtime: backend.runtime, mode: stack?.mode.rawValue ?? "mock", projectorPreloaded: projectorPreloaded,
            allConfiguredModelsLoadedTogether: stack != nil && stack?.merged?.isEmpty != false
                && (stack?.vision == nil || projectorPreloaded),
            modelFiles: files, total: total, requests: requests
        )
    }
}
