import Foundation
import SummitEngine

@main
struct SummitBench {
    static func main() async throws {
        guard CommandLine.arguments.count == 2 else {
            FileHandle.standardError.write(Data("Usage: SummitBench <directory containing benchmark.json>\n".utf8))
            Foundation.exit(64)
        }
        let directory = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let report = try await SummitBenchmark.runSuite(in: directory)
        FileHandle.standardOutput.write(try report.jsonLine())
        if report.total.failedRequests > 0 { Foundation.exit(1) }
    }
}
