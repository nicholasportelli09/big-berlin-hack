import Foundation
import SummitEngine

@main
struct SummitBench {
    static func main() async throws {
        let arguments = CommandLine.arguments
        guard (2...3).contains(arguments.count) else {
            FileHandle.standardError.write(Data(
                "Usage: SummitBench <suite directory> [manifest, default benchmark.json]\n".utf8
            ))
            Foundation.exit(64)
        }
        let directory = URL(fileURLWithPath: arguments[1], isDirectory: true)
        let manifest = arguments.count == 3 ? arguments[2] : "benchmark.json"
        let report = try await SummitBenchmark.runSuite(in: directory, manifest: manifest)
        FileHandle.standardOutput.write(try report.jsonLine())
        if report.total.failedRequests > 0 { Foundation.exit(1) }
    }
}
