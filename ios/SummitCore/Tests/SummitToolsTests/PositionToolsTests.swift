import CoreLocation
import Foundation
import SummitContract
@testable import SummitTools
import Testing

@Suite struct PositionToolsTests {
    static let hut = FixedLocation.hornliHut.position
    static let tools = PositionTools()

    static func ask(_ info: String, at position: Position = hut) async throws -> (spoken: String, card: InfoCard) {
        let call = ToolCall(name: "get_my_position", arguments: [JSONMember("info", .string(info))])
        let out = try await tools.run(call, context: ToolPaths.context(at: position))
        #expect(out.actions.count == 1)
        guard case .card(let card)? = out.actions.first else {
            Issue.record("no card for \(info)"); throw ToolError.failed("no card")
        }
        #expect(card.kind == "position" && card.summary == out.spoken)
        return (out.spoken, card)
    }

    static func moved(_ bearing: Double, _ metres: Double, from p: Position = hut, elevationM: Double? = nil,
                      headingDeg: Double? = nil, accuracyM: Double? = 5) -> Position {
        let to = Geo.destination(from: (p.latitude, p.longitude), bearingDeg: bearing, distanceM: metres)
        return Position(latitude: to.lat, longitude: to.lon, elevationM: elevationM, headingDeg: headingDeg,
                        accuracyM: accuracyM, timestamp: p.timestamp)
    }

    // MARK: location

    @Test func atTheHut() async throws {
        let (spoken, card) = try await Self.ask("location")
        #expect(spoken == "You are at the Hörnli hut, at 3261 metres.")
        #expect(card.steps.contains("Elevation: 3261 m (GPS)"))
        #expect(card.asOf == Self.hut.timestamp)
    }

    @Test func southWestOfTheHutUsesTheHeightGrid() async throws {
        let p = Self.moved(225, 300)  // no GPS altitude
        let (spoken, card) = try await Self.ask("location", at: p)
        let grid = try #require(try ToolPaths.data.grid().elevationM(lat: p.latitude, lon: p.longitude))
        #expect(spoken == "You are about 300 metres south-west of the Hörnli hut, at \(Spoken.metres(grid)).")
        #expect(card.steps.contains { $0.hasSuffix("(swisstopo height model)") })
        #expect(card.sources.contains { $0.contains("swisstopo") })
    }

    @Test func betweenTwoPlacesNamesTheNearer() async throws {
        // Riffelberg -> Riffelsee, a third of the way: Riffelberg is nearer.
        let a = (lat: 45.98928, lon: 7.75895), b = (lat: 45.98338, lon: 7.76209)
        let p = Position(latitude: a.lat + (b.lat - a.lat) / 3, longitude: a.lon + (b.lon - a.lon) / 3,
                         elevationM: 2700, accuracyM: 8)
        let (spoken, _) = try await Self.ask("location", at: p)
        let d = Geo.distanceM(a, (p.latitude, p.longitude))
        let word = Geo.compassWord(Geo.bearingDeg(a, (p.latitude, p.longitude)))
        #expect(spoken == "You are about \(Spoken.distance(d)) \(word) of Riffelberg, at 2700 metres.")
    }

    @Test func roughFixIsSaid() async throws {
        let p = Self.moved(90, 1_500, elevationM: 3000, accuracyM: 120)
        let (spoken, _) = try await Self.ask("location", at: p)
        #expect(spoken.contains("The GPS fix is rough, within about 120 metres."))
    }

    @Test func outsideTheMapStillAnswers() async throws {
        let bern = Position(latitude: 46.94809, longitude: 7.44744, elevationM: 540, accuracyM: 10)
        let (spoken, card) = try await Self.ask("location", at: bern)
        let near = try #require(try ToolPaths.data.places().nearest(to: (bern.latitude, bern.longitude)))
        let word = Geo.compassWord(Geo.bearingDeg(near.place.point, (bern.latitude, bern.longitude)))
        #expect(word == "north")  // Bern is about 106 km north (340 degrees) of Zermatt
        #expect(spoken == "You are outside the map, about 106 kilometres north of Zermatt, at 540 metres.")
        let away = "about \(PositionTools.spokenDistance(near.distanceM)) \(word) of \(PositionTools.spokenName(near.place))"
        #expect(spoken == "You are outside the map, \(away), at 540 metres.")
        #expect(card.steps.contains("Outside the map: no terrain data here"))

        let noAltitude = Position(latitude: 46.94809, longitude: 7.44744)
        let (bare, _) = try await Self.ask("location", at: noAltitude)
        #expect(bare == "You are outside the map, \(away).")
    }

