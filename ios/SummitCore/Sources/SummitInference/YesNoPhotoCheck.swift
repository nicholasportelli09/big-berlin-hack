import Foundation
import SummitContract

/// The yes/no photo check (ship pack `yesno-0.8B-2026-11-29`, branch vision-data 2e462ac,
/// `model/specialists/vision/data/ship/`). Instead of one free description, the shipped 0.8B describer answers
/// 9 yes/no questions about the photo (8 hazard classes + "no hazard"); a 10 x 9 calibration turns the answers into
/// one class, and the class's fixed describer lines go to the unchanged vision interpreter.
///
/// The app ships the pack's two small files, byte for byte, in `shared/vision_yesno/`:
/// - `prompts.json`: the 9 questions in order, the image size and JPEG quality, how many answer tokens are read;
/// - `calibration.json`: the class order, the weights, the operating points (`none_min`), the describer lines.
///
/// This type is the pack's `reference.py` in Swift (`pYes`, `decide`, `description`). The engine only reports the
/// most probable first answer tokens per question (`InferenceEngine.answerYesNo`).
public struct YesNoPhotoCheck: Sendable, Equatable {
    public struct Question: Sendable, Equatable {
        /// The class this question asks about (`classes` order).
        public let hazard: String
        public let text: String
    }

    public struct Line: Sendable, Equatable {
        public let ground: String
        public let shapes: String
    }

    public struct Decision: Sendable, Equatable {
        /// The chosen class (a `classes` entry).
        public let hazard: String
        /// Softmax over the classes, before the operating point's rule.
        public let probabilities: [String: Double]
        /// P(yes) per class, as read from the answers.
        public let pYes: [String: Double]
        public let point: String
    }

    public static let folder = "shared/vision_yesno"
    public static let noHazard = "none"

    public let version: String
    public let classes: [String]
    public let questions: [Question]
    /// 10 rows (the 9 logits in `classes` order, then the bias) x 9 columns (`classes`).
    public let weights: [[Double]]
    /// Operating point ("default", "strict") -> the probability "none" needs to stand.
    public let noneMin: [String: Double]
    public let lines: [String: Line]
    /// Class -> the `assess_hazards` hazard id it stands for.
    public let hazardIDs: [String: String]
    public let longestSide: Int
    public let jpegQuality: Int
    /// How many of the most probable first answer tokens are read per question.
    public let topCount: Int

    public enum PackError: Error, Equatable, CustomStringConvertible {
        case malformed(String)
        case unknownPoint(String)
        case answers(expected: Int, got: Int)

        public var description: String {
            switch self {
            case .malformed(let why): return "yes/no pack: \(why)"
            case .unknownPoint(let p): return "yes/no pack has no operating point \(p)"
            case .answers(let expected, let got): return "yes/no check: \(got) answers for \(expected) questions"
            }
        }
    }

    // MARK: Loading

    private struct PromptsFile: Decodable {
        struct Image: Decodable {
            let longestSide: Int
            let jpegQuality: Int
            enum CodingKeys: String, CodingKey { case longestSide = "longest_side", jpegQuality = "jpeg_quality" }
        }
        struct Request: Decodable {
            let topLogprobs: Int
            enum CodingKeys: String, CodingKey { case topLogprobs = "top_logprobs" }
        }
        struct QuestionEntry: Decodable {
            let hazard: String
            let text: String
            enum CodingKeys: String, CodingKey { case hazard = "class", text }
        }
        let image: Image
        let request: Request
        let questions: [QuestionEntry]
    }

    private struct CalibrationFile: Decodable {
        struct Point: Decodable {
            let noneMin: Double
            enum CodingKeys: String, CodingKey { case noneMin = "none_min" }
        }
        struct LineEntry: Decodable {
            let ground: String
            let shapes: String
        }
        let version: String
        let classes: [String]
        let weights: [[Double]]
        let operatingPoints: [String: Point]
        let assessHazardsID: [String: String]
        let describerLine: [String: LineEntry]
        enum CodingKeys: String, CodingKey {
            case version, classes, weights, operatingPoints = "operating_points"
            case assessHazardsID = "assess_hazards_id", describerLine = "describer_line"
        }
    }

    public init(prompts: Data, calibration: Data) throws {
        let p = try JSONDecoder().decode(PromptsFile.self, from: prompts)
        let c = try JSONDecoder().decode(CalibrationFile.self, from: calibration)
        let n = c.classes.count
        guard n > 1, c.classes.contains(Self.noHazard) else { throw PackError.malformed("classes") }
        guard p.questions.map(\.hazard) == c.classes else {
            throw PackError.malformed("the questions are not in the classes' order")
        }
        guard c.weights.count == n + 1, c.weights.allSatisfy({ $0.count == n }) else {
            throw PackError.malformed("weights are not \(n + 1) x \(n)")
        }
        guard c.classes.allSatisfy({ c.describerLine[$0] != nil }) else {
            throw PackError.malformed("a class has no describer line")
        }
        guard !c.operatingPoints.isEmpty, p.image.longestSide > 0, p.request.topLogprobs > 0 else {
            throw PackError.malformed("operating points, image size or answer count")
        }
        version = c.version
        classes = c.classes
        questions = p.questions.map { Question(hazard: $0.hazard, text: $0.text) }
        weights = c.weights
        noneMin = c.operatingPoints.mapValues(\.noneMin)
        lines = c.describerLine.mapValues { Line(ground: $0.ground, shapes: $0.shapes) }
        hazardIDs = c.assessHazardsID
        longestSide = p.image.longestSide
        jpegQuality = p.image.jpegQuality
        topCount = p.request.topLogprobs
    }

