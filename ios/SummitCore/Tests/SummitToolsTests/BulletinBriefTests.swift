import Foundation
import SummitContract
import SummitTools
import Testing

/// The short form the voice says while a bulletin is current (`BulletinBrief.swift`).
@Suite(.enabled(if: ToolPaths.hasContent)) struct BulletinBriefTests {
    static let inside = BulletinTests.inside  // 28 Nov 11:00 Swiss time; the stored bulletin is from 27 Nov 17:00
    let store = BulletinStore(data: ToolPaths.data)

    static let north = #""aspects": ["N", "NE", "E", "W", "NW"], "elevation": {"lowerBound": "2200"}"#
    static let northWords = "on slopes from west through north to east, above 2200 metres"

    /// The brief of a made-up Zermatt bulletin.
    func brief(_ ratings: String, _ problems: String, now: Date = inside) throws -> String {
        let root = FileManager.default.temporaryDirectory.appending(path: "summit-brief-\(UUID().uuidString)")
        defer { try? FileManager.default.removeItem(at: root) }
        let dir = root.appending(path: "terrain/public/data")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let json = """
        {"fetched_at": "2026-11-27T19:46:00+00:00", "bulletin": {"bulletinID": "test",
          "publicationTime": "2026-11-27T16:00:00Z",
          "validTime": {"startTime": "2026-11-27T16:00:00Z", "endTime": "2026-11-28T16:00:00Z"},
          "regions": [{"regionID": "CH-4222", "name": "Zermatt"}],
          "dangerRatings": \(ratings), "avalancheProblems": \(problems)}}
        """
        try Data(json.utf8).write(to: dir.appending(path: BulletinStore.zermattFile))
        let s = BulletinStore(data: RegionData(resources: SummitResources(root: root, contentDirectory: ToolPaths.content)))
        return try s.spokenBrief(s.lookup(regionID: "CH-4222", now: now), now: now)
    }

    func rating(_ value: String, sub: String? = nil) -> String {
        let custom = sub.map { #", "customData": {"CH": {"subdivision": "\#($0)"}}"# } ?? ""
        return #"[{"mainValue": "\#(value)", "validTimePeriod": "all_day"\#(custom)}]"#
    }

    func levelAdvice(_ level: Int) throws -> String {
        try #require(try ToolPaths.data.packs.pack(.dangerLevels)["entries"]?.arrayValue?
            .first { $0["level"]?.intValue == level }?["spoken_summary"]?.stringValue)
    }

    func problemText(_ id: String) throws -> String {
        try #require(try ToolPaths.data.packs.entry(.avalancheProblems, id: id)?["spoken_summary"]?.stringValue)
    }

    @Test func theDemoBulletin() throws {
        let text = try brief(rating("moderate", sub: "plus"), """
        [{"problemType": "wind_slab", "dangerRatingValue": "moderate", \(Self.north)},
         {"problemType": "persistent_weak_layers", "dangerRatingValue": "moderate", \(Self.north)}]
        """)
        #expect(text == "SLF bulletin for Zermatt, issued yesterday, 5 PM. Danger moderate, upper part of level 2. "
            + "Wind slab and persistent weak layers \(Self.northWords). "
            + "Avalanches can be triggered, also from a distance. Choose your route carefully.")
    }

    @Test func theToolSpeaksItAndTheCardKeepsTheLongForm() async throws {
        let call = ToolCall(name: "get_avalanche_forecast", arguments: [JSONMember("place", .string("Zermatt"))])
        let output = try await AvalancheTools(store: store).run(call, context: ToolPaths.context(now: Self.inside))
        let lookup = try store.lookup(regionID: "CH-4222", now: Self.inside)
        #expect(output.spoken == (try store.spokenBrief(lookup, now: Self.inside)))
        let card = output.actions.compactMap { if case .card(let c) = $0 { return c }; return nil }.first
        #expect(card?.summary == (try store.spokenSummary(lookup)))
        #expect(!output.spoken.contains(try problemText("wind_slab")))
        #expect(output.spoken.contains("Danger considerable, lower part of level 3."))
        // Level 3: the whole advice, with the level said once.
        let advice = try levelAdvice(3)
        #expect(output.spoken.lowercased().hasSuffix(advice.drop { $0 != ":" }.dropFirst(2).lowercased()))
        #expect(!output.spoken.contains("Danger level 3"))
    }

    @Test func nothingIsShortenedWithoutACurrentLevel() throws {
        for (lookup, now) in [(try store.lookup(regionID: "CH-4222", now: BulletinTests.after), BulletinTests.after),
                              (try store.lookup(regionID: "CH-4222", now: BulletinTests.before), BulletinTests.before),
                              (BulletinLookup.outsideSLFRegions, Self.inside), (.noBulletin(regionID: "CH-9999"), Self.inside)] {
            #expect(try store.spokenBrief(lookup, now: now) == store.spokenSummary(lookup))
        }
        #expect(try brief(rating("no_rating"), "[]").contains("That does not mean there is no avalanche danger"))
        #expect(try brief(rating("no_snow"), "[]").contains("little or no snow"))
    }

    /// Listed together, the slopes or the time of the last problem would be heard for every one before it.
    @Test func everyPlaceAndTimeHasItsOwnSentence() throws {
        let text = try brief(rating("moderate"), """
        [{"problemType": "wind_slab", "dangerRatingValue": "moderate", \(Self.north)},
         {"problemType": "persistent_weak_layers", "dangerRatingValue": "moderate", \(Self.north)},
         {"problemType": "gliding_snow", "dangerRatingValue": "moderate", "aspects": ["E", "SE", "S", "SW", "W"], "elevation": {"upperBound": "2400"}},
         {"problemType": "wet_snow", "dangerRatingValue": "low", "validTimePeriod": "later", \(Self.north)},
         {"problemType": "new_snow", "dangerRatingValue": "low"}]
        """)
        #expect(text.contains("Wind slab and persistent weak layers \(Self.northWords). "
            + "Gliding snow on slopes from east through south to west, below 2400 metres. "
            + "Wet snow \(Self.northWords), later in the day. "
            + "New snow: the bulletin gives no slopes or heights for it."), "\(text)")
    }

    @Test func everyRatingIsSaidWithItsOwnScope() throws {
        let text = try brief("""
        [{"mainValue": "considerable", "validTimePeriod": "later", "elevation": {"lowerBound": "2400"}, "customData": {"CH": {"subdivision": "minus"}}},
         {"mainValue": "moderate", "validTimePeriod": "earlier", "customData": {"CH": {"subdivision": "plus"}}}]
        """, #"[{"problemType": "wet_snow", "dangerRatingValue": "considerable", "validTimePeriod": "later", "aspects": ["S"]}]"#)
        #expect(text.contains("Danger moderate, upper part of level 2, in the morning. "
            + "Danger considerable, lower part of level 3, above 2400 metres, later in the day. "
            + "Wet snow on slopes facing south, later in the day."), "\(text)")
        // A single rating keeps its scope; a part of the day without a level is never left out.
        #expect(try brief(#"[{"mainValue": "moderate", "validTimePeriod": "later", "elevation": {"lowerBound": "2400"}}]"#, "[]")
            .contains("Danger level 2, moderate, above 2400 metres, later in the day."))
        #expect(try brief(#"[{"mainValue": "no_rating", "validTimePeriod": "earlier"}, {"mainValue": "low", "validTimePeriod": "later"}]"#, "[]")
            .contains("In the morning: The bulletin gives no danger level for this area."))
    }

    @Test func theAdviceFollowsTheLevel() throws {
        let slab = #"[{"problemType": "wind_slab", "dangerRatingValue": "moderate", "aspects": ["N"]}]"#
        #expect(try brief(rating("low"), slab).hasSuffix("Avalanches can be triggered. Low is not no danger."))
        #expect(try brief(rating("moderate"), slab).hasSuffix("Avalanches can be triggered. Choose your route carefully."))
        for (value, level) in [("considerable", 3), ("high", 4), ("very_high", 5)] {
            let text = try brief(rating(value), slab)
            #expect(text.lowercased().hasSuffix(try levelAdvice(level).drop { $0 != ":" }.dropFirst(2).lowercased()), "\(text)")
        }
        #expect(try brief(rating("moderate"), "[]").contains("The bulletin names no slopes or avalanche problems."))
    }

    @Test func noDistinctProblemIsExplainedWithTheLevelsAdvice() throws {
        let text = try brief(rating("low"), """
        [{"problemType": "gliding_snow", "dangerRatingValue": "low", "aspects": ["S"]},
         {"problemType": "no_distinct_avalanche_problem", "dangerRatingValue": "low", \(Self.north)}]
        """)
        #expect(text.contains("Gliding snow on slopes facing south. The bulletin names \(Self.northWords.dropFirst(3)). "
            + (try problemText("no_distinct_problem"))), "\(text)")
        #expect(!text.contains("No distinct"))
        // Without slopes only the explanation; with several ratings the level stays in front of its advice.
        let bare = try brief(#"[{"mainValue": "no_rating", "validTimePeriod": "earlier"}, {"mainValue": "low", "validTimePeriod": "later"}]"#,
                             #"[{"problemType": "no_distinct_avalanche_problem", "dangerRatingValue": "low", "aspects": ["n/a"]}]"#)
        #expect(bare.contains("Danger level 1, low, later in the day. " + (try problemText("no_distinct_problem"))), "\(bare)")
        #expect(bare.hasSuffix(try levelAdvice(1)))
        #expect(text.hasSuffix("Low is not no danger: cross slopes over about 40 degrees one at a time and mind the risk of falling."))
        #expect(!text.contains("n/a"))
    }

    @Test func theSourceAndTimeComeFirst() throws {
        let one = rating("moderate")
        #expect(try brief(one, "[]").hasPrefix("SLF bulletin for Zermatt, issued yesterday, 5 PM. Danger"))
        #expect(try brief(one, "[]", now: BulletinTests.time("2026-11-27T18:00:00Z")).hasPrefix("SLF bulletin for Zermatt, issued today, 5 PM. Danger"))
        #expect(try brief(one, "[]", now: BulletinTests.time("2026-11-28T15:00:00Z"))
            .hasPrefix("SLF bulletin for Zermatt, issued yesterday, 5 PM. It expires today, 5 PM. Danger"))
    }

    @Test(arguments: [
        (#"["N", "NE", "E", "W", "NW"]"#, "on slopes from west through north to east"),
        (#"["E", "SE", "S"]"#, "on slopes from east through south-east to south"),
        (#"["N", "NE", "E", "SE", "S", "SW", "W"]"#, "on slopes from north through south-east to west"),
        (#"["N", "NE", "E", "SE", "S", "SW", "W", "NW"]"#, "on slopes of every aspect"),
        (#"["N", "S"]"#, "on slopes facing north and south"),
        (#"["N", "NE", "S"]"#, "on slopes facing north, north-east and south"),
        (#"["NW", "N"]"#, "on slopes facing north-west and north"),
        (#"["n/a"], "elevation": {"upperBound": "2400"}"#, "on slopes below 2400 metres"),
    ]) func slopesInWords(aspects: String, words: String) throws {
        let text = try brief(rating("moderate"), #"[{"problemType": "wind_slab", "dangerRatingValue": "moderate", "aspects": \#(aspects)}]"#)
        #expect(text.contains("Wind slab \(words)."), "\(text)")
    }

    /// Every region of the stored Swiss bulletin: no banned word, no code read raw, no broken grammar.
    @Test func everyStoredRegionReadsCleanly() throws {
        struct File: Decodable { struct B: Decodable { struct R: Decodable { let regionID: String }; let regions: [R] }; let bulletins: [B] }
        let data = try Data(contentsOf: ToolPaths.resources.terrainData.appending(path: BulletinStore.allRegionsFile))
        let ids = try JSONDecoder().decode(File.self, from: data).bulletins.flatMap { $0.regions.map(\.regionID) }
        #expect(ids.count > 100)
        for id in ids {
            let text = try store.spokenBrief(store.lookup(regionID: id, now: Self.inside), now: Self.inside)
            #expect(Wording.violations(in: text).isEmpty && text != "Check the card on screen.")
            for broken in ["n/a", "  ", " .", "on above", "on below", "does not name", "No distinct", "_", "coreZone", "(", ".."] {
                #expect(!text.contains(broken), "\(id): \(text)")
            }
        }
    }
}
