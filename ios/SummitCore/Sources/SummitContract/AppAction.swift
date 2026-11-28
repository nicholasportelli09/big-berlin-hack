import Foundation

/// What the app hands the backend for one turn.
public enum TurnInput: Sendable {
    /// A transcript (typed, or from the app's own speech recognition).
    case text(String)
    /// Recorded speech: 16 kHz mono Float32 samples. The backend runs speech recognition.
    case audio([Float])
    /// A camera photo (JPEG or PNG bytes), with what the user said about it, if anything.
    case photo(Data, said: String?)
}

/// What the app should do, in order. The SwiftUI app (Wiktor, Aristé) renders these; the backend never touches UI.
public enum AppAction: Sendable, Equatable {
    /// Send to the terrain page: `window.summit.apply(call.json)` (CONTRACT section 2).
    case map(ToolCall)
    /// Show a stored, sourced card (knowledge packs, bulletin, position).
    case card(InfoCard)
    /// Open the emergency screen with this report.
    case emergency(EmergencyReport)
    /// The router said `vision` but there is no photo yet.
    case openCamera
}

/// A screen card. Every field is stored text from `data/content/` or measured data; the model writes none of it.
public struct InfoCard: Sendable, Equatable {
    public let kind: String
    public let title: String
    public let summary: String
    public let steps: [String]
    public let sources: [String]
    /// "as of" time for anything that can go stale (the SLF bulletin).
    public let asOf: Date?

    public init(kind: String, title: String, summary: String, steps: [String] = [], sources: [String] = [],
                asOf: Date? = nil) {
        self.kind = kind; self.title = title; self.summary = summary
        self.steps = steps; self.sources = sources; self.asOf = asOf
    }
}

/// A position fix. LV95 is the Swiss grid rescuers read out (E 2'6xx'xxx, N 1'0xx'xxx).
public struct Position: Sendable, Equatable {
    public let latitude: Double
    public let longitude: Double
    public let elevationM: Double?
    public let headingDeg: Double?
    public let accuracyM: Double?
    public let timestamp: Date

    public init(latitude: Double, longitude: Double, elevationM: Double? = nil, headingDeg: Double? = nil,
                accuracyM: Double? = nil, timestamp: Date = Date()) {
        self.latitude = latitude; self.longitude = longitude; self.elevationM = elevationM
        self.headingDeg = headingDeg; self.accuracyM = accuracyM; self.timestamp = timestamp
    }
}

/// The structured rescue report (`create_emergency_report` fields + where and when).
public struct EmergencyReport: Sendable, Equatable {
    public let call: ToolCall
    public let position: Position?
    public let nearestPlace: String?
    public let createdAt: Date
    /// The text read out on the phone to 144 / 1414 / 112, or sent by SMS when signal returns.
    public let message: String

    public init(call: ToolCall, position: Position?, nearestPlace: String?, createdAt: Date, message: String) {
        self.call = call; self.position = position; self.nearestPlace = nearestPlace
        self.createdAt = createdAt; self.message = message
    }
}

/// The backend's answer for one turn.
public struct TurnResult: Sendable {
    public let transcript: String?
    public let actions: [AppAction]
    /// What the voice says, already checked against the wording rules.
    public let spoken: String
    /// Which models ran, what they returned and how long it took (debug screen, pitch, logs).
    public let trace: [TraceStep]

    public init(transcript: String?, actions: [AppAction], spoken: String, trace: [TraceStep]) {
        self.transcript = transcript; self.actions = actions; self.spoken = spoken; self.trace = trace
    }
}

public struct TraceStep: Sendable, Equatable {
    public let stage: String
    public let output: String
    public let milliseconds: Int

    public init(stage: String, output: String, milliseconds: Int) {
        self.stage = stage; self.output = output; self.milliseconds = milliseconds
    }
}