    // MARK: coordinates

    @Test func coordinatesWithLV95() async throws {
        let (spoken, card) = try await Self.ask("coordinates")
        let lv95 = Geo.lv95(lat: Self.hut.latitude, lon: Self.hut.longitude)
        #expect(spoken.hasPrefix("Latitude 45.98214 north, longitude 7.67695 east. Swiss coordinates: east "))
        #expect(spoken.hasSuffix("GPS accuracy about 5 metres."))
        // The spoken and shown LV95 numbers both land within a few metres of Geo.lv95.
        let spokenNumbers = spoken.components(separatedBy: "Swiss coordinates: ")[1]
            .components(separatedBy: ".")[0].components(separatedBy: ", ")
            .map { Double($0.filter(\.isNumber)) ?? 0 }
        #expect(abs(spokenNumbers[0] - lv95.e) < 2 && abs(spokenNumbers[1] - lv95.n) < 2)
        let shown = try #require(card.steps.first { $0.hasPrefix("LV95: ") })
        #expect(shown == "LV95: E \(Geo.swissGrouped(lv95.e)), N \(Geo.swissGrouped(lv95.n))")
        #expect(shown == "LV95: E 2'618'468, N 1'092'314")
        #expect(spoken.contains("east 2 618 468, north 1 092 314."))
        #expect(card.steps.contains("Latitude 45.98214° N, longitude 7.67695° E"))
    }

    @Test func coordinatesWithoutAccuracyOrMap() async throws {
        let p = Position(latitude: 46.94809, longitude: 7.44744)
        let (spoken, _) = try await Self.ask("coordinates", at: p)
        #expect(spoken.contains("The GPS gives no accuracy for this fix."))
        #expect(spoken.hasSuffix("This point is outside the map."))
    }

    // MARK: heading

    @Test func headings() async throws {
        #expect(try await Self.ask("heading").spoken == "You are facing south-west.")
        let north = Self.moved(0, 0, elevationM: 3261, headingDeg: 359)
        #expect(try await Self.ask("heading", at: north).spoken == "You are facing north.")
        let east = Self.moved(0, 0, headingDeg: 95)
        let (spoken, card) = try await Self.ask("heading", at: east)
        #expect(spoken == "You are facing east." && card.steps == ["Heading: 95° (east)"])
        let none = Self.moved(0, 0, headingDeg: nil)
        #expect(try await Self.ask("heading", at: none).spoken == PositionTools.noHeading)
    }

    // MARK: errors and wording

    struct DeniedLocation: LocationProvider {
        func current() async throws -> Position { throw LocationError.permissionDenied }
    }

