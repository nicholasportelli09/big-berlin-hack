import Foundation
import SummitCore
import Testing

/// Switching engines is configuration only: the same call builds either engine, and the router code is the same.
@Suite struct EngineSelection {
    static let package = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent()
    static let config = try! ModelConfig.load(from: package.appending(path: "Config/summit-models.json"))
    static let models = FileManager.default.temporaryDirectory.appending(path: "summit-empty-models")

    @Test(arguments: [("llama.cpp", EngineKind.llamaCpp), ("mlx", EngineKind.mlx)])
    func environmentPicksTheEngine(_ value: String, _ expected: EngineKind) throws {
        let manager = try SummitEngines.makeManager(config: Self.config, modelsDirectory: Self.models,
                                                    environment: ["SUMMIT_ENGINE": value])
        #expect(manager.engineKind == expected)
        #expect(SummitEngines.makeEngine(expected).kind == expected)
    }

    @Test func configFileDecidesWithoutOverride() throws {
        var config = Self.config
        for kind in EngineKind.allCases {
            config.engine = kind
            #expect(try SummitEngines.makeManager(config: config, modelsDirectory: Self.models, environment: [:])
                .engineKind == kind)
        }
    }

    @Test func capabilitiesDifferOnlyWhereTheEnginesDo() {
        let llama = SummitEngines.makeEngine(.llamaCpp).capabilities
        let mlx = SummitEngines.makeEngine(.mlx).capabilities
        #expect(llama.vision && mlx.vision)
        #expect(llama.runtimeAdapters && mlx.runtimeAdapters)
        #expect(llama.constrainedDecoding && !mlx.constrainedDecoding)
    }
}
