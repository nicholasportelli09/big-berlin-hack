import CoreGraphics
import CryptoKit
import Foundation

public actor OnDeviceEngine: AssistantEngine {
    private let makeBackends: [(stack: SummitModelStack?, make: () -> any SummitBackend)]
    private let contract: SummitContract
    private let directory: URL?
    private var activeBackend: (index: Int, backend: any SummitBackend)?
    private var activePrompts: [String: String]?
    private var hazardContext = HazardContext()
    /// Specialist replies the last request dropped because they were invalid.
    private var issues: [String] = []

    private var cachePromptPrefixes = true

    /// - Parameters:
    ///   - cachePromptPrefixes: keep each role's state after its system prompt and tools, so a request decodes
    ///     only the user's text. Turn it off only to measure the uncached cost.
    ///   - promptStateDirectory: also keep those states on disk (for example `defaultPromptStateDirectory`), so
    ///     a relaunch restores them instead of reading every prompt again. A state is reused only for the same
    ///     model and adapter files, prompt tokens and llama.cpp build.
    public init(
        modelDirectory: URL, stacks: [SummitModelStack], visionInterpreterPrompt: String? = nil,
        cachePromptPrefixes: Bool = true, promptStateDirectory: URL? = nil
    ) throws {
        guard !stacks.isEmpty else { throw SummitEngineError.invalidConfiguration("no model stacks") }
        let candidates = try stacks.map { try $0.validated() }
        makeBackends = candidates.map { stack in
            (stack, {
                LlamaBackend(
                    directory: modelDirectory, stack: stack, cachePrefixes: cachePromptPrefixes,
                    stateDirectory: promptStateDirectory
                )
            })
        }
        contract = try SummitContract(visionPrompt: visionInterpreterPrompt)
        directory = modelDirectory
        self.cachePromptPrefixes = cachePromptPrefixes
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

    init(stack: SummitModelStack, directory: URL, backend: sending @escaping () -> any SummitBackend) throws {
        makeBackends = [(try stack.validated(), backend)]
        contract = try SummitContract()
        self.directory = directory
    }

    public func load() async throws {
        try withFallback { _, _ in () }
    }

    /// Caches/SummitEngine/PromptStates in the app's container.
    public static var defaultPromptStateDirectory: URL {
        URL.cachesDirectory.appendingPathComponent("SummitEngine/PromptStates", isDirectory: true)
    }

    /// Fills each role's prompt-prefix cache, so the first request of every role is as fast as later ones
    /// (on the iPhone 16 Pro the router's prefix takes about 4 s and the controller's about 12 s). Call it after
    /// `load()`, in the background. It warms one role at a time and lets waiting requests run in between.
    public func warmUp(roles: [String] = ["router", "controller", "emergency", "knowledge", "vision"]) async throws {
        for role in roles {
            await Task.yield()
            try Task.checkCancellation()
            try withFallback { backend, _ in
                try backend.warmPrefix(GenerationRequest(
                    role: role, system: prompt(for: role), user: "", tools: contract.toolSchemas(for: role),
                    image: nil, maxTokens: 0
                ))
            }
        }
    }

    public func handle(transcript: String) async throws -> EngineReply {
        let start = SummitClock.now
        return try withFallback { backend, _ in
            try processTranscript(transcript, start: start, backend: backend, record: nil)
        }
    }

    public func assessHazard(image: CGImage) async throws -> HazardAssessment {
        try await interpretPhoto(image).assessment
    }

    /// The facts the hazard interpreter uses for every later photo (nearest place, goal, origin, SLF level).
    public func setHazardContext(_ context: HazardContext) {
        hazardContext = context
    }

    /// Runs the describer and the interpreter on one photo and returns the full validated `assess_hazards`
    /// call. `context` replaces the one set with `setHazardContext(_:)` for this photo only.
    public func interpretPhoto(_ image: CGImage, context: HazardContext? = nil) async throws -> PhotoInterpretation {
        let context = context ?? hazardContext
        return try withFallback { backend, _ in
            try processPhoto(image, context: context, backend: backend, record: nil).result
        }
    }

    private func withFallback<T>(_ operation: (any SummitBackend, Int) throws -> T) throws -> T {
        let first = activeBackend?.index ?? 0
        for index in first..<makeBackends.count {
            if activeBackend == nil {
                activeBackend = (index, makeBackends[index].make())
                activePrompts = nil
            }
            guard let backend = activeBackend?.backend else {
                throw SummitEngineError.unavailableBackend
            }
            do {
                try Task.checkCancellation()
                if activePrompts == nil { activePrompts = try promptOverrides(for: index) }
                try backend.load(includeVision: false)
                return try operation(backend, index)
            } catch let error as SummitEngineError where error.permitsModelFallback {
                activeBackend = nil
                activePrompts = nil
                if index + 1 == makeBackends.count { throw error }
            }
        }
        throw SummitEngineError.unavailableBackend
    }

    private func promptOverrides(for index: Int) throws -> [String: String] {
        guard let stack = makeBackends[index].stack, let files = stack.prompts, !files.isEmpty else { return [:] }
        guard let directory else { throw SummitEngineError.invalidConfiguration("prompt files need a model directory") }
        return try files.mapValues { path in
            let url = directory.appendingPathComponent(path).resolvingSymlinksInPath()
            guard let data = try? Data(contentsOf: url), let text = String(data: data, encoding: .utf8),
                  !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            else { throw SummitEngineError.missingFile(path) }
            return text
        }
    }

    private func prompt(for role: String) throws -> String {
        try activePrompts?[role] ?? contract.systemPrompt(for: role)
    }

    /// SHA-256 of the prompt each role sends with the active stack, so a report shows which prompts ran.
    func promptDigests() throws -> [String: String] {
        try Dictionary(uniqueKeysWithValues: SummitContract.promptRoles.map { role in
            let digest = SHA256.hash(data: Data(try prompt(for: role).utf8))
            return (role, digest.map { String(format: "%02x", $0) }.joined())
        })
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

        // A specialist whose reply is invalid adds no call; the other specialist's calls still run.
        var calls: [ToolCall] = []
        for label in labels where label != "vision" {
            let output = try generate(label, user: transcript, backend: backend, record: record)
            do {
                calls.append(contentsOf: try ToolCallParser.parse(output, role: label, contract: contract))
            } catch let error as SummitEngineError {
                guard case .invalidToolReply = error else { throw error }
                issues.append(error.localizedDescription)
            }
        }
        let text = calls.isEmpty && !labels.contains("vision") ? SummitContract.noneReply : nil
        return EngineReply(labels: labels, calls: calls, text: text, latencyMs: SummitClock.ms(since: start))
    }

    /// One model alone on a transcript, for per-model scores: the router's labels or a specialist's calls.
    private func processRole(
        _ role: String, transcript: String, start: UInt64, backend: any SummitBackend,
        record: ((String, UInt64, GenerationResult) -> Void)?
    ) throws -> EngineReply {
        let output = try generate(role, user: transcript, backend: backend, record: record)
        if role == "router" {
            return EngineReply(labels: try contract.parseLabels(output), calls: [], text: nil, latencyMs: SummitClock.ms(since: start))
        }
        let calls = try ToolCallParser.parse(output, role: role, contract: contract)
        return EngineReply(
            labels: [role], calls: calls, text: calls.isEmpty ? SummitContract.noneReply : nil,
            latencyMs: SummitClock.ms(since: start)
        )
    }

    private func processPhoto(
        _ image: CGImage, context: HazardContext, backend: any SummitBackend,
        record: ((String, UInt64, GenerationResult) -> Void)?
    ) throws -> (result: PhotoInterpretation, validationError: String?, describerFormatOK: Bool) {
        let start = SummitClock.now
        // The describer prompt is the user's text before the photo, with no system turn (model/specialists/
        // vision/describe.py sends it that way to llama-server).
        let output = try generate(
            "vision_describer", system: "", user: prompt(for: "vision_describer"), image: image,
            backend: backend, record: record
        )
        let formatOK = PhotoDescription.followsFormat(output)
        let description = PhotoDescription.line(output)
        func unclear(_ seen: String, _ error: String) -> (PhotoInterpretation, String?, Bool) {
            let assessment = HazardAssessment(hazard: "other", confidence: "low", seen: seen)
            return (PhotoInterpretation(
                assessment: assessment, description: description, call: nil, latencyMs: SummitClock.ms(since: start)
            ), error, formatOK)
        }
        guard !description.isEmpty else {
            return unclear("The photo description was empty.", "The photo describer returned no description.")
        }

        let interpretation = try generate("vision", user: context.message(photo: description), backend: backend, record: record)
        guard let call = try? ToolCallParser.parse(interpretation, role: "vision", contract: contract).first,
              case .string(let hazard) = call.arguments["hazard"]
        else { return unclear(description, SummitEngineError.invalidToolReply("vision").localizedDescription) }
        if case .string(let place) = call.arguments["reroute_to"], !context.places.contains(place) {
            return unclear(description, "The vision model rerouted to \(place), a place not given in the message.")
        }
        // The specialist's severity enum is not a confidence score.
        let assessment = HazardAssessment(hazard: hazard, confidence: "low", seen: description)
        return (PhotoInterpretation(
            assessment: assessment, description: description, call: call, latencyMs: SummitClock.ms(since: start)
        ), nil, formatOK)
    }

    private func generate(
        _ role: String, system: String? = nil, user: String, image: CGImage? = nil, backend: any SummitBackend,
        record: ((String, UInt64, GenerationResult) -> Void)?
    ) throws -> String {
        try Task.checkCancellation()
        let request = try GenerationRequest(
            role: role, system: system ?? prompt(for: role), user: user,
            tools: contract.toolSchemas(for: role), image: image,
            // Router answers are 1-3 tokens and specialist calls 15-70 (model lane): the caps stop a runaway reply.
            maxTokens: role == "router" ? 8 : 128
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
        activePrompts = nil
        let at = Date()
        let timeline = FootprintSampler()
        let availableAtStart = BenchmarkMetrics.availableMemory
        let runStart = SummitClock.now

        let (backend, stack, files) = try withFallback { backend, index in
            let stack = makeBackends[index].stack
            let files = try directory.map { directory in try stack?.files(in: directory) ?? [] } ?? []
            try backend.load(includeVision: preloadVision)
            return (backend, stack, files)
        }
        let loadMs = SummitClock.ms(since: runStart)
        let modelBytes = files.reduce(UInt64(0)) { $0 + $1.bytes }
        let afterLoad = BenchmarkMetrics.footprint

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
                    promptTokens: result.promptTokens, reusedPromptTokens: result.reusedPromptTokens,
                    prefillMs: result.prefillMs,
                    firstTokenMs: result.firstTokenMs, generatedTokens: result.generatedTokens,
                    decodeMs: result.decodeMs, output: result.text
                ))
            }

            issues = []
            var reply: EngineReply?
            var photo: PhotoInterpretation?
            var failure: String?
            var describerFormatOK: Bool?
            func runPhoto(_ image: CGImage, _ context: HazardContext?) throws {
                let outcome = try processPhoto(image, context: context ?? hazardContext, backend: backend, record: record)
                (photo, failure, describerFormatOK) = (outcome.result, outcome.validationError, outcome.describerFormatOK)
            }
            do {
                switch input.source {
                case .transcript(let text, let role?):
                    reply = try processRole(role, transcript: text, start: requestStart, backend: backend, record: record)
                case .transcript(let text, nil):
                    reply = try processTranscript(text, start: requestStart, backend: backend, record: record)
                case .photo(let image, let context):
                    try runPhoto(image, context)
                case .photoFile(let url, let context):
                    try runPhoto(try SummitBenchmark.image(at: url), context)
                }
            } catch is CancellationError {
                throw CancellationError()
            } catch {
                failure = error.localizedDescription
            }
            let latencyMs = SummitClock.ms(since: requestStart)
            let score = input.expected.map { expected in
                BenchmarkScoring.score(expected, role: input.role, stages: stages, photo: photo, contract: contract)
            }
            requests.append(.init(
                id: input.id, kind: input.kind, group: input.group, loadMs: stages.reduce(0) { $0 + $1.loadMs },
                modelBytes: modelBytes, firstTokenMs: requestFirstTokenMs,
                tokensPerSecond: BenchmarkMetrics.tokensPerSecond(stages),
                generatedTokens: stages.reduce(0) { $0 + $1.generatedTokens }, latencyMs: latencyMs,
                peakPhysFootprintBytes: footprint.finish(), stages: stages, labels: reply?.labels,
                calls: reply?.calls ?? photo?.call.map { [$0] }, text: reply?.text, hazard: photo?.assessment,
                describerFormatOk: describerFormatOK, correct: score, issues: issues.isEmpty ? nil : issues,
                error: failure
            ))
        }

        let scored = requests.compactMap(\.correct)
        let total = SummitBenchmarkReport.Total(
            loadMs: loadMs, onDemandLoadMs: requests.reduce(0) { $0 + $1.loadMs }, modelBytes: modelBytes,
            firstTokenMs: firstTokenMs,
            medianRequestFirstTokenMs: BenchmarkMetrics.median(requests.compactMap(\.firstTokenMs)),
            medianLatencyMs: BenchmarkMetrics.median(requests.map(\.latencyMs)),
            tokensPerSecond: BenchmarkMetrics.tokensPerSecond(requests.flatMap(\.stages)),
            prefillTokensPerSecond: BenchmarkMetrics.prefillTokensPerSecond(requests.flatMap(\.stages)),
            generatedTokens: requests.reduce(0) { $0 + $1.generatedTokens },
            latencyMs: SummitClock.ms(since: runStart), physFootprintAfterLoadBytes: afterLoad,
            peakPhysFootprintBytes: timeline.finish(),
            processLifetimePeakPhysFootprintBytes: FootprintSampler.lifetimePeak,
            cachedPrefixStateBytes: backend.cachedStateBytes,
            availableMemoryAtStartBytes: availableAtStart, availableMemoryAtEndBytes: BenchmarkMetrics.availableMemory,
            failedRequests: requests.count { $0.error != nil },
            requestsWithIssues: requests.count { $0.issues != nil },
            scoredRequests: scored.count, correctRequests: scored.count { $0 },
            exactMatch: scored.isEmpty ? nil : Double(scored.count { $0 }) / Double(scored.count),
            perGroup: BenchmarkScoring.perGroup(requests)
        )
        let projectorPreloaded = preloadVision && stack?.vision != nil
        return SummitBenchmarkReport(
            label: label, at: at, machine: BenchmarkMetrics.machine, os: ProcessInfo.processInfo.operatingSystemVersionString,
            runtime: backend.runtime, mode: stack?.mode.rawValue ?? "mock", projectorPreloaded: projectorPreloaded,
            allConfiguredModelsLoadedTogether: stack != nil && stack?.merged?.isEmpty != false
                && (stack?.vision == nil || projectorPreloaded),
            modelFiles: files, prompts: try promptDigests(), cachePromptPrefixes: cachePromptPrefixes,
            total: total, requests: requests
        )
    }
}
