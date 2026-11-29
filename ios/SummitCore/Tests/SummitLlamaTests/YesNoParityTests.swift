import Foundation
import SummitContract
import SummitInference
import SummitLlama
import Testing

/// The yes/no photo check on the real 0.8B describer through SummitCore's llama.cpp, on the ship pack's 25 test
/// photos (`~/summit-assets/hazard-photos`, Wikimedia, never in git). Compares every P(yes) and class with the
/// pack's `expected_test25.json` (Pillow + llama-server b12359 on this Mac). Runs only with
/// `SUMMIT_YESNO_PARITY=1` (`TEST_RUNNER_SUMMIT_YESNO_PARITY=1` through xcodebuild), ~15 s. Report:
/// `.build/engine-reports/yesno-parity.txt` (+ `.json`).
///
/// Measured 29 Nov: 24/25 classes at both points; the other photo is a tie in the pack itself (serac 0.339 vs
/// crevasse 0.335). P(yes) within 0.135: the app decodes the source JPEG with ImageIO, the reference with
/// libjpeg-turbo (Pillow); every step after decoding is pixel-exact (`ReferenceImage`), and fed Pillow's decoded
/// pixels the same steps give the pack's P(yes) within 0.002. llama.cpp b12816 vs b12359 adds ~0.003.
@Suite(.serialized) struct YesNoParityTests {
    static let photos = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_HAZARD_PHOTOS"]
        ?? NSHomeDirectory() + "/summit-assets/hazard-photos")
    static let enabled = ProcessInfo.processInfo.environment["SUMMIT_YESNO_PARITY"] == "1"
        && Paths.present("qwen3.5-0.8b-gguf-q8") && Paths.present("qwen3.5-0.8b-gguf-mmproj")
        && FileManager.default.fileExists(atPath: photos.appending(path: "manifest.csv").path)

    struct Expected: Decodable {
        struct Row: Decodable {
            struct Point: Decodable { let `class`: String }
            let file: String
            let true_class: String
            let p_yes: [String: Double]
            let expected: [String: Point]
        }
        let photos: [Row]
    }

    static func engine() async throws -> LlamaEngine {
        let engine = LlamaEngine()
        _ = try await engine.load(ModelFiles(model: try Paths.store.url(of: "qwen3.5-0.8b-gguf-q8"),
                                             projector: try Paths.store.url(of: "qwen3.5-0.8b-gguf-mmproj"),
                                             vision: true))
        return engine
    }

    @Test(.enabled(if: enabled))
    func twentyFivePhotosMatchThePack() async throws {
        let check = try YesNoPhotoCheck(resources: Paths.resources)
        let rows = try JSONDecoder().decode(Expected.self,
                                            from: Data(contentsOf: Paths.fixture("yesno_expected_test25.json"))).photos
        let engine = try await Self.engine()
        var lines: [String] = []
        var measured: [[String: Any]] = []
        var strictMatches = 0, defaultMatches = 0, maxDelta = 0.0, seconds: [Double] = []
        for row in rows {
            let photo = try Data(contentsOf: Self.photos.appending(path: row.file))
            let clock = ContinuousClock.now
            let output = try await engine.answerYesNo(check.request(image: photo))
            let strict = try check.decide(answers: output.answers, point: "strict")
            let elapsed = ContinuousClock.now - clock
            let s = Double(elapsed.components.seconds) + Double(elapsed.components.attoseconds) / 1e18
            seconds.append(s)
            let byDefault = try check.decide(answers: output.answers, point: "default")
            let deltas = check.classes.map { abs((strict.pYes[$0] ?? 0.5) - (row.p_yes[$0] ?? 0.5)) }
            let delta = deltas.max() ?? 0
            maxDelta = max(maxDelta, delta)
            let wantStrict = row.expected["strict"]?.class ?? "?", wantDefault = row.expected["default"]?.class ?? "?"
            if strict.hazard == wantStrict { strictMatches += 1 }
            if byDefault.hazard == wantDefault { defaultMatches += 1 }
            let worst = check.classes[deltas.firstIndex(of: delta) ?? 0]
            lines.append(String(format: "%@ %-48@ strict %-16@ (pack %-16@) default %-16@ (pack %-16@) max|dP| %.4f (%@) %.2f s, image %d ms, questions %@ ms",
                                strict.hazard == wantStrict && byDefault.hazard == wantDefault ? "ok  " : "DIFF",
                                row.file, strict.hazard, wantStrict, byDefault.hazard, wantDefault, delta, worst, s,
                                output.imageMilliseconds,
                                output.questionMilliseconds.map(String.init).joined(separator: "/")))
            measured.append(["file": row.file, "p_yes": strict.pYes, "strict": strict.hazard,
                             "default": byDefault.hazard, "seconds": s, "image_ms": output.imageMilliseconds,
                             "image_tokens": output.imageTokens, "question_ms": output.questionMilliseconds,
                             "probs": strict.probabilities])
        }
        await engine.unload()
        let sorted = seconds.sorted()
        let median = sorted[sorted.count / 2]
        let summary = """
        yes/no photo check, SummitCore llama.cpp b12816 vs the ship pack (llama-server b12359), 25 test photos
        strict: \(strictMatches)/25 classes match, default: \(defaultMatches)/25; max |P(yes) - pack| \(String(format: "%.4f", maxDelta))
        time per photo (9 questions, after load): median \(String(format: "%.2f", median)) s, mean \(String(format: "%.2f", seconds.reduce(0, +) / Double(seconds.count))) s, first \(String(format: "%.2f", seconds[0])) s, max \(String(format: "%.2f", sorted.last ?? 0)) s
        """
        let report = ([summary] + lines).joined(separator: "\n")
        try Paths.save(report, as: "yesno-parity")
        let json = try JSONSerialization.data(withJSONObject: measured, options: [.prettyPrinted, .sortedKeys])
        try json.write(to: Paths.package.appending(path: ".build/engine-reports/yesno-parity.json"))
        print(report)
        // A class may differ only where the pack's own decision is a near tie (top two within 0.05).
        for (row, m) in zip(rows, measured) {
            let ranked = try check.decide(pYes: row.p_yes, point: "strict").probabilities.values.sorted(by: >)
            let tie = ranked.count > 1 && ranked[0] - ranked[1] < 0.05
            #expect(tie || (m["strict"] as? String) == row.expected["strict"]?.class, "\(row.file)")
            #expect(tie || (m["default"] as? String) == row.expected["default"]?.class, "\(row.file)")
        }
        #expect(strictMatches >= 24 && defaultMatches >= 24, "\(report)")
        #expect(maxDelta < 0.2, "\(report)")
    }

    /// Restoring the saved image state must give exactly what reading the image freshly gives: the same question
    /// asked first (fresh) and second (restored) has the same answer scores.
    @Test(.enabled(if: enabled))
    func restoredImageStateMatchesAFreshOne() async throws {
        let check = try YesNoPhotoCheck(resources: Paths.resources)
        let engine = try await Self.engine()
        let photo = try Data(contentsOf: Self.photos.appending(path: "crevasse/gorner_open_crevasses.jpg"))
        let q = check.questions.map(\.text)
        let request = YesNoRequest(image: photo, questions: [q[3], q[0], q[3]], topCount: 20, longestSide: 512,
                                   jpegQuality: 90)
        let output = try await engine.answerYesNo(request)
        await engine.unload()
        let fresh = output.answers[0], restored = output.answers[2]
        print("fresh: \(fresh.prefix(4))\nrestored: \(restored.prefix(4))")
        #expect(fresh.map(\.text) == restored.map(\.text))
        for (a, b) in zip(fresh, restored) { #expect(abs(a.probability - b.probability) < 1e-6) }
        #expect(YesNoPhotoCheck.pYes(fresh) == YesNoPhotoCheck.pYes(restored))
    }
}
