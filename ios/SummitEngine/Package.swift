// swift-tools-version: 6.0
import Foundation
import PackageDescription

let frameworkPath = "Vendor/llama.xcframework"
let framework = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
    .appendingPathComponent(frameworkPath)
var targets: [Target] = []
var engineDependencies: [Target.Dependency] = []
if FileManager.default.fileExists(atPath: framework.appendingPathComponent("Info.plist").path) {
    targets.append(.binaryTarget(name: "llama", path: frameworkPath))
    engineDependencies.append("llama")
} else if ProcessInfo.processInfo.environment["SUMMIT_USE_LOCAL_LLAMA"] == "1" {
    // Opt-in for development with an existing macOS llama.cpp installation.
    targets.append(.systemLibrary(name: "CLlamaLocal", pkgConfig: "llama"))
    engineDependencies.append(.target(name: "CLlamaLocal", condition: .when(platforms: [.macOS])))
}

targets.append(.target(
    name: "SummitEngine",
    dependencies: engineDependencies,
    resources: [.copy("Resources/Contract")]
))
targets.append(.executableTarget(name: "SummitBench", dependencies: ["SummitEngine"]))
targets.append(.testTarget(name: "SummitEngineTests", dependencies: ["SummitEngine"], resources: [.copy("Fixtures")]))

let package = Package(
    name: "SummitEngine",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "SummitEngine", targets: ["SummitEngine"]),
        .executable(name: "SummitBench", targets: ["SummitBench"])
    ],
    targets: targets
)
