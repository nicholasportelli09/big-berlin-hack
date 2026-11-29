import Foundation
import SummitContract

// Agent 5 builds the real describer: Qwen3.5-0.8B + its mmproj through llama.cpp's multimodal API (mtmd),
// loaded only when the camera opens, with the fixed prompt `shared/prompts/vision_describer.txt`.

/// Photo -> three lines of plain description ("ground: ...", "shapes: ...", "people: ...").
public protocol ImageDescriber: Sendable {
    func describe(_ image: Data) async throws -> String
    /// The description and a note for the turn's trace (which photo check ran, its numbers). Default: no note.
    func describeWithNote(_ image: Data) async throws -> DescribedPhoto
}

extension ImageDescriber {
    public func describeWithNote(_ image: Data) async throws -> DescribedPhoto {
        DescribedPhoto(text: try await describe(image), note: nil)
    }
}

/// What the camera's photo step gives the interpreter (`text`) and the trace (`note`).
public struct DescribedPhoto: Sendable, Equatable {
    public let text: String
    public let note: String?

    public init(text: String, note: String?) {
        self.text = text
        self.note = note
    }
}

public enum VisionError: Error, Equatable {
    case notImplemented(String)
    case badImage
}

public struct UnavailableDescriber: ImageDescriber {
    public init() {}
    public func describe(_ image: Data) async throws -> String { throw VisionError.notImplemented("describer") }
}

/// The vision interpreter's input, built by the app (ARCHITECTURE, "Interpreter input"), in exactly the format of
/// `shared/specialists.json` `vision.input_format`:
///
///     said: <transcript>
///     photo: <describer output, its lines joined with " | ">
///     near: <place>; goal: <place or none>; came from: <place or none>
///     avalanche danger today: <1-5>
///
/// The danger level comes from the caller (the SLF bulletin service); without one it reads "unknown".
public struct InterpreterInput: Sendable, Equatable {
    public let said: String?
    public let description: String
    public let near: String?
    public let goal: String?
    public let cameFrom: String?
    /// "1" to "5", or nil when unknown.
    public let avalancheDanger: String?

    /// Danger as text: the first digit 1-5 in it is kept ("3", "level_3_considerable" -> "3"), anything else is
    /// unknown.
    public init(said: String?, description: String, near: String?, goal: String?, cameFrom: String?,
                avalancheDanger: String?) {
        self.said = said; self.description = description; self.near = near
        self.goal = goal; self.cameFrom = cameFrom
        self.avalancheDanger = avalancheDanger.flatMap(Self.dangerDigit(in:))
    }

    /// Danger as the SLF level 1-5; nil or out of range -> unknown.
    public init(said: String?, description: String, near: String?, goal: String?, cameFrom: String?,
                dangerLevel: Int?) {
        self.init(said: said, description: description, near: near, goal: goal, cameFrom: cameFrom,
                  avalancheDanger: dangerLevel.flatMap { (1...5).contains($0) ? String($0) : nil })
    }

    public var rendered: String {
        [
            "said: \(Self.text(said) ?? "nothing")",
            "photo: \(Self.photoLine(description))",
            "near: \(Self.text(near) ?? "unknown"); goal: \(Self.text(goal) ?? "none"); came from: \(Self.text(cameFrom) ?? "none")",
            "avalanche danger today: \(avalancheDanger ?? "unknown")",
        ].joined(separator: "\n")
    }

    /// The describer's lines, trimmed, empty ones dropped, joined with " | " (one line for the interpreter).
    static func photoLine(_ description: String) -> String {
        let lines = description.split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
        return lines.isEmpty ? "none" : lines.joined(separator: " | ")
    }

    /// Trimmed text on one line, or nil when empty.
    static func text(_ value: String?) -> String? {
        guard let value else { return nil }
        let line = value.split(whereSeparator: \.isNewline).joined(separator: " ").trimmingCharacters(in: .whitespaces)
        return line.isEmpty ? nil : line
    }

    static func dangerDigit(in text: String) -> String? {
        text.first { ("1"..."5").contains($0) }.map(String.init)
    }
}
