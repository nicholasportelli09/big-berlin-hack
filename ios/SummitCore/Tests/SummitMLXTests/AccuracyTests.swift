// PROTOTYPE harness (local branch): the model lane's end-to-end test set through SummitCore's router and
// specialists on MLX, scored like model/specialists/eval_llama.py, to measure grammar-constrained decoding.
//   TEST_RUNNER_SUMMIT_CASES=<cases-e2e.jsonl> [TEST_RUNNER_SUMMIT_MLX_GRAMMAR=0] xcodebuild test ...
//     -only-testing:SummitMLXTests/MLXAccuracyTests
import Foundation
import SummitContract
import SummitInference
import SummitMLX
import Testing

@Suite(.serialized) struct MLXAccuracyTests {
    @Test(.enabled(if: ProcessInfo.processInfo.environment["SUMMIT_CASES"] != nil
                   && Paths.present("qwen3.5-2b-mlx-4bit")))
    func endToEndLikeTheModelLane() async throws {
        let casesFile = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_CASES"]!)
        let grammar = ProcessInfo.processInfo.environment["SUMMIT_MLX_GRAMMAR"] != "0"
        let schema = try Paths.resources.loadSchema()
        let catalog = try Paths.resources.loadCatalog()
        let tools = try JSONValue.parse(contentsOf: Paths.resources.toolsFile)
        let manager = ModelManager(engineKind: .mlx, config: Paths.config, store: Paths.store,
                                   makeEngine: { MLXEngine() })
        let router = TaskRouter(model: manager, systemPrompt: try Paths.resources.text(catalog.router.promptPath))
        let runner = SpecialistRunner(model: manager, schema: schema, fixedReply: catalog.noneReply)

        var correct = 0, total = 0
        var perGroup: [String: (Int, Int)] = [:]
        var misses: [String] = []
        let started = ContinuousClock.now
        for line in try String(contentsOf: casesFile, encoding: .utf8).split(whereSeparator: \.isNewline) {
            guard let row = try JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any],
                  let text = row["transcript"] as? String, let expected = row["expected"] as? [String: Any]
            else { continue }
            let wanted = ((expected["calls"] as? [[String: Any]]) ?? []).map { call in
                Self.canonical(name: call["name"] as? String ?? "", arguments: call["arguments"] as? [String: Any] ?? [:],
                               tools: tools)
            }
            let decision = try await router.route(text)
            let labels = decision.raw.split(whereSeparator: \.isWhitespace).map(String.init)
            var got: [String] = []
            for label in labels {
                if label == "vision" { got.append(Self.canonical(["name": "analyze_camera", "arguments": [:]])) }
                guard ["controller", "emergency", "knowledge"].contains(label), let role = ModelRole(rawValue: label),
                      let spec = catalog.specialists[role] else { continue }
                let result = try await runner.run(spec, systemPrompt: try Paths.resources.text(spec.promptPath), input: text)
                if let parsed = try? ToolCallParser.parse(result.raw) {
                    got += parsed.calls.map { Self.canonical($0, tools: tools, schema: schema) }
                }
            }
            let ok = wanted.isEmpty ? labels == ["none"] : got == wanted
            correct += ok ? 1 : 0
            total += 1
            let group = row["group"] as? String ?? "-"
            perGroup[group, default: (0, 0)].0 += ok ? 1 : 0
            perGroup[group, default: (0, 0)].1 += 1
            if !ok { misses.append("\(text) | router \(decision.raw) | got \(got) | want \(wanted)") }
        }
        let summary = "mlx \(grammar ? "with grammar" : "no grammar"): end to end \(correct)/\(total) = "
            + String(format: "%.3f", Double(correct) / Double(max(total, 1)))
            + " in \(millisecondsSince(started) / 1000) s; per group "
            + perGroup.sorted { $0.key < $1.key }.map { "\($0.key) \($0.value.0)/\($0.value.1)" }.joined(separator: ", ")
        print(summary)
        try Paths.save(([summary] + misses).joined(separator: "\n"), as: "mlx-accuracy-\(grammar ? "grammar" : "plain")")
        await manager.unloadAll()
    }

    /// One call as comparable text: arguments typed by the schema, those left at their default dropped, keys
    /// sorted (eval_llama.py's norm()).
    static func canonical(_ call: ToolCallParser.RawCall, tools: JSONValue, schema: ToolSchema) -> String {
        let tool = schema.tools.first { $0.name == call.name }
        var arguments: [String: Any] = [:]
        for argument in call.arguments {
            let text = argument.text.trimmingCharacters(in: .whitespacesAndNewlines)
            let value: Any
            switch tool?.parameters[argument.key]?.kind {
            case .boolean:
                if ["true", "True"].contains(text) { value = true }
                else if ["false", "False"].contains(text) { value = false }
                else { value = text }
            case .integer: value = Int(text) ?? text
            default: value = text
            }
            arguments[argument.key] = value
        }
        return canonical(name: call.name, arguments: arguments, tools: tools)
    }

    /// Drops the arguments equal to their schema default, then sorts keys.
    static func canonical(name: String, arguments: [String: Any], tools: JSONValue) -> String {
        let definition = tools.arrayValue?.first(where: { $0["function"]?["name"]?.stringValue == name })
        let properties = definition?["function"]?["parameters"]?["properties"]
        let kept = arguments.filter { key, value in
            guard let fallback = properties?[key]?["default"] else { return true }
            return "\(Self.plain(fallback))" != "\(value)"
        }
        return canonical(["name": name, "arguments": kept])
    }

    static func canonical(_ call: [String: Any]) -> String {
        let data = try! JSONSerialization.data(withJSONObject: call, options: [.sortedKeys])
        return String(decoding: data, as: UTF8.self)
    }

    static func plain(_ value: JSONValue) -> Any {
        switch value {
        case .bool(let b): return b
        case .int(let i): return i
        case .double(let d): return d
        case .string(let s): return s
        default: return "\(value)"
        }
    }
}
