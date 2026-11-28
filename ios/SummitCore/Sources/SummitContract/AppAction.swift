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

/// The structured rescue report, as CONTRACT section 4 (`RescueReport`): what happened, where, when, and the
/// user's own words. Built by the emergency tool from the model's `create_emergency_report` call and the GPS fix.
public struct EmergencyReport: Sendable, Equatable {
    public let call: ToolCall
    public let createdAt: Date
    public let position: Position?
    /// Swiss LV95 (E, N): what Rega asks for.
    public let lv95: [Double]?
    public let nearestPlace: String?
    /// What the user said, verbatim.
    public let transcript: String
    /// The sentence to read out on the phone to 144 / 1414 / 112 (from the stored rescue call script).
    public let readout: String
    /// A text message with the same facts, sent when signal returns (Vonage, or the SMS app).
    public let sms: String
    /// First-aid / rescue card ids to show next (`data/content`), most relevant first.
    public let cards: [String]

    public init(call: ToolCall, createdAt: Date, position: Position?, lv95: [Double]?, nearestPlace: String?,
                transcript: String, readout: String, sms: String, cards: [String]) {
        self.call = call; self.createdAt = createdAt; self.position = position; self.lv95 = lv95
        self.nearestPlace = nearestPlace; self.transcript = transcript; self.readout = readout
        self.sms = sms; self.cards = cards
    }

    /// The CONTRACT section 4 JSON (`RescueReport`), for the page, Vonage and logs.
    public var json: JSONValue {
        var m: [JSONMember] = [
            JSONMember("created_at", .string(ISO8601DateFormatter().string(from: createdAt))),
            JSONMember("lat", position.map { .double($0.latitude) } ?? .null),
            JSONMember("lon", position.map { .double($0.longitude) } ?? .null),
            JSONMember("elevation_m", position?.elevationM.map { .double($0) } ?? .null),
            JSONMember("accuracy_m", position?.accuracyM.map { .double($0) } ?? .null),
        ]
        if let lv95, lv95.count == 2 { m.append(JSONMember("lv95", .array([.int(Int(lv95[0])), .int(Int(lv95[1]))]))) }
        m += call.arguments
        m.append(JSONMember("transcript", .string(transcript)))
        return .object(m)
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
