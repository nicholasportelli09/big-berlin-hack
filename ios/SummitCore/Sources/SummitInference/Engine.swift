import Foundation
import SummitContract

/// The two local inference engines. Chosen by configuration (`summit-models.json` -> `engine`, or the
/// `SUMMIT_ENGINE` environment variable); nothing above `ModelManager` knows which one runs.
public enum EngineKind: String, Sendable, Codable, CaseIterable {
    case llamaCpp = "llama.cpp"
    case mlx
}

/// What an engine can do. The manager and router never branch on the engine kind, only on these.
public struct EngineCapabilities: Sendable, Equatable {
    /// Can it run the vision describer (image in, text out)?
    public var vision: Bool
    /// Can it apply LoRA adapters at runtime (otherwise each role needs a merged model)?
    public var runtimeAdapters: Bool
    /// Does it enforce `OutputConstraint` while decoding (otherwise output is only checked after)?
    public var constrainedDecoding: Bool

    public init(vision: Bool, runtimeAdapters: Bool, constrainedDecoding: Bool) {
        self.vision = vision; self.runtimeAdapters = runtimeAdapters; self.constrainedDecoding = constrainedDecoding
    }
}

/// The files of one loaded model, already on disk (the store resolves them; engines never download).
public struct ModelFiles: Sendable, Equatable, Hashable {
    /// llama.cpp: the `.gguf` file. MLX: the model directory (config.json, *.safetensors, tokenizer).
    public let model: URL
    /// llama.cpp vision only: the `mmproj` file. MLX keeps the vision tower in the model directory.
    public let projector: URL?
    /// Load for image input (the describer). MLX picks its vision model class from this.
    public let vision: Bool

    public init(model: URL, projector: URL? = nil, vision: Bool = false) {
        self.model = model
        self.projector = projector
        self.vision = vision
    }
}

/// Restricts what the model may write. Engines with `constrainedDecoding` enforce it while decoding (llama.cpp
/// GBNF); every engine's output is still parsed and checked against the schema afterwards.
public enum OutputConstraint: Sendable, Equatable {
    /// One label, or up to `maxCount` separated by single spaces (the router).
    case labels([String], maxCount: Int)
    /// Qwen3.5 tool calls to these tools (1...maxCalls), or exactly `orReply` instead of a call.
    case toolCalls([ToolSchema.Tool], maxCalls: Int, orReply: String?)
    /// Any JSON object matching this JSON Schema subset (object / string enum / integer / boolean / array).
    case json(JSONValue)
}

/// One generation, in either form the engines accept.
public struct EngineRequest: Sendable, Equatable {
    public enum Input: Sendable, Equatable {
        /// A fully rendered prompt (`PromptBuilder`). Tokenized as is, special tokens parsed. Both engines get
        /// exactly the same text, so their behaviour on the same model is comparable.
        case rendered(String)
        /// Image + instruction for the vision describer. Each engine places the image the way its model needs.
        case vision(system: String?, user: String, image: Data)
    }

    public let input: Input
    public let maxTokens: Int
    /// Extra stop strings (the end-of-turn token always stops).
    public let stop: [String]
    public let constraint: OutputConstraint?

    public init(input: Input, maxTokens: Int = 160, stop: [String] = [], constraint: OutputConstraint? = nil) {
        self.input = input; self.maxTokens = maxTokens; self.stop = stop; self.constraint = constraint
    }
}

public struct EngineOutput: Sendable, Equatable {
    public let text: String
    public let metrics: GenerationMetrics

    public init(text: String, metrics: GenerationMetrics) {
        self.text = text
        self.metrics = metrics
    }
}

/// One local inference engine. Calls come one at a time (the `ModelManager` serialises them).
/// Greedy decoding (temperature 0) everywhere, as in the model lane's evaluation.
public protocol InferenceEngine: AnyObject, Sendable {
    var kind: EngineKind { get }
    var capabilities: EngineCapabilities { get }

