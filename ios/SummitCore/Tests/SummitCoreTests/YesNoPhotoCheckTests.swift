import Foundation
import Testing
@testable import SummitInference
import SummitContract

/// The yes/no photo check's math and switch, on fixed inputs (no model). Expected values come from the ship pack's
/// `reference.py` (vision-data 2e462ac); `Fixtures/yesno_expected_test25.json` is the pack's `expected_test25.json`.
@Suite struct YesNoPhotoCheckTests {
    let check = try! YesNoPhotoCheck(resources: resources)

    @Test func shippedPackLoads() {
        #expect(check.version == "yesno-0.8B-2026-11-29")
        #expect(check.classes == ["crevasse", "serac_icefall", "cornice", "avalanche_debris", "rockfall",
                                  "glacier_stream", "whiteout_fog", "loose_moraine", "none"])
        #expect(check.questions.map(\.hazard) == check.classes)
        #expect(check.questions[0].text
            == "Does this photo show a crevasse (a crack or slot in glacier ice or snow)? Answer yes or no.")
        #expect(check.weights.count == 10 && check.weights.allSatisfy { $0.count == 9 })
        #expect(check.noneMin == ["default": 0.5, "strict": 0.94])
        #expect(check.longestSide == 512 && check.jpegQuality == 90 && check.topCount == 20)
        let request = check.request(image: Data([1, 2, 3]))
        #expect(request.questions.count == 9 && request.topCount == 20 && request.longestSide == 512)
    }

    @Test func pYesReadsYesAndNoInAnySpelling() {
        let top = [AnswerToken(text: "Yes", probability: 0.6), AnswerToken(text: " yes", probability: 0.1),
                   AnswerToken(text: "No", probability: 0.2), AnswerToken(text: "no\n", probability: 0.05),
                   AnswerToken(text: "Yes.", probability: 0.03), AnswerToken(text: "maybe", probability: 0.02)]
        #expect(YesNoPhotoCheck.pYes(top) == 0.7368)   // 0.7 / 0.95, rounded to 4 decimals
        #expect(YesNoPhotoCheck.pYes([AnswerToken(text: "YES", probability: 0.9)]) == 1)
        #expect(YesNoPhotoCheck.pYes([AnswerToken(text: " NO ", probability: 0.4)]) == 0)
        // Neither answer is likely: no information, 0.5.
        let neither = [AnswerToken(text: "The", probability: 0.9), AnswerToken(text: "yes", probability: 0.03),
                       AnswerToken(text: "no", probability: 0.01)]
        #expect(YesNoPhotoCheck.pYes(neither) == 0.5)
        #expect(YesNoPhotoCheck.pYes([]) == 0.5)
    }

    @Test func calibrationAndRuleOnFixedInputs() throws {
        func p(_ base: Double, _ overrides: [String: Double]) -> [String: Double] {
            var out = Dictionary(uniqueKeysWithValues: check.classes.map { ($0, base) })
            for (k, v) in overrides { out[k] = v }
            return out
        }
        // Every answer 0.5: the bias alone decides.
        let half = try check.decide(pYes: p(0.5, [:]), point: "strict")
        #expect(half.hazard == "crevasse")
        #expect(abs(half.probabilities["crevasse"]! - 0.159529) < 1e-6)
        #expect(abs(half.probabilities["none"]! - 0.106673) < 1e-6)
        // A clear "no hazard" (P 0.80): kept at the default point, not at the strict one (needs 0.94), which names
        // the likeliest hazard instead.
        let clear = p(0.02, ["none": 0.98])
        let atDefault = try check.decide(pYes: clear, point: "default")
        let atStrict = try check.decide(pYes: clear, point: "strict")
        #expect(atDefault.hazard == "none" && atStrict.hazard == "avalanche_debris")
        #expect(abs(atStrict.probabilities["none"]! - 0.803989) < 1e-6)
        #expect(abs(atStrict.probabilities["avalanche_debris"]! - 0.17294) < 1e-5)
        #expect(abs(atStrict.probabilities.values.reduce(0, +) - 1) < 1e-12)
        // A clear crevasse.
        let crevasse = try check.decide(pYes: p(0.1, ["crevasse": 0.9]), point: "strict")
        #expect(crevasse.hazard == "crevasse" && abs(crevasse.probabilities["crevasse"]! - 0.898357) < 1e-6)
        // P(yes) 0 and 1 are clamped to 1e-4 / 1 - 1e-4 (finite logits).
        let extreme = try check.decide(pYes: p(0, ["none": 1]), point: "default")
        let finite = extreme.probabilities.values.allSatisfy { $0.isFinite }
        #expect(finite)
    }

    @Test func answersBecomePYesInQuestionOrder() throws {
        // "no" to every hazard and a firm "yes" to "no hazard": the default point keeps none.
        var answers = Array(repeating: [AnswerToken(text: "No", probability: 0.97),
                                        AnswerToken(text: "Yes", probability: 0.02)], count: 8)
        answers.append([AnswerToken(text: "Yes", probability: 0.98), AnswerToken(text: "No", probability: 0.01)])
        let d = try check.decide(answers: answers, point: "default")
        #expect(d.pYes["crevasse"] == 0.0202 && d.pYes["none"] == 0.9899)
        #expect(d.hazard == "none")
        #expect(throws: YesNoPhotoCheck.PackError.answers(expected: 9, got: 8)) {
            try check.decide(answers: Array(answers.prefix(8)), point: "default")
        }
        #expect(throws: YesNoPhotoCheck.PackError.unknownPoint("loose")) {
            try check.decide(answers: answers, point: "loose")
        }
    }

    /// Decision parity (ship pack README, step 5): the stored P(yes) of the 25 test photos give exactly the
    /// pack's classes, and its class probabilities, at both operating points.
    @Test func decisionParityWithTheShipPack() throws {
        struct Expected: Decodable {
            struct Row: Decodable {
                struct Point: Decodable { let `class`: String; let description: String; let probs: [String: Double] }
                let file: String
                let p_yes: [String: Double]
                let expected: [String: Point]
            }
            let photos: [Row]
        }
        let data = try Data(contentsOf: packageRoot.appending(path: "Tests/SummitCoreTests/Fixtures/yesno_expected_test25.json"))
        let rows = try JSONDecoder().decode(Expected.self, from: data).photos
        #expect(rows.count == 25)
        var matched = 0
        for row in rows {
            for point in ["default", "strict"] {
                let want = try #require(row.expected[point])
                let got = try check.decide(pYes: row.p_yes, point: point)
                #expect(got.hazard == want.class, "\(row.file) at \(point)")
                #expect(check.description(of: got.hazard) == want.description, "\(row.file)")
                for (hazard, prob) in want.probs {
                    #expect(abs(got.probabilities[hazard]! - prob) <= 0.00005 + 1e-12, "\(row.file) \(hazard)")
                }
                if got.hazard == want.class { matched += 1 }
            }
        }
        #expect(matched == 50)
    }

    @Test func describerLinesAreWhatTheInterpreterReads() {
        #expect(check.description(of: "crevasse")
            == "ground: glacier ice and snow\nshapes: a crack or slot in the snow or ice\npeople: none")
        #expect(check.description(of: "none") == "ground: snow and rock\nshapes: none\npeople: none")
        #expect(check.hazardIDs["serac_icefall"] == "icefall_serac")
        // Team rule: the app never says these words.
        for hazard in check.classes {
            let text = check.description(of: hazard).lowercased()
            #expect(!["safe", "safely", "safety"].contains { text.contains($0) }, "\(hazard)")
        }
    }

    // MARK: The switch

    /// The team switched it on for llama.cpp (main's decision 29 Nov 11:27: STRICT ships); MLX keeps the describer.
    @Test func theSwitchShipsOnForLlamaAndIsOneValue() throws {
        #expect(modelConfig.engines["llama.cpp"]?.vision?.photoCheck == "yesno_strict")
        #expect(modelConfig.photoCheck(for: .llamaCpp, environment: [:]) == .yesNoStrict)
        #expect(modelConfig.photoCheck(for: .mlx, environment: [:]) == .describer)
        var on = modelConfig
        on.engines["llama.cpp"]?.vision?.photoCheck = "yesno_strict"
        #expect(on.photoCheck(for: .llamaCpp, environment: [:]) == .yesNoStrict)
        #expect(PhotoCheck.yesNoStrict.operatingPoint == "strict")
        #expect(PhotoCheck.yesNoDefault.operatingPoint == "default")
        #expect(PhotoCheck.describer.operatingPoint == nil)
        // The environment wins when it names a known check; a typo anywhere means the describer, never a crash.
        #expect(modelConfig.photoCheck(for: .llamaCpp, environment: ["SUMMIT_PHOTO_CHECK": "yesno_strict"])
            == .yesNoStrict)
        #expect(on.photoCheck(for: .llamaCpp, environment: ["SUMMIT_PHOTO_CHECK": "describer"]) == .describer)
        #expect(on.photoCheck(for: .llamaCpp, environment: ["SUMMIT_PHOTO_CHECK": "strict"]) == .yesNoStrict)
        var typo = modelConfig
        typo.engines["llama.cpp"]?.vision?.photoCheck = "yes-no"
        #expect(typo.photoCheck(for: .llamaCpp, environment: [:]) == .describer)
        try typo.validate()
    }

    /// The app's bundle gets the config re-encoded from `ModelConfig` (`AppAssets.build`): the switch must survive.
    @Test func theSwitchSurvivesTheBundleCopy() throws {
        var on = modelConfig
        on.engines["llama.cpp"]?.vision?.photoCheck = "yesno_strict"
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        let text = String(decoding: try encoder.encode(on), as: UTF8.self)
        #expect(text.contains("\"photo_check\" : \"yesno_strict\""))
        let back = try JSONDecoder().decode(ModelConfig.self, from: Data(text.utf8))
        #expect(back.photoCheck(for: .llamaCpp, environment: [:]) == .yesNoStrict)
        #expect(back == on)
    }

    // MARK: The manager

    final class YesNoEngine: InferenceEngine, @unchecked Sendable {
        let kind = EngineKind.llamaCpp
        let capabilities = EngineCapabilities(vision: true, runtimeAdapters: true, constrainedDecoding: false)
        private let lock = NSLock()
        private var _log: [String] = []
        var log: [String] { lock.withLock { _log } }
        func load(_ files: ModelFiles) async throws -> LoadReport {
            lock.withLock { _log.append("load:\(files.model.lastPathComponent):\(files.projector?.lastPathComponent ?? "-")") }
            return LoadReport(engine: kind, model: files.model.lastPathComponent, milliseconds: 1, memory: .process())
        }
        func unload() async {}
        func setAdapter(_ adapter: URL?) async throws {}
        func generate(_ request: EngineRequest) async throws -> EngineOutput { throw EngineError.noModelLoaded }
        func memory() async -> MemorySnapshot { .process() }
        func answerYesNo(_ request: YesNoRequest) async throws -> YesNoOutput {
            lock.withLock { _log.append("yesno:\(request.questions.count):\(request.longestSide)") }
            let yes = [AnswerToken(text: "Yes", probability: 0.9), AnswerToken(text: "No", probability: 0.1)]
            return YesNoOutput(answers: Array(repeating: yes, count: request.questions.count), imageTokens: 192,
                               imageMilliseconds: 1, questionMilliseconds: [], totalMilliseconds: 2)
        }
    }

    @Test func managerAsksTheVisionModelAndOtherEnginesSayUnsupported() async throws {
        let store = try tempStore(engine: .llamaCpp, present: ["qwen3.5-0.8b-gguf-q8", "qwen3.5-0.8b-gguf-mmproj"])
        let engine = YesNoEngine()
        let manager = ModelManager(engineKind: .llamaCpp, config: modelConfig, store: store, makeEngine: { engine })
        let output = try await manager.answerYesNo(check.request(image: Data([0])))
        #expect(output.answers.count == 9)
        #expect(engine.log == ["load:Qwen3.5-0.8B-Q8_0.gguf:mmproj-Qwen3.5-0.8B-F16.gguf", "yesno:9:512"])
        _ = try await manager.answerYesNo(check.request(image: Data([0])))
        #expect(engine.log.filter { $0.hasPrefix("load") }.count == 1)   // loaded once, kept like the describer
        #expect(manager.photoCheck(environment: [:]) == .yesNoStrict)   // the shipped config (STRICT on)

        let plain = ModelManager(engineKind: .llamaCpp, config: modelConfig, store: store,
                                 makeEngine: { FakeEngine(kind: .llamaCpp) })
        await #expect(throws: EngineError.unsupported("yes/no questions on llama.cpp")) {
            try await plain.answerYesNo(check.request(image: Data([0])))
        }
    }

    @Test func yesNoPictureIsShrunkAsPillowDoes() throws {
        // Pillow's thumbnail sizes for the 25 test photos' shapes (1024 wide) and an iPhone photo.
        #expect(ImagePreparation.thumbnailSize(width: 1024, height: 768, side: 512) == (512, 384))
        #expect(ImagePreparation.thumbnailSize(width: 1024, height: 577, side: 512) == (512, 289))
        #expect(ImagePreparation.thumbnailSize(width: 1024, height: 575, side: 512) == (512, 288))
        #expect(ImagePreparation.thumbnailSize(width: 1024, height: 1366, side: 512) == (384, 512))
        #expect(ImagePreparation.thumbnailSize(width: 1024, height: 1511, side: 512) == (347, 512))
        #expect(ImagePreparation.thumbnailSize(width: 4032, height: 3024, side: 512) == (512, 384))
        #expect(ImagePreparation.thumbnailSize(width: 300, height: 200, side: 512) == (300, 200))
        let jpeg = try Data(contentsOf: packageRoot.appending(path: "Tests/SummitCoreTests/Fixtures/crevasse.jpg"))
        let picture = try ImagePreparation.yesNoPicture(from: jpeg, longestSide: 512, jpegQuality: 90)
        #expect(max(picture.width, picture.height) == min(512, max(picture.width, picture.height)))
        #expect(picture.pixels.count == picture.width * picture.height * 3)
        let iPhone = try ImagePreparation.yesNoPicture(from: try iPhoneStylePhoto(), longestSide: 512, jpegQuality: 90)
        #expect(iPhone.width == 384 && iPhone.height == 512)   // 4032 x 3024 with EXIF orientation 6: upright
    }
}
