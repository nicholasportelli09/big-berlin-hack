// Local test harness, not part of SummitCore: measures one SummitCore engine on the iPhone with the trained
// adapters. Launch arguments: -summit-core-bench -engine <llama.cpp|mlx> [-output <name>] [-config <file>]. Models are read from
// Documents/SummitCoreModels (SummitCore's models layout), the repo files from the app bundle (Repo/).
import Darwin
import Foundation
import Network
import SummitCore
import SwiftUI
import os

@main
struct SummitCoreBenchApp: App {
    var body: some Scene {
        WindowGroup { BenchView() }
    }
}

private struct BenchView: View {
    @State private var status = "Ready"
    @State private var running = false
    @State private var started = false

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("SummitCore Bench").font(.title.bold())
            Text(status)
            HStack {
                Button("llama.cpp") { Task { await run(.llamaCpp, output: nil, config: nil, exitWhenDone: false) } }
                Button("MLX") { Task { await run(.mlx, output: nil, config: nil, exitWhenDone: false) } }
            }
            .buttonStyle(.borderedProminent)
            .disabled(running)
        }
        .padding()
        .task {
            let arguments = ProcessInfo.processInfo.arguments
            guard !started, arguments.contains("-summit-core-bench") else { return }
            started = true
            func value(_ name: String) -> String? {
                arguments.firstIndex(of: name).flatMap { $0 + 1 < arguments.count ? arguments[$0 + 1] : nil }
            }
            let engine = EngineKind(rawValue: value("-engine") ?? "llama.cpp") ?? .llamaCpp
            await run(engine, output: value("-output"), config: value("-config"), exitWhenDone: true)
        }
    }

    @MainActor
    private func run(_ engine: EngineKind, output: String?, config: String?, exitWhenDone: Bool) async {
        running = true
        status = "Running \(engine.rawValue)…"
        var code: Int32 = 0
        do {
            let file = ProcessInfo.processInfo.arguments.contains("-snapshot-check")
                ? try await SnapshotCheck.run(engine: engine, output: output, configName: config)
                : try await CoreBench.run(engine: engine, output: output, configName: config)
            status = "Saved \(file.lastPathComponent)"
        } catch {
            status = "Failed: \(error)"
            code = 1
        }
        print("SUMMITCORE \(status)")
        running = false
        if exitWhenDone { exit(code) }
    }
}

enum CoreBench {
    struct Stage: Codable {
        let role: String
        let raw: String
        let result: String
        let valid: Bool
        let metrics: GenerationMetrics?
    }

    struct Request: Codable {
        let id: String
        let pass: Int
        let input: String
        let stages: [Stage]
        let endToEndMilliseconds: Int
        let memory: MemorySnapshot
        let availableMemoryBytes: Int
    }

    struct Step: Codable {
        let name: String
        let memory: MemorySnapshot
    }

    struct Load: Codable {
        let model: String
        let milliseconds: Int
        let memory: MemorySnapshot
    }

    struct Report: Codable {
        let kind: String
        let engine: String
        let machine: String
        let os: String
        let at: Date
        let network: String
        let config: String
        let modelFiles: [String: Int]
        let loads: [Load]
        let requests: [Request]
        let steps: [Step]
        let memoryLoaded: MemorySnapshot
        let memoryAfterUnload: MemorySnapshot
        let availableMemoryAtStartBytes: Int
        let availableMemoryAtEndBytes: Int
        let failures: [String]
    }

    /// Requests through the whole pipeline (router, then each specialist it picks), twice: the first pass reads
    /// each role's prompt, the second uses its saved prefix.
    static let transcripts: [(id: String, text: String)] = [
        ("map", "fly to the hornli hut and show the slopes"),
        ("layer-de", "zeig mir die lawinengefahr auf der karte"),
        ("emergency", "my friend fell he is awake but his leg is broken there are two of us"),
        ("bulletin", "whats the avalanche danger at the hornli hut"),
        ("small-talk", "tell me a joke"),
    ]

