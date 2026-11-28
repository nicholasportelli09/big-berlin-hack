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
            Button("Run benchmark") { Task { await run() } }
                .buttonStyle(.borderedProminent)
                .disabled(running)
        }
        .padding()
        .task {
            if !startedAutomatically && ProcessInfo.processInfo.arguments.contains("-summit-benchmark") {
                startedAutomatically = true
                await run()
            }
        }
    }

    @MainActor
    private func run() async {
        guard !running else { return }
        running = true
        status = "Running model suite…"
        defer { running = false }
        let directory = URL.documentsDirectory.appendingPathComponent("SummitBenchmark", isDirectory: true)
        let output = directory.appendingPathComponent("summit-iphone-benchmark.jsonl")
        do {
            let report = try await SummitBenchmark.runSuite(in: directory)
            try report.writeJSONL(to: output)
            let count = report.requests.count
            let failed = report.total.failedRequests
            status = "Saved \(count) requests (\(failed) failed)."
        } catch {
            status = error.localizedDescription
        }
    }
}
