import Foundation
import SummitContract

/// `get_my_position(info: location | coordinates | heading)`: the user's own GPS position, read out and shown on a
/// card. Every word comes from the GPS fix, the compass, `places.json` and the swisstopo height grid.
public struct PositionTools: ToolHandler {
    public let toolNames = ["get_my_position"]

    /// Closer than this to a named place, the user is "at" it.
    static let atPlaceM = 50.0
    /// A fix rougher than this is said out loud.
    static let roughFixM = 50.0

    static let gpsSource = "GPS of this phone"
    static let placesSource = "SUMMIT place list (terrain/public/data/places.json)"
    static let lv95Source = "swisstopo: approximate formulas WGS84 to LV95"
    static let compassSource = "Compass of this phone"
    static let noHeading = "The compass gives no direction right now. Hold the phone flat, away from metal, and ask again."

    public init() {}

    public func run(_ call: ToolCall, context: ToolContext) async throws -> ToolOutput {
        let info = call["info"]?.stringValue ?? "location"
        guard ["location", "coordinates", "heading"].contains(info) else {
            throw ToolError.failed("get_my_position: unknown info \"\(info)\"")
        }
        let position: Position
        do {
            position = try await context.location.current()
        } catch let error as LocationError {
            return Self.output(title: "Your position", spoken: error.spoken, steps: [], sources: [Self.gpsSource],
                               asOf: nil)
        }
        let fix = PositionFix(position: position, data: context.data)
        switch info {
        case "coordinates": return Self.coordinates(fix)
        case "heading": return Self.heading(position)
        default: return try Self.location(fix, data: context.data)
        }
    }

    // MARK: location

    static func location(_ fix: PositionFix, data: RegionData) throws -> ToolOutput {
        let places: PlaceIndex
        do { places = try data.places() } catch {
            throw ToolError.dataMissing("terrain/public/data/places.json (\(error))")
        }
        let p = fix.position
        var steps: [String] = []
        var sentence: String
        if let near = places.nearest(to: (p.latitude, p.longitude)) {
            let name = spokenName(near.place)
            let direction = Geo.compassWord(Geo.bearingDeg(near.place.point, (p.latitude, p.longitude)))
            let away = "about \(spokenDistance(near.distanceM)) \(direction) of \(name)"
            if fix.outsideMap {
                sentence = "You are outside the map, \(away)"
            } else if near.distanceM < atPlaceM {
                sentence = "You are at \(name)"
            } else {
                sentence = "You are \(away)"
            }
            steps.append("Nearest place: \(near.place.name), \(Int(near.distanceM.rounded())) m \(direction)")
        } else {
            sentence = fix.outsideMap ? "You are outside the map" : "You are on the map, with no named place nearby"
        }
        if let elevation = fix.elevationM {
            sentence += ", at \(Spoken.metres(elevation))."
            steps.append(fix.elevationStep)
        } else {
            sentence += "."
        }
        if let accuracy = p.accuracyM, accuracy > roughFixM {
            sentence += " The GPS fix is rough, within about \(Spoken.distance(accuracy))."
        }
        if fix.outsideMap { steps.append("Outside the map: no terrain data here") }
        steps.append(fix.accuracyStep)
        return output(title: "Your position", spoken: sentence, steps: steps,
                      sources: [gpsSource, placesSource] + fix.gridSources, asOf: p.timestamp)
    }

    // MARK: coordinates

    static func coordinates(_ fix: PositionFix) -> ToolOutput {
        let p = fix.position
        let lat = hemisphere(p.latitude, positive: "north", negative: "south")
        let lon = hemisphere(p.longitude, positive: "east", negative: "west")
        let grid = Geo.lv95(lat: p.latitude, lon: p.longitude)
        var sentence = "Latitude \(lat.value) \(lat.word), longitude \(lon.value) \(lon.word). "
            + "Swiss coordinates: east \(spokenGrouped(grid.e)), north \(spokenGrouped(grid.n))."
        if let accuracy = p.accuracyM {
            sentence += " GPS accuracy about \(Spoken.metres(accuracy))."
        } else {
            sentence += " The GPS gives no accuracy for this fix."
        }
        if fix.outsideMap { sentence += " This point is outside the map." }
        var steps = [
            "Latitude \(lat.value)° \(lat.letter), longitude \(lon.value)° \(lon.letter)",
            "LV95: E \(Geo.swissGrouped(grid.e)), N \(Geo.swissGrouped(grid.n))",
            fix.accuracyStep,
        ]
        if fix.elevationM != nil { steps.append(fix.elevationStep) }
        if fix.outsideMap { steps.append("Outside the map: no terrain data here") }
        return output(title: "Your coordinates", spoken: sentence, steps: steps,
                      sources: [gpsSource, lv95Source] + fix.gridSources, asOf: p.timestamp)
    }

