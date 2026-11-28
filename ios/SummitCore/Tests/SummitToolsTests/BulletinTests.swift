import Foundation
import SummitContract
import SummitTools
import Testing

/// The stored SLF bulletin (issued 27 Nov 2026 16:00 UTC, valid until 28 Nov 16:00 UTC).
@Suite struct BulletinTests {
    static func time(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }
    static let inside = time("2026-11-28T10:00:00Z")
    static let after = time("2026-11-28T16:00:00Z")
    static let before = time("2026-11-27T15:00:00Z")
    static let cervinia = (lat: 45.9337, lon: 7.6296)   // Breuil-Cervinia, Italian side
    static let mountet = (lat: 46.04, lon: 7.63)        // north-west corner of the map box

    let store = BulletinStore(data: ToolPaths.data)

    func forecast(_ lookup: BulletinLookup) throws -> AvalancheForecast {
        guard case .forecast(let f) = lookup else { throw ToolError.failed("expected a forecast, got \(lookup)") }
        return f
    }

    @Test func hornliHutReadsTheZermattBulletin() async throws {
        let f = try forecast(await store.lookup(place: "Hörnli hut", context: ToolPaths.context(now: Self.inside)))
        #expect(f.regionID == "CH-4222" && f.regionName == "Zermatt")
        #expect(f.sourceFile == BulletinStore.zermattFile)
        #expect(f.level == 3 && f.subdivision == "minus" && f.validity == .valid && f.isCurrent)
        #expect(f.ratings.first?.value == "considerable")
        #expect(f.problems.map(\.type) == ["wind_slab", "persistent_weak_layers"])
        #expect(f.problems.first?.aspects == ["N", "NE", "E", "W", "NW"] && f.problems.first?.lowerBoundM == 2400)
        #expect(f.validFrom == Self.time("2026-11-27T16:00:00Z") && f.validUntil == Self.after)
        #expect(f.publishedAt == Self.time("2026-11-27T16:00:00Z"))
        #expect(f.fetchedAt == Self.time("2026-11-27T19:46:00Z"))
    }

    @Test func monteRosaPlacesReadTheFullBulletin() throws {
        #expect(try store.regionID(forPlace: "Gornergrat") == "CH-4224")
        let f = try forecast(store.lookup(regionID: "CH-4224", now: Self.inside))
        #expect(f.regionName == "Monte Rosa" && f.sourceFile == BulletinStore.allRegionsFile)
        #expect(f.level == 3 && f.subdivision == "minus")
    }

    @Test func gpsPointsFindTheirRegion() async throws {
        let here = try forecast(await store.lookup(place: PlaceIndex.myPosition, context: ToolPaths.context(now: Self.inside)))
        #expect(here.regionID == "CH-4222")
        let mountet = try forecast(store.lookup(lat: Self.mountet.lat, lon: Self.mountet.lon, now: Self.inside))
        #expect(mountet.regionID == "CH-4125" && mountet.level == 2 && mountet.subdivision == "plus")
        #expect(try store.lookup(lat: Self.cervinia.lat, lon: Self.cervinia.lon, now: Self.inside) == .outsideSLFRegions)
    }

    @Test(.enabled(if: FileManager.default.fileExists(atPath: ToolPaths.content.appending(path: "slf-regions/place_regions.json").path)))
    func polygonsAgreeWithPlaceRegions() throws {
        let table = try #require(ToolPaths.data.packs.pack(.placeRegions)["places"]?.objectValue)
        #expect(table.count == 18)
        for place in try ToolPaths.data.places().places {
            let fromPolygon = try store.regionID(lat: place.lat, lon: place.lon)
            #expect(fromPolygon == table.first { $0.key == place.name }?.value.stringValue, "\(place.name)")
            #expect(try store.regionID(forPlace: place.name) == fromPolygon)
        }
    }

