// swift-tools-version:6.0
// SUMMIT backend: everything below the SwiftUI app. Runs on the iPhone; builds and tests on the Mac
// (`swift test`) so every module can be developed without a phone. See ios/SummitCore/README.md.
import PackageDescription

let package = Package(
    name: "SummitCore",
    platforms: [.iOS(.v18), .macOS(.v15)],
    products: [
        // The app imports only this. Everything else is reachable through it.
        .library(name: "SummitCore", targets: ["SummitCore"]),
    ],
    targets: [
        // Shared types: tool calls, the tool schema (shared/tools.json), specialists, app actions, data paths.
        .target(name: "SummitContract"),
        // llama.cpp engine, model manager (one base + LoRA adapters), prompt builder, output parser, router.
        .target(name: "SummitInference", dependencies: ["SummitContract"]),
        // Speech in (WhisperKit / Kroko) and speech out (Gradium Phonon offline, Gradium API online).
        .target(name: "SummitVoice", dependencies: ["SummitContract"]),
        // Local tools the models call: map, GPS, terrain, SLF bulletin, knowledge packs, emergency report.
        .target(name: "SummitTools", dependencies: ["SummitContract"]),
        // On-device photo describer (Qwen3.5-0.8B + mmproj) feeding the vision interpreter.
        .target(name: "SummitVision", dependencies: ["SummitContract"]),
        // Online partners, used only with signal: Tavily (research cache), Vonage (send reports).
        .target(name: "SummitPartners", dependencies: ["SummitContract"]),
        // The orchestrator: input -> ASR -> router -> specialists -> tools -> actions + speech.
        .target(
            name: "SummitCore",
            dependencies: ["SummitContract", "SummitInference", "SummitVoice", "SummitTools",
                           "SummitVision", "SummitPartners"]
        ),
        .testTarget(
            name: "SummitCoreTests",
            dependencies: ["SummitCore", "SummitContract", "SummitInference", "SummitTools"],
            resources: [.copy("Fixtures")]
        ),
    ]
)
