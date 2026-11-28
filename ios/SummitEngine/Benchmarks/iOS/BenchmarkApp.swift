import Foundation
import Network
import SummitEngine
import SwiftUI

@main
struct BenchmarkApp: App {
    var body: some Scene {
        WindowGroup {
            BenchmarkScreen()
        }
    }
}

private struct BenchmarkScreen: View {
    @State private var running = false
    @State private var startedAutomatically = false
    @State private var status = "Ready"

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Text("SUMMIT Engine Benchmark")
                .font(.title.bold())
            Text(status)
                .accessibilityIdentifier("benchmark-status")
            Button("Run benchmark") { Task { await run(exitWhenDone: false) } }
                .buttonStyle(.borderedProminent)
                .disabled(running)
        }
        .padding()
        .task {
            if !startedAutomatically && ProcessInfo.processInfo.arguments.contains("-summit-benchmark") {
                startedAutomatically = true
                await run(exitWhenDone: true)
            }
        }
    }

    /// Launch arguments: -summit-benchmark runs at launch and exits when done; -summit-manifest <file> picks a
    /// manifest in the suite (default benchmark.json); -summit-output <file> names the result (default
    /// summit-iphone-benchmark.jsonl).
    @MainActor
    private func run(exitWhenDone: Bool) async {
        guard !running else { return }
        running = true
        status = "Running model suite…"
        defer { running = false }
        let arguments = ProcessInfo.processInfo.arguments
        func argument(_ name: String) -> String? {
            arguments.firstIndex(of: name).flatMap { $0 + 1 < arguments.count ? arguments[$0 + 1] : nil }
        }
        let directory = URL.documentsDirectory.appendingPathComponent("SummitBenchmark", isDirectory: true)
        let manifest = argument("-summit-manifest") ?? "benchmark.json"
        let outputName = argument("-summit-output") ?? "summit-iphone-benchmark.jsonl"
        let output = directory.appendingPathComponent(outputName)
        let network = await NetworkSnapshot.current()
        print("SUMMIT network before run: \(network)")
        var code: Int32 = 0
        do {
            let report = try await SummitBenchmark.runSuite(in: directory, manifest: manifest)
            try report.writeJSONL(to: output)
            try Data(#"{"network_before_run":"\#(network)","manifest":"\#(manifest)"}"#.utf8 + [10])
                .write(to: output.deletingPathExtension().appendingPathExtension("run-info.json"), options: .atomic)
            let count = report.requests.count
            let failed = report.total.failedRequests
            status = "Saved \(count) requests (\(failed) failed) to \(outputName)."
            print("SUMMIT \(status) load \(Int(report.total.loadMs)) ms, peak footprint "
                + "\(report.total.peakPhysFootprintBytes ?? 0) B, exact match \(report.total.exactMatch ?? -1)")
        } catch {
            status = error.localizedDescription
            print("SUMMIT benchmark failed: \(error.localizedDescription)")
            code = 1
        }
        if exitWhenDone { exit(code) }
    }
}

private enum NetworkSnapshot {
    /// The interfaces the system reports as usable, for example "satisfied: wifi" or "unsatisfied".
    static func current() async -> String {
        final class Once: @unchecked Sendable { var done = false }
        let once = Once()
        return await withCheckedContinuation { continuation in
            let monitor = NWPathMonitor()
            // The handler runs on this serial queue, so `once` needs no lock.
            monitor.pathUpdateHandler = { path in
                guard !once.done else { return }
                once.done = true
                monitor.cancel()
                let kinds = path.availableInterfaces.map { "\($0.type)" }.joined(separator: ",")
                continuation.resume(returning: "\(path.status)" + (kinds.isEmpty ? "" : ": \(kinds)"))
            }
            monitor.start(queue: DispatchQueue(label: "SummitBench.network"))
        }
    }
}