    /// Loads a model, replacing any loaded one. Returns how long it took and the memory it uses.
    func load(_ files: ModelFiles) async throws -> LoadReport
    /// Frees the model, its context and every adapter.
    func unload() async
    /// The LoRA adapter for the next requests (a `.gguf` file for llama.cpp, a directory for MLX); nil = none.
    func setAdapter(_ adapter: URL?) async throws
    func generate(_ request: EngineRequest) async throws -> EngineOutput
    /// Memory right now (engine buffers and the whole process).
    func memory() async -> MemorySnapshot
    /// The yes/no photo check (`YesNoPhotoCheck`): asks the loaded vision model each question about the same image
    /// and reports the most probable first answer tokens. Engines that cannot do this throw
    /// `EngineError.unsupported` (the default); the camera then uses the describer.
    func answerYesNo(_ request: YesNoRequest) async throws -> YesNoOutput
}

extension InferenceEngine {
    public func answerYesNo(_ request: YesNoRequest) async throws -> YesNoOutput {
        throw EngineError.unsupported("yes/no questions on \(kind.rawValue)")
    }
}

/// Yes/no questions about one photo. Each question is its own user turn after the same image, in the vision
/// describer's chat format (no system prompt, thinking off), and only the first answer token is read.
public struct YesNoRequest: Sendable, Equatable {
    public let image: Data
    public let questions: [String]
    /// How many of the most probable first answer tokens to report per question.
    public let topCount: Int
    /// The photo is shrunk so its longest side is this many pixels (Lanczos), then stored as a JPEG of this quality
    /// and decoded again, as the calibration's reference did (`ImagePreparation.yesNoPicture`).
    public let longestSide: Int
    public let jpegQuality: Int

    public init(image: Data, questions: [String], topCount: Int, longestSide: Int, jpegQuality: Int) {
        self.image = image; self.questions = questions; self.topCount = topCount
        self.longestSide = longestSide; self.jpegQuality = jpegQuality
    }
}

/// One candidate first answer token: its text and its probability (softmax over the whole vocabulary).
public struct AnswerToken: Sendable, Equatable {
    public let text: String
    public let probability: Double

    public init(text: String, probability: Double) {
        self.text = text
        self.probability = probability
    }
}

public struct YesNoOutput: Sendable, Equatable {
    /// Per question, in order: the most probable first answer tokens, most probable first.
    public let answers: [[AnswerToken]]
    public let imageTokens: Int
    /// Preparing the photo and reading it (with the text before it) once.
    public let imageMilliseconds: Int
    /// Each question after that (restoring the state after the image, reading the question, the answer scores).
    public let questionMilliseconds: [Int]
    public let totalMilliseconds: Int

    public init(answers: [[AnswerToken]], imageTokens: Int, imageMilliseconds: Int, questionMilliseconds: [Int],
                totalMilliseconds: Int) {
        self.answers = answers; self.imageTokens = imageTokens; self.imageMilliseconds = imageMilliseconds
        self.questionMilliseconds = questionMilliseconds; self.totalMilliseconds = totalMilliseconds
    }
}

public struct LoadReport: Sendable, Equatable {
    public let engine: EngineKind
    public let model: String
    public let milliseconds: Int
    public let memory: MemorySnapshot

    public init(engine: EngineKind, model: String, milliseconds: Int, memory: MemorySnapshot) {
        self.engine = engine; self.model = model; self.milliseconds = milliseconds; self.memory = memory
    }
}

public enum EngineError: Error, Equatable, CustomStringConvertible {
    case noModelLoaded
    case fileMissing(String)
    case loadFailed(String)
    case adapterFailed(String)
    case unsupported(String)
    case badConstraint(String)
    case generationFailed(String)

    public var description: String {
        switch self {
        case .noModelLoaded: return "no model loaded"
        case .fileMissing(let f): return "file missing: \(f)"
        case .loadFailed(let m): return "load failed: \(m)"
        case .adapterFailed(let m): return "adapter failed: \(m)"
        case .unsupported(let m): return "not supported by this engine: \(m)"
        case .badConstraint(let m): return "bad output constraint: \(m)"
        case .generationFailed(let m): return "generation failed: \(m)"
        }
    }
}