    static func run(engine kind: EngineKind, output: String?, configName: String?) async throws -> URL {
        let availableAtStart = Int(os_proc_available_memory())
        let documents = URL.documentsDirectory
        let models = documents.appending(path: "SummitCoreModels", directoryHint: .isDirectory)
        let repo = Bundle.main.resourceURL!.appending(path: "Repo", directoryHint: .isDirectory)
        let resources = SummitResources(root: repo, modelsDirectory: models)
        // -config <file in the models folder> (sent by run-iphone.sh) replaces the bundled config, so another
        // base (6-bit, 8-bit) can be measured without rebuilding the app.
        let configFile = configName.map { models.appending(path: $0) } ?? repo.appending(path: "Config/summit-models.json")
        let config = try ModelConfig.load(from: configFile)
        let manager = try SummitEngines.makeManager(config: config, modelsDirectory: models, engine: kind)
        let schema = try resources.loadSchema()
        let catalog = try resources.loadCatalog()
        let router = TaskRouter(model: manager, systemPrompt: try resources.text(catalog.router.promptPath))
        let runner = SpecialistRunner(model: manager, schema: schema, fixedReply: catalog.noneReply)
        let network = await networkState()

        var requests: [Request] = []
        var failures: [String] = []
        var steps: [Step] = []
        if ProcessInfo.processInfo.arguments.contains("-keep-snapshots") { setenv("SUMMIT_MLX_KEEP_SNAPSHOTS", "1", 1) }
        func stage(_ role: ModelRole, _ result: SpecialistRunner.Result) -> Stage {
            switch result.outcome {
            case .calls(let calls):
                return Stage(role: role.rawValue, raw: result.raw,
                             result: calls.map { $0.json.pythonStyleJSON() }.joined(separator: " "), valid: true,
                             metrics: result.metrics)
            case .reply(let reply):
                return Stage(role: role.rawValue, raw: result.raw, result: "reply: \(reply)",
                             valid: reply == catalog.noneReply, metrics: result.metrics)
            case .invalid(let reason):
                return Stage(role: role.rawValue, raw: result.raw, result: "invalid: \(reason)", valid: false,
                             metrics: result.metrics)
            }
        }

        for pass in 1...2 {
            for item in transcripts {
                let start = ContinuousClock.now
                var stages: [Stage] = []
                do {
                    let decision = try await router.route(item.text)
                    stages.append(Stage(role: "router", raw: decision.raw,
                                        result: decision.labels.map(\.rawValue).joined(separator: " "),
                                        valid: !decision.labels.isEmpty, metrics: decision.metrics))
                    for label in decision.labels {
                        guard let role = ModelRole(rawValue: label.rawValue), role != .vision,
                              let spec = catalog.specialists[role] else { continue }
                        let result = try await runner.run(spec, systemPrompt: try resources.text(spec.promptPath),
                                                          input: item.text)
                        stages.append(stage(role, result))
                    }
                } catch {
                    failures.append("\(item.id) pass \(pass): \(error)")
                }
                requests.append(Request(id: item.id, pass: pass, input: item.text, stages: stages,
                                        endToEndMilliseconds: millisecondsSince(start),
                                        memory: await manager.status().memory,
                                        availableMemoryBytes: Int(os_proc_available_memory())))
            }
        }

        // The camera path: describer, then the interpreter on the model lane's four-line message. With
        // -swap-photos the 2B leaves memory while the describer runs and is reloaded for the interpreter.
        let swap = ProcessInfo.processInfo.arguments.contains("-swap-photos")
        let photo = try Data(contentsOf: repo.appending(path: "crevasse.jpg"))
        let describer = try resources.text("shared/prompts/vision_describer.txt")
        for pass in 1...2 {
            let start = ContinuousClock.now
            var stages: [Stage] = []
            do {
                if swap {
                    await manager.unloadAll()
                    steps.append(Step(name: "photo \(pass): 2B unloaded", memory: MemorySnapshot.process()))
                }
                let described = try await manager.describe(image: photo, instruction: describer)
                if swap {
                    steps.append(Step(name: "photo \(pass): described", memory: MemorySnapshot.process()))
                    await manager.unloadVision()
                    steps.append(Step(name: "photo \(pass): describer unloaded", memory: MemorySnapshot.process()))
                }
                let lines = described.text.split(whereSeparator: \.isNewline)
                    .map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
                stages.append(Stage(role: "vision_describer", raw: described.text, result: lines.joined(separator: " | "),
                                    valid: described.text.lowercased().contains("ground:"), metrics: described.metrics))
                // Every field given, in the training format (no "unknown").
                let message = InterpreterInput(said: "is it ok to cross here", description: lines.joined(separator: " | "),
                                               near: "Gandegg hut", goal: "Breithorn", cameFrom: "Trockener Steg",
                                               avalancheDanger: "3").rendered
                if let spec = catalog.specialists[.vision] {
                    let result = try await runner.run(spec, systemPrompt: try resources.text(spec.promptPath),
                                                      input: message)
                    stages.append(stage(.vision, result))
                }
            } catch {
                failures.append("photo pass \(pass): \(error)")
            }
            if swap { steps.append(Step(name: "photo \(pass): interpreter done (2B reloaded)", memory: MemorySnapshot.process())) }
            requests.append(Request(id: "photo-crevasse", pass: pass, input: "crevasse.jpg", stages: stages,
                                    endToEndMilliseconds: millisecondsSince(start),
                                    memory: await manager.status().memory,
                                    availableMemoryBytes: Int(os_proc_available_memory())))
        }

        if swap {
            for item in transcripts {
                let start = ContinuousClock.now
                var stages: [Stage] = []
                do {
                    let decision = try await router.route(item.text)
                    stages.append(Stage(role: "router", raw: decision.raw,
                                        result: decision.labels.map(\.rawValue).joined(separator: " "),
                                        valid: !decision.labels.isEmpty, metrics: decision.metrics))
                    for label in decision.labels {
                        guard let role = ModelRole(rawValue: label.rawValue), role != .vision,
                              let spec = catalog.specialists[role] else { continue }
                        stages.append(stage(role, try await runner.run(
                            spec, systemPrompt: try resources.text(spec.promptPath), input: item.text)))
                    }
                } catch {
                    failures.append("\(item.id) after photos: \(error)")
                }
                requests.append(Request(id: item.id + "-after-photos", pass: 3, input: item.text, stages: stages,
                                        endToEndMilliseconds: millisecondsSince(start),
                                        memory: await manager.status().memory,
                                        availableMemoryBytes: Int(os_proc_available_memory())))
            }
        }

        // Text only again: the describer unloaded after the photos, as the app does when the camera closes.
        let loaded = await manager.status().memory
        await manager.unloadVision()
        do {
            let start = ContinuousClock.now
            let decision = try await router.route(transcripts[0].text)
            var stages = [Stage(role: "router", raw: decision.raw, result: decision.labels.map(\.rawValue).joined(separator: " "),
                                valid: !decision.labels.isEmpty, metrics: decision.metrics)]
            if let spec = catalog.specialists[.controller] {
                stages.append(stage(.controller, try await runner.run(
                    spec, systemPrompt: try resources.text(spec.promptPath), input: transcripts[0].text)))
            }
            requests.append(Request(id: "map-after-vision-unloaded", pass: 3, input: transcripts[0].text, stages: stages,
                                    endToEndMilliseconds: millisecondsSince(start),
                                    memory: await manager.status().memory,
                                    availableMemoryBytes: Int(os_proc_available_memory())))
        } catch {
            failures.append("map after vision unloaded: \(error)")
        }
        let loads = await manager.loads.map { Load(model: $0.model, milliseconds: $0.milliseconds, memory: $0.memory) }
        await manager.unloadAll()
        let afterUnload = await manager.status().memory
        let report = Report(
            kind: "summitcore_iphone_benchmark", engine: kind.rawValue, machine: machine(),
            os: ProcessInfo.processInfo.operatingSystemVersionString, at: Date(), network: network,
            config: configName ?? "bundled",
            modelFiles: fileSizes(models), loads: loads, requests: requests, steps: steps, memoryLoaded: loaded,
            memoryAfterUnload: afterUnload, availableMemoryAtStartBytes: availableAtStart,
            availableMemoryAtEndBytes: Int(os_proc_available_memory()), failures: failures
        )
        let folder = documents.appending(path: "SummitCoreBench", directoryHint: .isDirectory)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let file = folder.appending(path: output ?? "\(kind.rawValue)-report.json")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        encoder.dateEncodingStrategy = .iso8601
        encoder.keyEncodingStrategy = .convertToSnakeCase
        try encoder.encode(report).write(to: file, options: .atomic)
        return file
    }