    // MARK: heading

    static func heading(_ p: Position) -> ToolOutput {
        guard let heading = p.headingDeg, heading.isFinite, heading >= 0 else {
            return output(title: "Your heading", spoken: noHeading, steps: [], sources: [compassSource],
                          asOf: p.timestamp)
        }
        let word = Geo.compassWord(heading)
        let degrees = Int(Geo.normalised(heading).rounded()) % 360
        return output(title: "Your heading", spoken: "You are facing \(word).",
                      steps: ["Heading: \(degrees)° (\(word))"], sources: [compassSource], asOf: p.timestamp)
    }

    // MARK: helpers

    static func output(title: String, spoken: String, steps: [String], sources: [String], asOf: Date?) -> ToolOutput {
        let checked = Wording.check(spoken)
        let card = InfoCard(kind: "position", title: title, summary: checked, steps: steps, sources: sources,
                            asOf: asOf)
        return ToolOutput(spoken: checked, actions: [.card(card)])
    }

    /// "the Hörnli hut", "the Matterhorn", "Zermatt": huts, passes and peaks take "the" in English.
    static func spokenName(_ place: Place) -> String {
        let takesArticle = ["hut", "pass", "peak"].contains(place.kind) && !place.name.hasPrefix("Klein")
        return takesArticle ? "the \(place.name)" : place.name
    }

    /// Spoken.distance, but whole kilometres from 10 km ("106 kilometres", not "106.0 kilometres"). From 9950 m,
    /// where Spoken.distance would round up to "10.0 kilometres".
    static func spokenDistance(_ m: Double) -> String {
        m >= 9_950 ? "\(Int((m / 1_000).rounded())) kilometres" : Spoken.distance(m)
    }

    /// "2 617 049": the LV95 number in groups of three, which the voice reads as a number.
    static func spokenGrouped(_ v: Double) -> String {
        Geo.swissGrouped(v).replacingOccurrences(of: "'", with: " ")
    }

    static func hemisphere(_ v: Double, positive: String, negative: String) -> (value: String, word: String, letter: String) {
        let word = v < 0 ? negative : positive
        return (String(format: "%.5f", abs(v)), word, String(word.prefix(1)).uppercased())
    }
}

/// A GPS fix with what the region data adds: elevation (GPS altitude, else the height grid) and whether the point
/// lies on the map. A missing grid file only removes the grid's help; it never claims "outside the map".
struct PositionFix {
    let position: Position
    let elevationM: Double?
    let elevationFromGPS: Bool
    let outsideMap: Bool
    let gridAttribution: String?

    init(position: Position, data: RegionData) {
        self.position = position
        let grid = try? data.grid()
        let gridElevation = grid?.elevationM(lat: position.latitude, lon: position.longitude)
        outsideMap = grid != nil && gridElevation == nil
        if let gps = position.elevationM, gps.isFinite {
            elevationM = gps; elevationFromGPS = true
        } else {
            elevationM = gridElevation; elevationFromGPS = false
        }
        gridAttribution = (!elevationFromGPS && gridElevation != nil) ? (grid?.info.attribution ?? "swisstopo") : nil
    }

    var elevationStep: String {
        guard let elevationM else { return "Elevation: unknown" }
        return "Elevation: \(Int(elevationM.rounded())) m (\(elevationFromGPS ? "GPS" : "swisstopo height model"))"
    }

    var accuracyStep: String {
        guard let accuracy = position.accuracyM else { return "GPS accuracy: unknown" }
        return "GPS accuracy: about \(Int(accuracy.rounded())) m"
    }

    var gridSources: [String] { gridAttribution.map { [$0] } ?? [] }
}
