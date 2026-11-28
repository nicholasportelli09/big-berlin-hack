import Foundation
import SummitContract

// Agent 5 builds the real describer: Qwen3.5-0.8B + its mmproj through llama.cpp's multimodal API (mtmd),
// loaded only when the camera opens, with the fixed prompt `shared/prompts/vision_describer.txt`.

/// Photo -> three lines of plain description ("ground: ...", "shapes: ...", "people: ...").
public protocol ImageDescriber: Sendable {
    func describe(_ image: Data) async throws -> String
}

public enum VisionError: Error, Equatable {
    case notImplemented(String)
    case badImage
}

public struct UnavailableDescriber: ImageDescriber {
    public init() {}
    public func describe(_ image: Data) async throws -> String { throw VisionError.notImplemented("describer") }
}

/// The vision interpreter's input, built by the app (ARCHITECTURE, "Interpreter input").
public struct InterpreterInput: Sendable, Equatable {
    public let said: String?
    public let description: String
    public let near: String?
    public let goal: String?
    public let cameFrom: String?
    public let avalancheDanger: String?

    public init(said: String?, description: String, near: String?, goal: String?, cameFrom: String?,
                avalancheDanger: String?) {
        self.said = said; self.description = description; self.near = near
        self.goal = goal; self.cameFrom = cameFrom; self.avalancheDanger = avalancheDanger
    }

    public var rendered: String {
        """
        said: \(said ?? "nothing")
        photo: \(description)
        near: \(near ?? "unknown"); goal: \(goal ?? "none"); came from: \(cameFrom ?? "none")
        avalanche danger today: \(avalancheDanger ?? "unknown")
        """
    }
}
