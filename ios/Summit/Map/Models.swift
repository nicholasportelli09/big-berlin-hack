// What the map page tells the app (context/CONTRACT.md section 2). Decoded from the page's JSON events.

import Foundation

struct ToolCall {
    let name: String
    var arguments: [String: Any] = [:]

    var json: [String: Any] { ["name": name, "arguments": arguments] }
}

struct ToolResult: Decodable {
    let ok: Bool
    var say: String?
    var show: String?
    var error: String?
}

struct DangerLevel: Decodable {
    let n: Int
    let word: String
    let color: String
}

struct BulletinInfo: Decodable {
    let level: DangerLevel?
    let region: String
    let issued: String?
    let validUntil: String?
    let stale: Bool
    let aspects: [String]
    let lower: Double
    let arc: String
    let problems: [String]
    let comment: String
}

struct HereInfo: Decodable {
    let place: String?
    let elev: Double
    let slope: Double
    let aspect: String
    let inZone: Bool
    let steepInZone: Bool
}

struct BulletinPayload: Decodable {
    let here: HereInfo?
    let bulletin: BulletinInfo?
}

struct RouteOption: Decodable, Identifiable {
    let label: String
    let why: String
    let length_m: Double
    let ascent_m: Double
    let hours: Double
    let max_slope_deg: Double
    let bulletin_zone_m: Double?
    let color: String
    let selected: Bool
    var id: String { label + color }
}

struct RoutePayload: Decodable {
    let kind: String // "traced" (up to 3 options) or "known" (a stored route)
    let title: String
    var going: Bool? // traced: "Go" was pressed or said, one line left
    var color: String? // known: the stored route's own colour
    var options: [RouteOption]?
    var difficulty: String?
    var time: String?
    var length_km: Double?
    var ascent_m: Double?
    var descent_m: Double?
    var requires: [String]?
    var dangers: [String]?
}

struct RescueReport: Decodable {
    let lat: Double
    let lon: Double
    let elevation_m: Double?
    let accuracy_m: Double?
    let lv95: [Double]
    let incident_type: String
    var casualties: Int?
    var group_size: Int?
    var injury: String?
    var conscious: Bool?
    var breathing: Bool?
    var transcript: String?
}

struct EmergencyPayload: Decodable, Identifiable {
    let report: RescueReport
    let near: String?
    let incident: String
    let injury: String?
    let positionSource: String?
    let readout: String
    var id: String { readout }
}

struct HazardPayload: Decodable {
    let none: Bool
    let level: String
    var hazard: String?
    let title: String
    var action: String?
    var rerouted: String?
    let say: String
}

struct PickedPoint: Decodable {
    let lat: Double
    let lon: Double
    let elevation_m: Double
    var slope_deg: Double?
    var aspect: String?
    var lv95: [Double]?
    var near: String?
    var in_bulletin_zone: Bool?
}

struct ViewInfo: Decodable {
    var bearing: Double = 0
    var scale_m: Double = 500
    var scale_px: Double = 60
    var mode: String = "map"
    var altitude_m: Double? // the position's altitude on the map
}

struct LayerState: Decodable {
    var satellite = true
    var topo = false
    var slope = false
    var routes = false
    var avalanche = false
    var contours = true
}

struct ReadyPayload: Decodable {
    var bulletin: BulletinInfo?
    var layers: LayerState?
    var places: [String]? // the places a route can go to, through or keep away from
    var routes: [String]? // the stored routes
}

enum PageJSON {
    /// Decodes a value that came through the script bridge (dictionaries, arrays, numbers, strings).
    static func decode<T: Decodable>(_ type: T.Type, from value: Any?) -> T? {
        guard let value, JSONSerialization.isValidJSONObject(value),
              let data = try? JSONSerialization.data(withJSONObject: value) else { return nil }
        do {
            return try JSONDecoder().decode(type, from: data)
        } catch {
            print("[summit] could not decode \(type): \(error)")
            return nil
        }
    }
}

/// "2026-11-27T16:00:00Z" -> "Fri 27 Nov 17:00" in Swiss time: the bulletin's issue time, always shown.
func swissTime(_ iso: String?) -> String {
    guard let iso else { return "time unknown" }
    let parser = ISO8601DateFormatter()
    parser.formatOptions = [.withInternetDateTime]
    var date = parser.date(from: iso)
    if date == nil {
        parser.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        date = parser.date(from: iso)
    }
    guard let date else { return iso }
    let out = DateFormatter()
    out.locale = Locale(identifier: "en_GB")
    out.timeZone = TimeZone(identifier: "Europe/Zurich")
    out.dateFormat = "EEE d MMM HH:mm"
    return out.string(from: date)
}