    private static func machine() -> String {
        var value = utsname()
        guard uname(&value) == 0 else { return "unknown" }
        return withUnsafeBytes(of: &value.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
    }

    private static func fileSizes(_ folder: URL) -> [String: Int] {
        var sizes: [String: Int] = [:]
        let keys: [URLResourceKey] = [.fileSizeKey, .isRegularFileKey]
        guard let walker = FileManager.default.enumerator(at: folder, includingPropertiesForKeys: keys) else { return [:] }
        for case let url as URL in walker {
            guard let values = try? url.resourceValues(forKeys: Set(keys)), values.isRegularFile == true,
                  let size = values.fileSize, size > 1_000_000 else { continue }
            sizes[String(url.path.dropFirst(folder.path.count + 1))] = size
        }
        return sizes
    }

    private static func networkState() async -> String {
        final class Once: @unchecked Sendable { var done = false }
        let once = Once()
        return await withCheckedContinuation { continuation in
            let monitor = NWPathMonitor()
            monitor.pathUpdateHandler = { path in
                guard !once.done else { return }
                once.done = true
                monitor.cancel()
                let kinds = path.availableInterfaces.map { "\($0.type)" }.joined(separator: ",")
                continuation.resume(returning: "\(path.status)" + (kinds.isEmpty ? "" : ": \(kinds)"))
            }
            monitor.start(queue: DispatchQueue(label: "SummitCoreBench.network"))
        }
    }
}

/// Saved prefixes must not change answers. Qwen3.5's linear-attention state is updated in place, so a snapshot
/// that shares its arrays with the live cache would be corrupted by the first request that restores it. One
/// manager answers several different requests in a row from each role's snapshot; each request is then answered
/// again by a fresh manager, as its first request (no snapshot), and the two outputs are compared.
enum SnapshotCheck {
    struct Row: Codable {
        let role: String
        let input: String
        let withSnapshot: String
        let reusedTokens: Int
        let fresh: String
        let identical: Bool
    }