    @Test func validityFollowsTheClock() throws {
        #expect(try forecast(store.lookup(regionID: "CH-4222", now: Self.inside)).validity == .valid)
        let expired = try forecast(store.lookup(regionID: "CH-4222", now: Self.after))
        #expect(expired.validity == .expired && !expired.isCurrent && expired.level == 3)
        let early = try forecast(store.lookup(regionID: "CH-4222", now: Self.before))
        #expect(early.validity == .notYetValid && !early.isCurrent)
    }

    @Test func visionValueIsTheLevelOnlyWhileCurrent() async throws {
        #expect(await store.visionDangerValue(place: "Hörnli hut", context: ToolPaths.context(now: Self.inside)) == "3")
        #expect(await store.visionDangerValue(place: PlaceIndex.myPosition, context: ToolPaths.context(now: Self.inside)) == "3")
        #expect(await store.visionDangerValue(place: "Hörnli hut", context: ToolPaths.context(now: Self.after)) == "unknown")
        #expect(await store.visionDangerValue(place: "Hörnli hut", context: ToolPaths.context(now: Self.before)) == "unknown")
        let italy = Position(latitude: Self.cervinia.lat, longitude: Self.cervinia.lon)
        #expect(await store.visionDangerValue(place: PlaceIndex.myPosition,
                                              context: ToolPaths.context(at: italy, now: Self.inside)) == "unknown")
        #expect(BulletinStore.visionDangerValue(.noBulletin(regionID: "CH-9999")) == "unknown")
    }

    @Test func missingFilesNameTheFile() throws {
        let empty = FileManager.default.temporaryDirectory.appending(path: "summit-no-data-\(UUID().uuidString)")
        let bare = BulletinStore(data: RegionData(resources: SummitResources(root: empty)))
        #expect(throws: ToolError.dataMissing("terrain/public/data/slf_bulletin.json")) {
            try bare.lookup(regionID: "CH-4222", now: Self.inside)
        }
        #expect(throws: ToolError.dataMissing("terrain/public/data/slf_regions.geojson")) {
            try bare.regionID(lat: 45.98, lon: 7.67)
        }
        #expect(try store.lookup(regionID: "CH-9999", now: Self.inside) == .noBulletin(regionID: "CH-9999"))
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func spokenSummaries() throws {
        let current = try store.spokenSummary(store.lookup(regionID: "CH-4222", now: Self.inside))
        #expect(current.hasPrefix("SLF avalanche bulletin for Zermatt, slopes facing north, north-east, east, west and north-west, above 2400 metres."))
        #expect(current.contains("lower part of level 3") && current.contains("Danger level 3, considerable"))
        // Step 4: both problems read with their pack summaries (titles alone told the listener nothing).
        let problems = try ToolPaths.data.packs.pack(.avalancheProblems)["entries"]?.arrayValue ?? []
        let wind = try #require(problems.first { $0["id"] == .string("wind_slab") }?["spoken_summary"]?.stringValue)
        let pwl = try #require(problems.first { $0["id"] == .string("persistent_weak_layers") }?["spoken_summary"]?.stringValue)
        #expect(current.contains("Avalanche problem: Wind slab. \(wind)"))
        #expect(current.contains("Avalanche problem: Persistent weak layers (old snow). \(pwl)"))
        #expect(!current.contains("Danger levels:"))  // one rating: no list
        #expect(current.hasSuffix("As of Friday 27 November, 5 PM."))

        let expired = try store.spokenSummary(store.lookup(regionID: "CH-4222", now: Self.after))
        #expect(expired.hasPrefix("Warning: this bulletin has expired. It was issued on Friday 27 November, 5 PM."))
        #expect(!expired.contains("Danger level 3, considerable") && expired.hasSuffix("As of Friday 27 November, 5 PM."))

        let early = try store.spokenSummary(store.lookup(regionID: "CH-4222", now: Self.before))
        #expect(early.hasPrefix("This bulletin is not valid yet") && early.hasSuffix("As of Friday 27 November, 5 PM."))

        let italy = try store.spokenSummary(.outsideSLFRegions)
        #expect(italy.hasPrefix("This place is in Italy.") && !italy.contains("level"))
        #expect(try store.spokenSummary(.noBulletin(regionID: "CH-9999")).hasPrefix("There is no current SLF"))
    }

    /// A spring-style bulletin: two ratings by time of day, three problems, one with CAAML's "n/a" aspect.
    static let springBulletin = """
    {"fetched_at": "2026-11-27T19:46:00+00:00", "bulletin": {
      "bulletinID": "test", "publicationTime": "2026-11-27T16:00:00Z",
      "validTime": {"startTime": "2026-11-27T16:00:00Z", "endTime": "2026-11-28T16:00:00Z"},
      "regions": [{"regionID": "CH-4222", "name": "Zermatt"}],
      "dangerRatings": [
        {"mainValue": "moderate", "validTimePeriod": "earlier"},
        {"mainValue": "considerable", "validTimePeriod": "later", "elevation": {"lowerBound": "2400"}}],
      "avalancheProblems": [
        {"problemType": "no_distinct_avalanche_problem", "dangerRatingValue": "moderate", "aspects": ["n/a"]},
        {"problemType": "wet_snow", "dangerRatingValue": "considerable", "validTimePeriod": "later",
         "aspects": ["S", "SW"], "elevation": {"lowerBound": "2400"}},
        {"problemType": "gliding_snow", "dangerRatingValue": "moderate", "aspects": ["S"],
         "elevation": {"upperBound": "2400"}}]}}
    """

    @Test(.enabled(if: ToolPaths.hasContent)) func severalRatingsAndProblemsAreAllSaid() throws {
        let root = FileManager.default.temporaryDirectory.appending(path: "summit-spring-\(UUID().uuidString)")
        let dir = root.appending(path: "terrain/public/data")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        try Data(Self.springBulletin.utf8).write(to: dir.appending(path: BulletinStore.zermattFile))
        let spring = BulletinStore(data: RegionData(resources: SummitResources(root: root, contentDirectory: ToolPaths.content)))
        let lookup = try spring.lookup(regionID: "CH-4222", now: Self.inside)
        #expect(try forecast(lookup).level == 3)
        let text = try spring.spokenSummary(lookup)
        let summary = { (id: String) throws -> String in
            try #require(ToolPaths.data.packs.entry(.avalancheProblems, id: id)?["spoken_summary"]?.stringValue)
        }
        #expect(text.hasPrefix("SLF avalanche bulletin for Zermatt, slopes facing south and south-west, above 2400 metres."))
        #expect(text.contains("Danger levels: level 2, moderate, in the morning; level 3, considerable, above 2400 metres, later in the day."))
        // Highest danger first: wet snow, then the no-distinct-problem entry read with its own summary, never alone.
        #expect(text.contains("Avalanche problem: Wet snow, later in the day. \(try summary("wet_snow"))"))
        #expect(text.contains("Avalanche problem: No distinct avalanche problem. \(try summary("no_distinct_problem"))"))
        #expect(text.contains("Also Gliding snow; the details are on screen."))
        #expect(!text.contains(try summary("gliding_snow")))
        #expect(!text.contains("n/a") && text.hasSuffix("As of Friday 27 November, 5 PM."))
        #expect(Wording.violations(in: text).isEmpty, "\(text)")
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func wordingScan() throws {
        var texts: [String] = []
        for now in [Self.inside, Self.after, Self.before] {
            for place in try ToolPaths.data.places().places {
                let region = try #require(try store.regionID(forPlace: place.name))
                texts.append(try store.spokenSummary(store.lookup(regionID: region, now: now)))
            }
            texts.append(try store.spokenSummary(store.lookup(lat: Self.mountet.lat, lon: Self.mountet.lon, now: now)))
        }
        texts += [try store.spokenSummary(.outsideSLFRegions), try store.spokenSummary(.noBulletin(regionID: "CH-9999"))]
        for text in texts {
            #expect(Wording.violations(in: text).isEmpty, "\(text)")
            #expect(text != "Check the card on screen.")
        }
    }
}
