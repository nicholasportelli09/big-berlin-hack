import Foundation
import SummitContract

/// Runs the real prompts through a `ModelManager` and reports, per case, what the model wrote, whether it passes
/// the schema, and the timing and memory. Used by both engines' tests and by benchmarking, so the two engines are
/// measured on exactly the same requests.
///
/// On base models (before Aristé's adapters) the check is "valid output", not "right answer": the base model
/// may pick the wrong tool; the format and the schema must still hold.
public enum EngineCheck {
    public struct Case: Sendable, Equatable {
        public let role: ModelRole
        public let transcript: String
        public init(_ role: ModelRole, _ transcript: String) { self.role = role; self.transcript = transcript }
    }

    public static let standardCases: [Case] = [
        Case(.router, "fly to the hornli hut"),
        Case(.router, "my friend fell into a crevasse he is not responding"),
        Case(.controller, "fly to the hornli hut and show the slopes"),
        Case(.emergency, "my friend fell he is awake but his leg is broken there are two of us"),
        Case(.knowledge, "whats the avalanche danger at the hornli hut"),
    ]

    public struct Line: Sendable {
        public let role: ModelRole
        public let input: String
        public let output: String
        /// For the router: the labels. For specialists: the checked calls, or the reply.
        public let interpreted: String
        public let valid: Bool
        public let problem: String?
        public let metrics: GenerationMetrics?
    }

    public struct Report: Sendable {
        public let engine: EngineKind
        public let lines: [Line]
        public let loads: [LoadReport]
        public let memoryLoaded: MemorySnapshot
        public let memoryAfterUnload: MemorySnapshot

        public var allValid: Bool { lines.allSatisfy(\.valid) }

        /// A readable table for logs and the pitch notes.
        public var summary: String {
            var out = "engine \(engine.rawValue)\n"
            for l in loads { out += "  load \(l.model): \(l.milliseconds) ms, engine \(mb(l.memory.engineBytes))\n" }
            for l in lines {
                let m = l.metrics
                let timing = m.map { "prefill \($0.promptTokens) tok (\($0.reusedPromptTokens) cached) \($0.prefillMilliseconds) ms, "
                    + "decode \($0.generatedTokens) tok \($0.decodeMilliseconds) ms "
                    + "(\(String(format: "%.1f", $0.decodeTokensPerSecond)) tok/s)" } ?? ""
                out += "  [\(l.valid ? "ok" : "INVALID")] \(l.role.rawValue): \"\(l.input)\" -> \(l.interpreted)"
                out += (l.problem.map { " (\($0))" } ?? "") + "\n      \(timing)\n"
            }
            out += "  memory loaded: process \(mb(memoryLoaded.processFootprint)), engines \(mb(memoryLoaded.engineBytes)); "
            out += "after unload: process \(mb(memoryAfterUnload.processFootprint)); "
            out += "peak \(mb(memoryAfterUnload.processPeakFootprint))\n"
            return out
        }
    }

    public static func run(manager: ModelManager, resources: SummitResources, cases: [Case] = standardCases,
                           photo: Data? = nil) async throws -> Report {
        let schema = try resources.loadSchema()
        let catalog = try resources.loadCatalog()
        let router = TaskRouter(model: manager, systemPrompt: try resources.text(catalog.router.promptPath))
        let runner = SpecialistRunner(model: manager, schema: schema, fixedReply: catalog.noneReply)
        var lines: [Line] = []
        for c in cases {
            if c.role == .router {
                let d = try await router.route(c.transcript)
                let labelsOK = !d.raw.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                    && d.raw.split(separator: " ").allSatisfy {
                    RouteLabel(rawValue: $0.trimmingCharacters(in: .whitespacesAndNewlines)) != nil
                }
                lines.append(Line(role: .router, input: c.transcript, output: d.raw,
                                  interpreted: d.labels.map(\.rawValue).joined(separator: " "), valid: labelsOK,
                                  problem: labelsOK ? nil : "not only labels", metrics: d.metrics))
            } else {
                guard let spec = catalog.specialists[c.role] else { continue }
                let r = try await runner.run(spec, systemPrompt: try resources.text(spec.promptPath), input: c.transcript)
                switch r.outcome {
                case .calls(let calls):
                    let text = calls.map { $0.json.pythonStyleJSON() }.joined(separator: " ")
                    lines.append(Line(role: c.role, input: c.transcript, output: r.raw, interpreted: text,
                                      valid: true, problem: nil, metrics: r.metrics))
                case .reply(let reply):
                    let ok = reply == catalog.noneReply
                    lines.append(Line(role: c.role, input: c.transcript, output: r.raw, interpreted: "reply: \(reply)",
                                      valid: ok, problem: ok ? nil : "free text instead of a call", metrics: r.metrics))
                case .invalid(let reason):
                    lines.append(Line(role: c.role, input: c.transcript, output: r.raw, interpreted: "-",
                                      valid: false, problem: reason, metrics: r.metrics))
                }
            }
        }
        if let photo {
            let instruction = try resources.text("shared/prompts/vision_describer.txt")
            let d = try await manager.describe(image: photo, instruction: instruction)
            let ok = d.text.lowercased().contains("ground:")
            lines.append(Line(role: .visionDescriber, input: "photo", output: d.text,
                              interpreted: d.text.replacingOccurrences(of: "\n", with: " | "), valid: ok,
                              problem: ok ? nil : "not the three-line format", metrics: d.metrics))
        }
        let loaded = await manager.status().memory
        let loads = await manager.loads
        await manager.unloadAll()
        let after = await manager.status().memory
        return Report(engine: manager.engineKind, lines: lines, loads: loads, memoryLoaded: loaded,
                      memoryAfterUnload: after)
    }
}

func mb(_ bytes: Int) -> String { "\(bytes / 1_048_576) MB" }