    struct Report: Codable {
        let kind: String
        let engine: String
        let base: String
        let machine: String
        let at: Date
        let rows: [Row]
        let identical: Int
        let total: Int
    }

    static let cases: [(role: ModelRole, inputs: [String])] = [
        (.router, ["fly to the hornli hut", "my friend fell into a crevasse he is not responding",
                   "whats the avalanche danger at the hornli hut", "tell me a joke", "zeig mir die lawinengefahr"]),
        (.controller, ["fly to the hornli hut and show the slopes", "zoom out", "hide the slope layer",
                       "show me the hornli ridge route", "take me to zermatt avoiding steep slopes"]),
    ]

    static func run(engine kind: EngineKind, output: String?, configName: String?) async throws -> URL {
        let models = URL.documentsDirectory.appending(path: "SummitCoreModels", directoryHint: .isDirectory)
        let repo = Bundle.main.resourceURL!.appending(path: "Repo", directoryHint: .isDirectory)
        let resources = SummitResources(root: repo, modelsDirectory: models)
        let config = try ModelConfig.load(from: configName.map { models.appending(path: $0) }
                                              ?? repo.appending(path: "Config/summit-models.json"))
        let schema = try resources.loadSchema()
        let catalog = try resources.loadCatalog()

        func prompt(_ role: ModelRole, _ input: String) throws -> String {
            if role == .router {
                return PromptBuilder.render(system: try resources.text(catalog.router.promptPath), user: input)
            }
            let spec = catalog.specialists[role]!
            return PromptBuilder.render(system: try resources.text(spec.promptPath), user: input,
                                        tools: try schema.definitions(for: spec.tools))
        }
        func answer(_ manager: ModelManager, _ role: ModelRole, _ input: String) async throws -> GenerationResult {
            try await manager.generate(GenerationRequest(role: role, prompt: try prompt(role, input), maxTokens: 128))
        }

        // 1. One manager: the first input of each role makes its snapshot, the rest restore it, in a row.
        var withSnapshot: [String: (text: String, reused: Int)] = [:]
        let shared = try SummitEngines.makeManager(config: config, modelsDirectory: models, engine: kind)
        for item in cases {
            for input in item.inputs {
                let result = try await answer(shared, item.role, input)
                withSnapshot["\(item.role.rawValue)|\(input)"] = (result.text, result.metrics?.reusedPromptTokens ?? 0)
            }
        }
        await shared.unloadAll()

        // 2. Each input again as the first request of a fresh manager: no snapshot exists yet.
        var rows: [Row] = []
        for item in cases {
            for input in item.inputs {
                let fresh = try SummitEngines.makeManager(config: config, modelsDirectory: models, engine: kind)
                let result = try await answer(fresh, item.role, input)
                await fresh.unloadAll()
                let saved = withSnapshot["\(item.role.rawValue)|\(input)"]!
                rows.append(Row(role: item.role.rawValue, input: input, withSnapshot: saved.text,
                                reusedTokens: saved.reused, fresh: result.text, identical: saved.text == result.text))
            }
        }
        var machine = utsname()
        uname(&machine)
        let name = withUnsafeBytes(of: &machine.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
        let report = Report(kind: "summitcore_snapshot_check", engine: kind.rawValue,
                            base: (try? config.models(for: kind).textBase) ?? "?", machine: name, at: Date(),
                            rows: rows, identical: rows.filter(\.identical).count, total: rows.count)
        let folder = URL.documentsDirectory.appending(path: "SummitCoreBench", directoryHint: .isDirectory)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let file = folder.appending(path: output ?? "\(kind.rawValue)-snapshot-check.json")
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        encoder.dateEncodingStrategy = .iso8601
        encoder.keyEncodingStrategy = .convertToSnakeCase
        try encoder.encode(report).write(to: file, options: .atomic)
        print("SUMMITCORE snapshot check: \(report.identical)/\(report.total) identical")
        return file
    }
}