    /// The copy the app ships: `shared/vision_yesno/prompts.json` and `calibration.json`.
    public init(resources: SummitResources) throws {
        try self.init(prompts: Data(contentsOf: resources.file("\(Self.folder)/prompts.json")),
                      calibration: Data(contentsOf: resources.file("\(Self.folder)/calibration.json")))
    }

    // MARK: The check

    /// What to ask the engine for one photo.
    public func request(image: Data) -> YesNoRequest {
        YesNoRequest(image: image, questions: questions.map(\.text), topCount: topCount, longestSide: longestSide,
                     jpegQuality: jpegQuality)
    }

    /// P(yes) for one question from its most probable first answer tokens: `y` = the summed probability of those
    /// whose text, trimmed and lowercased, is "yes", `n` the same for "no"; `y / (y + n)` rounded to 4 decimals, or
    /// 0.5 when `y + n <= 0.05` (the model answered neither).
    public static func pYes(_ top: [AnswerToken]) -> Double {
        var yes = 0.0, no = 0.0
        for token in top {
            switch token.text.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() {
            case "yes": yes += token.probability
            case "no": no += token.probability
            default: break
            }
        }
        guard yes + no > 0.05 else { return 0.5 }
        return (yes / (yes + no) * 10_000).rounded() / 10_000
    }

    /// The engine's answers (one list per question, in `questions` order) -> the class.
    public func decide(answers: [[AnswerToken]], point: String) throws -> Decision {
        guard answers.count == questions.count else {
            throw PackError.answers(expected: questions.count, got: answers.count)
        }
        var p: [String: Double] = [:]
        for (question, top) in zip(questions, answers) { p[question.hazard] = Self.pYes(top) }
        return try decide(pYes: p, point: point)
    }

    /// `x = [logit(clamp(p, 1e-4, 1 - 1e-4)) per class] + [1]`, `probs = softmax(x . weights)`, `best = argmax`;
    /// when `best` is "none" but `probs["none"] < none_min`, the likeliest of the hazard classes instead.
    /// A class missing from `pYes` counts as 0.5 (no answer).
    public func decide(pYes: [String: Double], point: String) throws -> Decision {
        guard let threshold = noneMin[point] else { throw PackError.unknownPoint(point) }
        var x = classes.map { hazard -> Double in
            let q = min(max(pYes[hazard] ?? 0.5, 1e-4), 1 - 1e-4)
            return log(q / (1 - q))
        }
        x.append(1)
        let z = classes.indices.map { j in x.indices.reduce(0.0) { $0 + x[$1] * weights[$1][j] } }
        let top = z.max() ?? 0
        let e = z.map { exp($0 - top) }
        let sum = e.reduce(0, +)
        var probabilities: [String: Double] = [:]
        for (j, hazard) in classes.enumerated() { probabilities[hazard] = e[j] / sum }
        // The first of equal maxima wins, as Python's max() does.
        func likeliest(_ candidates: [String]) -> String {
            candidates.dropFirst().reduce(candidates[0]) { (probabilities[$1] ?? 0) > (probabilities[$0] ?? 0) ? $1 : $0 }
        }
        var best = likeliest(classes)
        if best == Self.noHazard, (probabilities[Self.noHazard] ?? 0) < threshold {
            best = likeliest(classes.filter { $0 != Self.noHazard })
        }
        var answered: [String: Double] = [:]
        for hazard in classes { answered[hazard] = pYes[hazard] ?? 0.5 }
        return Decision(hazard: best, probabilities: probabilities, pYes: answered, point: point)
    }

    /// The describer-style answer the interpreter reads for a class (the app joins the lines with " | ").
    public func description(of hazard: String) -> String {
        let line = lines[hazard] ?? lines[Self.noHazard] ?? Line(ground: "unknown", shapes: "none")
        return "ground: \(line.ground)\nshapes: \(line.shapes)\npeople: none"
    }

    /// One line for the turn's trace: the class, its probability, every P(yes).
    public func summary(_ d: Decision) -> String {
        let answers = classes.map { "\($0) \(String(format: "%.2f", d.pYes[$0] ?? 0.5))" }.joined(separator: ", ")
        return "\(d.hazard) (\(d.point), P \(String(format: "%.2f", d.probabilities[d.hazard] ?? 0))); "
            + "yes: \(answers); \(version)"
    }
}