    @Test func noPermissionIsSaid() async throws {
        let context = ToolContext(resources: ToolPaths.resources, location: DeniedLocation(), data: ToolPaths.data)
        let call = ToolCall(name: "get_my_position", arguments: [JSONMember("info", .string("location"))])
        let out = try await Self.tools.run(call, context: context)
        #expect(out.spoken == LocationError.permissionDenied.spoken)
        await #expect(throws: ToolError.self) {
            try await Self.tools.run(ToolCall(name: "get_my_position", arguments: [JSONMember("info", .string("x"))]),
                                     context: ToolPaths.context())
        }
    }

    @Test func coreLocationProviderConstructs() {
        let provider = CoreLocationProvider(timeoutS: 3)
        #expect(provider.timeoutS == 3)
    }

    struct PendingLocation: LocationProvider {
        func current() async throws -> Position { throw LocationError.permissionPending }
    }

    @Test func unansweredPermissionPromptIsSaid() async throws {
        let context = ToolContext(resources: ToolPaths.resources, location: PendingLocation(), data: ToolPaths.data)
        let call = ToolCall(name: "get_my_position", arguments: [JSONMember("info", .string("coordinates"))])
        let out = try await Self.tools.run(call, context: context)
        #expect(out.spoken == "Allow location access for SUMMIT on the screen, then ask again.")
        #expect(LocationError.noFix(timeoutS: 15).spoken != out.spoken)
    }

    static func clFix(age: Double, horizontal: Double = 5, vertical: Double = 3, now: Date) -> CLLocation {
        CLLocation(coordinate: CLLocationCoordinate2D(latitude: 45.98214, longitude: 7.67695), altitude: 3261,
                   horizontalAccuracy: horizontal, verticalAccuracy: vertical, timestamp: now.addingTimeInterval(-age))
    }

    @Test func coreLocationSkipsCachedAndInvalidFixes() {
        let now = Date(timeIntervalSince1970: 1_795_000_000)
        #expect(CoreLocationProvider.isUsable(Self.clFix(age: 2, now: now), now: now))
        #expect(CoreLocationProvider.isUsable(Self.clFix(age: 120, now: now), now: now))
        // Core Location's first update can be yesterday's last known fix: not used.
        #expect(!CoreLocationProvider.isUsable(Self.clFix(age: 3_600, now: now), now: now))
        #expect(!CoreLocationProvider.isUsable(Self.clFix(age: 1, horizontal: -1, now: now), now: now))
    }

    @Test func coreLocationFixBecomesAPosition() {
        let now = Date(timeIntervalSince1970: 1_795_000_000)
        let good = CoreLocationProvider.position(Self.clFix(age: 0, now: now), headingDeg: 225)
        #expect(good == Position(latitude: 45.98214, longitude: 7.67695, elevationM: 3261, headingDeg: 225,
                                 accuracyM: 5, timestamp: now))
        // No vertical accuracy = no altitude; no horizontal accuracy = accuracy unknown.
        let bare = CoreLocationProvider.position(Self.clFix(age: 0, horizontal: -1, vertical: -1, now: now),
                                                 headingDeg: nil)
        #expect(bare.elevationM == nil && bare.accuracyM == nil && bare.headingDeg == nil)
    }

    @Test func wholeKilometresNearTen() {
        #expect(PositionTools.spokenDistance(9_960) == "10 kilometres")
        #expect(PositionTools.spokenDistance(9_900) == "9.9 kilometres")
        #expect(PositionTools.spokenDistance(106_400) == "106 kilometres")
        #expect(PositionTools.spokenDistance(300) == "300 metres")
    }

    @Test func missingRegionFilesAreClearErrors() async throws {
        let empty = FileManager.default.temporaryDirectory.appending(path: "summit-no-data-\(UUID().uuidString)")
        let resources = SummitResources(root: empty)
        let context = ToolContext(resources: resources, location: FixedLocation.hornliHut,
                                  data: RegionData(resources: resources))
        let location = ToolCall(name: "get_my_position", arguments: [JSONMember("info", .string("location"))])
        do {
            _ = try await Self.tools.run(location, context: context)
            Issue.record("location without places.json should throw")
        } catch ToolError.dataMissing(let what) {
            #expect(what.contains("places.json"))
        }
        // Coordinates need no files, and a missing height grid never claims "outside the map".
        let coords = ToolCall(name: "get_my_position", arguments: [JSONMember("info", .string("coordinates"))])
        let out = try await Self.tools.run(coords, context: context)
        #expect(out.spoken.hasPrefix("Latitude 45.98214 north"))
        #expect(!out.spoken.contains("outside the map"))
    }

    @Test func noBannedWordsAnywhere() async throws {
        let points = [Self.hut, Self.moved(225, 300), Self.moved(45, 2_000, accuracyM: 200),
                      Position(latitude: 46.94809, longitude: 7.44744), Self.moved(0, 0, headingDeg: nil)]
        var texts = [PositionTools.noHeading, LocationError.permissionDenied.spoken,
                     LocationError.permissionPending.spoken, LocationError.noFix(timeoutS: 15).spoken,
                     LocationError.failed("x").spoken]
        for point in points {
            for info in ["location", "coordinates", "heading"] {
                let (spoken, card) = try await Self.ask(info, at: point)
                texts += [spoken, card.title, card.summary] + card.steps + card.sources
            }
        }
        for text in texts { #expect(Wording.violations(in: text).isEmpty, "\(text)") }
    }
}
