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

    public func load() async throws {
        try withFallback { _, _ in () }
    }

    public func handle(transcript: String) async throws -> EngineReply {
        try withFallback { backend, _ in
            try processTranscript(transcript, backend: backend, record: nil)
        }
    }

    public func assessHazard(image: CGImage) async throws -> HazardAssessment {
        try withFallback { backend, _ in
            try processPhoto(image, backend: backend, record: nil)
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
        _ transcript: String, backend: any SummitBackend, record: ((String, GenerationResult) -> Void)?
    ) throws -> EngineReply {
        let start = SummitClock.now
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
        _ image: CGImage, backend: any SummitBackend, record: ((String, GenerationResult) -> Void)?
    ) throws -> HazardAssessment {
        let output = try generate("vision_describer", user: "", image: image, backend: backend, record: record)
        guard let description = Self.photoDescription(output) else {
            return HazardAssessment(hazard: "other", confidence: "low", seen: "The photo description was unclear.")
        }

        let interpretation = try generate(
            "vision", user: "said: check this photo\nphoto: \(description)",
            backend: backend, record: record
        )
        guard let call = try? ToolCallParser.parse(interpretation, role: "vision", contract: contract).first,
              case .string(let label) = call.arguments["hazard"]
        else {
            return HazardAssessment(hazard: "other", confidence: "low", seen: description)
        }
        // The specialist's severity enum is not a confidence score.
        return HazardAssessment(hazard: label, confidence: "low", seen: description)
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
        record: ((String, GenerationResult) -> Void)?
    ) throws -> String {
        try Task.checkCancellation()
        let request = try GenerationRequest(
            role: role, system: contract.systemPrompt(for: role), user: user,
            tools: contract.toolSchemas(for: role), image: image,
            maxTokens: role == "router" ? 16 : (role == "vision_describer" ? 128 : 256)
        )
        let result = try backend.generate(request)
        record?(role, result)
        return result.text
    }
}
