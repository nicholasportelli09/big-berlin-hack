// swift-tools-version:6.0
// SUMMIT backend: everything below the SwiftUI app. Runs on the iPhone; builds and tests on the Mac.
// Two interchangeable inference engines (llama.cpp, MLX Swift) behind one interface; see README.md.
//
// Build and test: `swift build` works for everything; MLX needs its Metal shaders, which only `xcodebuild`
// compiles, so run engine tests with
//   xcodebuild test -scheme SummitCore-Package -destination 'platform=macOS'
import PackageDescription

let package = Package(
    name: "SummitCore",
    platforms: [.iOS(.v18), .macOS(.v15)],
    products: [
        // The app imports only this. Everything else is reachable through it.
        .library(name: "SummitCore", targets: ["SummitCore"]),
        // Mac tool: model status, download, import (`swift run summit-models help`).
        .executable(name: "summit-models", targets: ["summit-models"]),
    ],
    dependencies: [
        .package(url: "https://github.com/ml-explore/mlx-swift-lm", exact: "3.33.0"),
        .package(url: "https://github.com/huggingface/swift-transformers", .upToNextMinor(from: "1.3.0")),
    ],
    targets: [
        // Shared types: tool calls, the tool schema (shared/tools.json), specialists, app actions, data paths.
        .target(name: "SummitContract"),
        // Engine-neutral inference: the engine interface, model manager, model store + downloader, config,
        // prompt builder, output parser, grammar builder, router, metrics.
        .target(name: "SummitInference", dependencies: ["SummitContract"]),
        // Engine 1: llama.cpp (GGUF). Same build as ~/summit-assets/ios/spm-prefetch (b12816).
        .binaryTarget(
            name: "llama",
            url: "https://github.com/ggml-org/llama.cpp/releases/download/b12816/llama-b12816-xcframework.zip",
            checksum: "eb389a5f60b38b08cf0057e6008fb934910b513ec3906597cd5f04b071bf8e20"
        ),
        .target(name: "SummitLlama", dependencies: ["SummitInference", "llama"]),
        // Engine 2: MLX Swift (MLX safetensors).
        .target(
            name: "SummitMLX",
            dependencies: [
                "SummitInference",
                .product(name: "MLXLLM", package: "mlx-swift-lm"),
                .product(name: "MLXVLM", package: "mlx-swift-lm"),
                .product(name: "MLXLMCommon", package: "mlx-swift-lm"),
                .product(name: "Tokenizers", package: "swift-transformers"),
            ]
        ),
        .executableTarget(name: "summit-models", dependencies: ["SummitInference"]),
        // Speech in (WhisperKit / Kroko) and speech out (Gradium Phonon offline, Gradium API online).
        .target(name: "SummitVoice", dependencies: ["SummitContract"]),
        // Local tools the models call: map, GPS, terrain, SLF bulletin, knowledge packs, emergency report.
        .target(name: "SummitTools", dependencies: ["SummitContract"]),
        // Photo -> description interface and the vision interpreter's input.
        .target(name: "SummitVision", dependencies: ["SummitContract"]),
        // Online partners, used only with signal: Tavily (research cache), Vonage (send reports).
        .target(name: "SummitPartners", dependencies: ["SummitContract"]),
        // Umbrella + the engine factory (picks llama.cpp or MLX from configuration).
        .target(
            name: "SummitCore",
            dependencies: ["SummitContract", "SummitInference", "SummitLlama", "SummitMLX", "SummitVoice",
                           "SummitTools", "SummitVision", "SummitPartners"]
        ),
        .testTarget(
            name: "SummitCoreTests",
            dependencies: ["SummitContract", "SummitInference", "SummitTools"],
            resources: [.copy("Fixtures")]
        ),
        // Real-model tests, one target per engine so each builds and runs on its own. They skip themselves when
        // the model files are not on the machine (SUMMIT_MODELS_DIR, default ~/summit-assets/models/summit).
        .testTarget(name: "SummitLlamaTests", dependencies: ["SummitLlama", "SummitInference", "SummitContract"]),
        .testTarget(name: "SummitMLXTests", dependencies: ["SummitMLX", "SummitInference", "SummitContract"]),
        // Engine selection through configuration (builds both engines).
        .testTarget(name: "SummitEngineTests", dependencies: ["SummitCore"]),
    ]
)
