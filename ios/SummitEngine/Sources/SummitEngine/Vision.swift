import Foundation

/// What the hazard interpreter knows besides the photo. The model lane trains it on exactly this message
/// (model/specialists/vision/build_vision.py):
///
///     said: <transcript>
///     photo: ground: … | shapes: … | people: …
///     near: <place>; goal: <place or none>; came from: <place or none>
///     avalanche danger today: <1-5>
///
/// Places are canonical names from `shared/tools.json`. The app owns these facts (GPS, the planned route and
/// the SLF bulletin) and passes them with `OnDeviceEngine.setHazardContext(_:)` or per photo.
public struct HazardContext: Codable, Equatable, Sendable {
    public var said: String
    public var near: String?
    public var goal: String?
    public var cameFrom: String?
    /// Today's SLF danger level, 1 to 5. Unknown counts as 3, the level used throughout the interpreter's tests.
    public var avalancheDanger: Int?

    public init(
        said: String = "check this", near: String? = nil, goal: String? = nil, cameFrom: String? = nil,
        avalancheDanger: Int? = nil
    ) {
        self.said = said
        self.near = near
        self.goal = goal
        self.cameFrom = cameFrom
        self.avalancheDanger = avalancheDanger
    }

    private enum CodingKeys: String, CodingKey { case said, near, goal, cameFrom, avalancheDanger }

    public init(from decoder: any Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        self.init(
            said: try container.decodeIfPresent(String.self, forKey: .said) ?? "check this",
            near: try container.decodeIfPresent(String.self, forKey: .near),
            goal: try container.decodeIfPresent(String.self, forKey: .goal),
            cameFrom: try container.decodeIfPresent(String.self, forKey: .cameFrom),
            avalancheDanger: try container.decodeIfPresent(Int.self, forKey: .avalancheDanger)
        )
    }

    func message(photo: String) -> String {
        func field(_ value: String?) -> String {
            let text = (value ?? "").split(whereSeparator: \.isNewline).joined(separator: " ")
                .trimmingCharacters(in: .whitespaces)
            return text.isEmpty ? "none" : text
        }
        let danger = avalancheDanger.flatMap { (1...5).contains($0) ? $0 : nil } ?? 3
        let said = field(said) == "none" ? "check this" : field(said)
        return "said: \(said)\nphoto: \(photo)\n"
            + "near: \(field(near)); goal: \(field(goal)); came from: \(field(cameFrom))\n"
            + "avalanche danger today: \(danger)"
    }

    /// The places the interpreter may reroute to: only ones given in the message.
    var places: Set<String> { Set([near, goal, cameFrom].compactMap { $0 }) }
}

/// The whole camera path for one photo: what the describer saw and the interpreter's validated call.
public struct PhotoInterpretation: Sendable {
    /// The app-facing summary. `confidence` is always `low`: assess_hazards has a severity, not a confidence.
    public let assessment: HazardAssessment
    /// The describer's lines joined with " | ", as the interpreter reads them.
    public let description: String
    /// The validated `assess_hazards` call (hazard, level, action, optional reroute_to), or nil when the
    /// description was empty or the interpreter's reply was invalid; then `assessment.hazard` is `other`.
    public let call: ToolCall?
    public let latencyMs: Double
}

enum PhotoDescription {
    /// Join the describer's non-empty lines with " | ", like the model lane builds the interpreter's input.
    static func line(_ output: String) -> String {
        output.split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
            .joined(separator: " | ")
    }

    /// True when the describer answered the three requested lines, in order.
    static func followsFormat(_ output: String) -> Bool {
        let lines = output.split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces).lowercased() }.filter { !$0.isEmpty }
        let fields = ["ground:", "shapes:", "people:"]
        return lines.count == fields.count && zip(lines, fields).allSatisfy { line, field in
            line.hasPrefix(field) && line.count > field.count
        }
    }
}
