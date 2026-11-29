import Foundation
import SummitCore
import Testing

/// Merge gates G3 and G4 (context/handoffs/2026-11-28-2250-merge-gates.md): the model lane's test rows through the
/// whole SummitCore turn (router -> specialists -> checked calls -> local tools) on llama.cpp with the shipped
/// adapters, scored like model/specialists/eval_llama.py: an argument left at its schema default counts as given,
/// keys and calls compared as JSON. A no-tool row is right when the turn does nothing and says the fixed sentence.
/// Rows are exported from the model lane's commit (one JSON line each: group, transcript, calls). Skipped unless
/// SUMMIT_GATE_ROWS is set:
///   SUMMIT_GATE_ROWS=<rows.jsonl> SUMMIT_GATE_NAME=g3 swift test --filter GateScore
@Suite(.serialized) struct GateScore {
    static let rows = ProcessInfo.processInfo.environment["SUMMIT_GATE_ROWS"]

    @Test(.enabled(if: rows != nil && PipelineOnTheRealModel.ready && PipelinePaths.hasPacks))
    func rowsThroughTheWholeTurn() async throws {
        let name = ProcessInfo.processInfo.environment["SUMMIT_GATE_NAME"] ?? "gate"
        let manager = try SummitEngines.makeManager(config: PipelineOnTheRealModel.config,
                                                    modelsDirectory: PipelineOnTheRealModel.models,
                                                    engine: .llamaCpp, environment: [:])
        let pipeline = try SummitPipeline(models: manager, resources: PipelinePaths.resources,
                                          location: FixedLocation.hornliHut)
        let noneReply = try PipelinePaths.resources.loadCatalog().noneReply
        let defaults = try Self.schemaDefaults(PipelinePaths.repo.appending(path: "shared/tools.json"))
        let trained = await manager.trainedRoles().map(\.rawValue).sorted()

        var right = 0, total = 0, emergencyScreens = 0, routedEmergency = 0
        var groups: [String: (Int, Int)] = [:]
        var lines: [String] = []
        let started = ContinuousClock.now
        for line in try String(contentsOf: URL(fileURLWithPath: Self.rows!), encoding: .utf8).split(whereSeparator: \.isNewline) {
            let row = try #require(try JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any])
            let said = try #require(row["transcript"] as? String)
            let want = ((row["calls"] as? [[String: Any]]) ?? []).map {
                Self.text(["name": $0["name"] ?? "", "arguments": $0["arguments"] ?? [String: Any]()])
            }
            let start = ContinuousClock.now
            let plan = await pipeline.handle(transcript: said)
            let ms = (ContinuousClock.now - start).components.seconds * 1000
                + (ContinuousClock.now - start).components.attoseconds / 1_000_000_000_000_000
            let got = plan.steps.map { step -> String in
                let kept = step.call.pageArguments.filter { key, value in
                    guard let fallback = defaults[step.call.name]?[key] else { return true }
                    return Self.text(fallback) != Self.text(value)
                }
                return Self.text(["name": step.call.name, "arguments": kept])
            }
            let router = plan.trace.first { $0.stage == "router" }?.output ?? "-"
            let ok = want.isEmpty ? (plan.steps.isEmpty && plan.sentence == noneReply) : got == want
            let screen = plan.pageCalls.contains { $0.name == "create_emergency_report" }
            right += ok ? 1 : 0
            total += 1
            emergencyScreens += screen ? 1 : 0
            routedEmergency += router.split(separator: " ").contains("emergency") ? 1 : 0
            let group = row["group"] as? String ?? "-"
            groups[group, default: (0, 0)].0 += ok ? 1 : 0
            groups[group, default: (0, 0)].1 += 1
            lines.append("\(ok ? "ok  " : "MISS") [\(group)] \"\(said)\" router: \(router) (\(ms) ms)"
                + (screen ? " [emergency screen]" : "")
                + (ok ? "" : "\n     want \(want)\n     got  \(got)\(plan.steps.isEmpty ? " says: \(plan.sentence ?? "-")" : "")"))
        }
        await manager.unloadAll()
        let seconds = (ContinuousClock.now - started).components.seconds
        let summary = """
            \(name): \(right)/\(total) = \(String(format: "%.3f", Double(right) / Double(max(total, 1)))) exact through \
            SummitPipeline on llama.cpp (trained roles: \(trained.joined(separator: ", "))), \(seconds) s
            per group: \(groups.sorted { $0.key < $1.key }.map { "\($0.key) \($0.value.0)/\($0.value.1)" }.joined(separator: ", "))
            router said emergency: \(routedEmergency)/\(total); emergency screen opened: \(emergencyScreens)/\(total)
            """
        print(summary)
        let dir = PipelinePaths.repo.appending(path: "ios/SummitCore/.build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try ([summary, ""] + lines).joined(separator: "\n")
            .write(to: dir.appending(path: "\(name).txt"), atomically: true, encoding: .utf8)
    }

    /// tool name -> argument -> schema default, from shared/tools.json.
    static func schemaDefaults(_ file: URL) throws -> [String: [String: Any]] {
        let tools = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [[String: Any]])
        var out: [String: [String: Any]] = [:]
        for tool in tools {
            guard let function = tool["function"] as? [String: Any], let name = function["name"] as? String,
                  let properties = (function["parameters"] as? [String: Any])?["properties"] as? [String: Any]
            else { continue }
            for (key, property) in properties {
                if let fallback = (property as? [String: Any])?["default"] { out[name, default: [:]][key] = fallback }
            }
        }
        return out
    }

    /// Any JSON value as compact text with sorted keys.
    static func text(_ value: Any) -> String {
        guard let data = try? JSONSerialization.data(withJSONObject: value, options: [.sortedKeys, .fragmentsAllowed])
        else { return "\(value)" }
        return String(decoding: data, as: UTF8.self)
    }
}
