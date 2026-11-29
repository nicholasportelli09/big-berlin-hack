import Foundation
@testable import SummitPartners
import SummitContract
import Synchronization
import Testing

enum BriefingFixtures {
    static let configURL = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        .appending(path: "Config/trip-research.json")

    /// 28 Nov 2026 09:00 UTC, whole seconds so the ISO 8601 round trip is exact.
    static let created = Date(timeIntervalSince1970: 1_795_856_400)

    static func tempFile() -> URL {
        FileManager.default.temporaryDirectory
            .appending(path: "summit-briefing-\(UUID().uuidString)", directoryHint: .isDirectory)
            .appending(path: "briefing.json")
    }

    static func briefing(createdAt: Date = created) -> TripBriefing {
        TripBriefing(region: "Zermatt / Matterhorn", createdAt: createdAt, validHours: 72, items: [
            .init(id: "huts", title: "Hörnli hut and Monte Rosa hut this season", query: "huts", notes: [
                .init(title: "Hörnlihütte", url: "https://www.hoernlihuette.ch/en/season",
                      snippet: "The Hörnli hut is open from 1 July to mid September.", published: "2026-11-20",
                      score: 0.9),
                .init(title: "SAC", url: "https://www.sac-cas.ch/en/huts/monte-rosa-hut",
                      snippet: "The Monte Rosa hut is staffed in spring and summer. It is safe to go now.",
                      published: nil, score: 0.7),
            ]),
            .init(id: "weather", title: "Mountain weather forecast", query: "weather", notes: []),
        ], errors: [.init(id: "lifts", message: "Tavily search failed (HTTP 502)")])
    }
}

/// Counts how many searches run at once.
actor ConcurrencyProbe {
    private(set) var running = 0
    private(set) var peak = 0
    func enter() { running += 1; peak = max(peak, running) }
    func leave() { running -= 1 }
}

struct ProbeSearcher: TavilySearching {
    let probe: ConcurrencyProbe
    func search(_ query: String, options: TavilySearchOptions) async throws -> [TavilyResult] {
        await probe.enter()
        try await Task.sleep(for: .milliseconds(30))
        await probe.leave()
        return [TavilyResult(title: query, url: "https://zermatt.ch/\(query)", content: "Snow above 2500 m.")]
    }
}

@Suite("BriefingTests")
struct BriefingTests {
    @Test func shippedConfigIsSound() throws {
        let config = try TripResearchConfig.load(from: BriefingFixtures.configURL)
        #expect(config.validHours == 72)
        #expect(config.searchDepth == .advanced)
        #expect((5...8).contains(config.topics.count))
        #expect(Set(config.topics.map(\.id)).count == config.topics.count)
        for topic in config.topics {
            #expect(topic.query.count < TavilyClient.maxQueryLength)
            #expect(Wording.violations(in: topic.title + " " + topic.query).isEmpty)
        }
        let ids = Set(config.topics.map(\.id))
        #expect(ids.isSuperset(of: ["huts", "hoernli-ridge", "glaciers", "lifts", "trails"]))
    }

    @Test func oneFailingTopicKeepsTheOthers() async throws {
        let shipped = try TripResearchConfig.load(from: BriefingFixtures.configURL)
        let config = TripResearchConfig(region: shipped.region, topics: ["snow", "glaciers", "lifts"].map {
            TripResearchTopic(id: $0, title: $0, query: "\($0) query")
        }, regionTerms: shipped.regionTerms)
        let body = try JSONSerialization.data(withJSONObject: TavilyFixtures.response([
            TavilyFixtures.result("Zermatt", url: "https://www.zermatt.ch/en/conditions",
                                  content: "Fresh snow fell above 2500 m on Tuesday. Pistes are groomed."),
            TavilyFixtures.result("Blank", url: "https://example.com/blank", content: "   "),
        ]))
        let glacierQuery = try #require(config.topics.first { $0.id == "glaciers" }?.query)
        let stub = TavilyStub { _, requestBody in
            let query = TavilyFixtures.bodyJSON(requestBody)["query"] as? String ?? ""
            return query == glacierQuery ? (500, Data("{}".utf8)) : (200, body)
        }
        let builder = TripBriefingBuilder(searcher: stub.client(), config: config,
                                          now: { BriefingFixtures.created })
        let briefing = await builder.build()

        #expect(stub.requests.count == config.topics.count)
        #expect(briefing.items.map(\.id) == config.topics.map(\.id).filter { $0 != "glaciers" })
        #expect(briefing.errors == [.init(id: "glaciers", message: "Tavily search failed (HTTP 500)")])
        #expect(briefing.createdAt == BriefingFixtures.created)
        #expect(briefing.region == config.region)
        let notes = try #require(briefing.items.first?.notes)
        #expect(notes.count == 1)  // the blank snippet is dropped
        #expect(notes[0].snippet == "Fresh snow fell above 2500 m on Tuesday. Pistes are groomed.")
        #expect(notes[0].published == nil)
        #expect(notes[0].score == 0.8)
    }

    @Test func runsAtMostTwoAtATime() async throws {
        let topics = (0..<6).map { TripResearchTopic(id: "t\($0)", title: "T\($0)", query: "q\($0)") }
        let probe = ConcurrencyProbe()
        let builder = TripBriefingBuilder(searcher: ProbeSearcher(probe: probe),
                                          config: TripResearchConfig(region: "Zermatt", topics: topics))
        let briefing = await builder.build()
        #expect(await probe.peak == 2)
        #expect(briefing.items.map(\.id) == topics.map(\.id))
    }

    @Test func saveLoadRoundTrip() throws {
        let url = BriefingFixtures.tempFile()
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let briefing = BriefingFixtures.briefing()
        try briefing.save(to: url)
        #expect(try TripBriefing.load(from: url) == briefing)

        let json = TavilyFixtures.bodyJSON(try Data(contentsOf: url))
        #expect(json["created_at"] as? String == "2026-11-28T09:00:00Z")
        #expect(json["valid_hours"] as? Int == 72)
        #expect(json["region"] as? String == "Zermatt / Matterhorn")
        let item = try #require((json["items"] as? [[String: Any]])?.first)
        #expect(Set(item.keys) == ["id", "title", "query", "notes"])
        let note = try #require((item["notes"] as? [[String: Any]])?.first)
        #expect(Set(note.keys) == ["title", "url", "snippet", "published", "score"])
        #expect((json["errors"] as? [[String: Any]])?.first?["id"] as? String == "lifts")
    }

    @Test func freshStaleMissing() throws {
        let url = BriefingFixtures.tempFile()
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        #expect(try TripBriefing.status(at: url, now: BriefingFixtures.created) == .missing)

        let briefing = BriefingFixtures.briefing()
        try briefing.save(to: url)
        let hour: TimeInterval = 3600
        #expect(try TripBriefing.status(at: url, now: BriefingFixtures.created + 71 * hour) == .fresh(briefing))
        #expect(try TripBriefing.status(at: url, now: BriefingFixtures.created + 73 * hour) == .stale(briefing))

        try Data("{broken".utf8).write(to: url)
        #expect(throws: (any Error).self) { try TripBriefing.status(at: url, now: BriefingFixtures.created) }
    }

    @Test func cardsCarryTheLabelAndNoBannedWords() throws {
        let briefing = BriefingFixtures.briefing()
        let cards = briefing.cards(now: BriefingFixtures.created + 3600)
        #expect(cards.count == 2)
        let huts = cards[0]
        #expect(huts.kind == "research")
        #expect(huts.title == "Hörnli hut and Monte Rosa hut this season")
        #expect(huts.summary == "The Hörnli hut is open from 1 July to mid September. (hoernlihuette.ch)")
        #expect(huts.steps == ["Web research from 28 Nov 2026, not checked by the team.",
                               "The Monte Rosa hut is staffed in spring and summer. (sac-cas.ch)"])
        #expect(huts.sources == ["https://www.hoernlihuette.ch/en/season",
                                 "https://www.sac-cas.ch/en/huts/monte-rosa-hut"])
        #expect(huts.asOf == BriefingFixtures.created)
        #expect(cards[1].summary == "No usable web results for this topic.")
        #expect(cards[1].steps.first == "Web research from 28 Nov 2026, not checked by the team.")
        for card in cards {
            let shown = ([card.title, card.summary] + card.steps + card.sources).joined(separator: " ")
            #expect(Wording.violations(in: shown).isEmpty, "\(shown)")
            #expect(card.steps.contains { $0.contains("not checked by the team") })
        }
    }

    @Test func staleCardsSayOutOfDate() {
        let cards = BriefingFixtures.briefing().cards(now: BriefingFixtures.created + 80 * 3600)
        for card in cards {
            #expect(card.title.hasSuffix("(out of date)"))
            #expect(card.steps[0].hasPrefix("Web research from 28 Nov 2026, not checked by the team. Out of date"))
        }
    }

    @Test func webTextRules() {
        // A stubbed snippet with "safe" and an all-clear: both sentences go, the rest stays.
        let raw = "Conditions are safe for everyone.  The ridge is all clear.\nFixed ropes are in place above 3800 m."
        #expect(BriefingText.clean(raw) == "Fixed ropes are in place above 3800 m.")
        #expect(BriefingText.clean("Safety first! Stay on the trail safely.") == "")
        #expect(BriefingText.clean("## Snow report **update** Snow fell.") == "Snow report update Snow fell.")

        // Trim at a sentence end, about 300 characters.
        let sentence = "The Gorner glacier has open crevasses on its lower part this week."  // 66 chars
        let long = Array(repeating: sentence, count: 8).joined(separator: " ")
        let trimmed = BriefingText.clean(long)
        #expect(trimmed.count <= 300)
        #expect(trimmed.count > 250)
        #expect(trimmed.hasSuffix("week."))

        // One sentence longer than the limit: cut at a word, marked with an ellipsis.
        let words = Array(repeating: "crevasse", count: 60).joined(separator: " ") + "."
        let cut = BriefingText.clean(words)
        #expect(cut.count <= 300)
        #expect(cut.hasSuffix("crevasse…"))

        #expect(BriefingText.domain(of: "https://www.zermatt.ch/en/x") == "zermatt.ch")
        #expect(BriefingText.domain(of: "not a url") == "")
    }

    @Test func partialRefreshKeepsTheOlderItemWithItsOwnDate() async throws {
        let url = BriefingFixtures.tempFile()
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let config = TripResearchConfig(region: "Zermatt", topics: [
            TripResearchTopic(id: "huts", title: "Hörnli hut and Monte Rosa hut this season", query: "huts q"),
            TripResearchTopic(id: "snow", title: "Snow", query: "snow q"),
        ])
        try BriefingFixtures.briefing().save(to: url)  // has a "huts" item with notes, 28 Nov 09:00
        let stub = TavilyStub { _, body in
            let query = TavilyFixtures.bodyJSON(body)["query"] as? String ?? ""
            guard query == "snow q" else { return (429, Data("{}".utf8)) }
            return (200, try JSONSerialization.data(withJSONObject: TavilyFixtures.response([
                TavilyFixtures.result("Snow", url: "https://zermatt.ch/snow", content: "Snow above 2500 m."),
            ])))
        }
        let later = BriefingFixtures.created + 24 * 3600
        let saved = try await TripBriefingBuilder(searcher: stub.client(), config: config, now: { later })
            .refresh(saveTo: url, connectivity: FixedConnectivity(online: true))

        #expect(saved.items.map(\.id) == ["huts", "snow"])
        #expect(saved.items[0].fetchedAt == BriefingFixtures.created)
        #expect(saved.items[0].notes == BriefingFixtures.briefing().items[0].notes)
        #expect(saved.items[1].fetchedAt == nil)
        #expect(saved.errors.map(\.id) == ["huts"])
        #expect(try TripBriefing.load(from: url) == saved)

        // The kept card shows its own, older date; the new one shows today's.
        let cards = saved.cards(now: later)
        #expect(cards[0].steps[0] == "Web research from 28 Nov 2026, not checked by the team.")
        #expect(cards[0].asOf == BriefingFixtures.created)
        #expect(cards[1].steps[0] == "Web research from 29 Nov 2026, not checked by the team.")
        // 50 hours on, the kept item is past 72 hours and says so while the new one is still current.
        let laterCards = saved.cards(now: later + 50 * 3600)
        #expect(laterCards[0].title.hasSuffix("(out of date)"))
        #expect(!laterCards[1].title.hasSuffix("(out of date)"))
    }

    @Test func staleOldItemsAreNotKept() async throws {
        let url = BriefingFixtures.tempFile()
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let config = TripResearchConfig(region: "Zermatt", topics: [
            TripResearchTopic(id: "huts", title: "Huts", query: "huts q"),
            TripResearchTopic(id: "snow", title: "Snow", query: "snow q"),
        ])
        try BriefingFixtures.briefing().save(to: url)
        let stub = TavilyStub { _, body in
            let query = TavilyFixtures.bodyJSON(body)["query"] as? String ?? ""
            guard query == "snow q" else { return (500, Data("{}".utf8)) }
            return (200, try JSONSerialization.data(withJSONObject: TavilyFixtures.response([
                TavilyFixtures.result("Snow", url: "https://zermatt.ch/snow", content: "Snow above 2500 m."),
            ])))
        }
        let muchLater = BriefingFixtures.created + 100 * 3600
        let saved = try await TripBriefingBuilder(searcher: stub.client(), config: config, now: { muchLater })
            .refresh(saveTo: url, connectivity: FixedConnectivity(online: true))
        #expect(saved.items.map(\.id) == ["snow"])
    }

    @Test func rejectedKeyStaysMissingKeyOnRefresh() async throws {
        let url = BriefingFixtures.tempFile()
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let stub = TavilyStub(handler: TavilyStub.json(["detail": "no"], status: 401))
        let config = TripResearchConfig(region: "Zermatt", topics: [.init(id: "s", title: "S", query: "snow")])
        do {
            try await TripBriefingBuilder(searcher: stub.client(), config: config)
                .refresh(saveTo: url, connectivity: FixedConnectivity(online: true))
            Issue.record("expected an error")
        } catch {
            guard case .missingKey? = error as? PartnerError else { Issue.record("got \(error)"); return }
        }
        #expect(!FileManager.default.fileExists(atPath: url.path))
    }

    @Test func futureDatedOrOverlongValidityIsStale() {
        let now = BriefingFixtures.created
        let future = BriefingFixtures.briefing(createdAt: now + 5 * 24 * 3600)
        #expect(future.isStale(now: now))
        #expect(future.cards(now: now)[0].steps[0].hasSuffix("its date is after today, so its age is unknown."))
        // A few minutes of clock difference is not "the future".
        #expect(!BriefingFixtures.briefing(createdAt: now + 300).isStale(now: now))

        let edited = TripBriefing(region: "Zermatt", createdAt: now, validHours: 10_000, items: [])
        #expect(edited.effectiveValidHours == 72)
        #expect(edited.isStale(now: now + 73 * 3600))
        #expect(edited.label(now: now + 73 * 3600).contains("older than 72 hours"))
    }

    @Test func moreAllClearWordingAndTitlesFollowTheRules() {
        #expect(BriefingText.clean("There is no avalanche danger today. Wind from the north.") == "Wind from the north.")
        #expect(BriefingText.clean("Ideal conditions on the ridge. Ropes fixed at the Solvay hut.")
                == "Ropes fixed at the Solvay hut.")
        let note = BriefingText.note(from: TavilyResult(title: "Matterhorn safety tips", url: "https://zermatt.ch/x",
                                                        content: "Fixed ropes above 3800 m."))
        #expect(note?.title == "")
        #expect(note?.snippet == "Fixed ropes above 3800 m.")
    }

    @Test func refreshNeedsSignalAndNeverOverwritesWithNothing() async throws {
        let url = BriefingFixtures.tempFile()
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let config = TripResearchConfig(region: "Zermatt",
                                        topics: [TripResearchTopic(id: "snow", title: "Snow", query: "Zermatt snow")])
        let failing = TavilyStub(handler: TavilyStub.json(["detail": "no"], status: 401))
        let builder = TripBriefingBuilder(searcher: failing.client(), config: config)

        await #expect(throws: PartnerError.offline) {
            try await builder.refresh(saveTo: url, connectivity: FixedConnectivity(online: false))
        }
        #expect(failing.requests.isEmpty)

        let old = BriefingFixtures.briefing()
        try old.save(to: url)
        do {
            try await builder.refresh(saveTo: url, connectivity: FixedConnectivity(online: true))
            Issue.record("expected an error")
        } catch {
            #expect(!TavilyFixtures.describeAll(error).contains(TavilyFixtures.key))
        }
        #expect(try TripBriefing.load(from: url) == old)

        let working = TavilyStub(handler: TavilyStub.json(TavilyFixtures.response([
            TavilyFixtures.result("Snow", url: "https://zermatt.ch/snow", content: "Snow above 2500 m."),
        ])))
        let fresh = try await TripBriefingBuilder(searcher: working.client(), config: config)
            .refresh(saveTo: url, connectivity: FixedConnectivity(online: true))
        #expect(try TripBriefing.load(from: url)?.items == fresh.items)
    }
}

/// Guards from the first live run (28 Nov): forecasts for Texas, raw JSON, stock photos, page clutter.
@Suite struct BriefingRelevance {
    static let terms = ["zermatt", "matterhorn"]
    func result(_ title: String, _ url: String, _ content: String) -> TavilyResult {
        TavilyResult(title: title, url: url, content: content)
    }

    @Test func otherPlacesAreDropped() {
        #expect(BriefingText.note(from: result("Odessa, TX - Weather Forecast", "https://weathershogun.com/x",
                                               "Wind Advisory issued November 27 until November 29 by NWS."),
                                  regionTerms: Self.terms) == nil)
        #expect(BriefingText.note(from: result("Zermatt weather", "https://meteoblue.com/zermatt",
                                               "Fresh snow above 2800 m on Sunday, strong north wind."),
                                  regionTerms: Self.terms) != nil)
    }

    @Test func rawDataAndStockPhotosAreDropped() {
        #expect(BriefingText.note(from: result("Zermatt", "https://api.example.com", #"{"location": {"name": "Zermatt"}}"#),
                                  regionTerms: Self.terms) == nil)
        #expect(BriefingText.note(from: result("Matterhorn photo", "https://www.alamy.com/matterhorn",
                                               "Matterhorn stock photo, high resolution image for licensing."),
                                  regionTerms: Self.terms) == nil)
    }

    @Test func pageClutterIsStripped() throws {
        let note = try #require(BriefingText.note(from: result("SAC Route Portal", "https://www.sac-cas.ch/x",
            "Title: SAC Route Portal ![logo](/img.svg) [Monte-Rosa-Hütte](/huts/mr) 2883 m. The normal approach crosses the Gorner glacier."),
            regionTerms: ["monte-rosa", "gorner"]))
        #expect(!note.snippet.contains("![") && !note.snippet.contains("Title:") && !note.snippet.contains("]("))
        #expect(note.snippet.contains("Monte-Rosa-Hütte"))
    }

    @Test func theShippedConfigFiltersByRegion() throws {
        let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appending(path: "Config/trip-research.json")
        let config = try TripResearchConfig.load(from: url)
        #expect(config.regionTerms?.contains("zermatt") == true)
        // The team added live weather conditions on 29 Nov (lane/merge PR #26), so the shipped config has the topic.
        #expect(config.topics.contains { $0.id == "weather" })
        #expect(config.topics.allSatisfy { $0.requireTerms?.isEmpty == false })
    }
}

@Suite struct BriefingRelevanceSecondPass {
    @Test func anotherMatterhornIsDropped() {
        let california = TavilyResult(title: "Twin Peaks, Matterhorn Peak and Sawtooth Ridge", url: "https://www.summitpost.org/x",
                                      content: "Matterhorn Peak in the Sierra Nevada, from the Crater Crest.")
        #expect(BriefingText.note(from: california, regionTerms: ["matterhorn"], excludeTerms: ["sierra nevada", "sawtooth"]) == nil)
    }

    @Test func boilerplateAndLinkFragmentsAreRemoved() throws {
        let page = TavilyResult(title: "SAC Route Portal", url: "https://www.sac-cas.ch/x",
                                content: "Subscribe to the SAC Route Portal. Partner](https://css.ch/x). The normal approach to the Monte Rosa hut crosses the Gorner glacier.")
        let note = try #require(BriefingText.note(from: page, regionTerms: ["gorner"]))
        #expect(!note.snippet.lowercased().contains("subscribe") && !note.snippet.contains("]("))
        #expect(note.snippet.contains("crosses the Gorner glacier"))
    }

    func result(_ title: String, _ url: String, _ content: String) -> TavilyResult {
        TavilyResult(title: title, url: url, content: content)
    }

    /// From the live run of 28 Nov: another site's wording for danger level 2 reads as an all-clear.
    @Test func avalancheWordingOnlyComesFromTheSLF() throws {
        let page = result("Snow report", "https://www.matterhornparadise.ch/en/information/snow-report",
                          "At the top lies 40 cm of snow. 2 - moderate Mostly favourable avalanche situation. Lawinengefahr gering. Travel very steep slopes one person at a time.")
        let note = try #require(BriefingText.note(from: page))
        #expect(note.snippet == "At the top lies 40 cm of snow.")
    }

    @Test func theQuotedWordsMustBeAboutTheTopic() {
        let lockers = result("Zermatt", "https://zermatt.swiss/en/news/ski-lockers-zermatt",
                             "During the winter season, ski lockers are available at five locations.")
        #expect(BriefingText.note(from: lockers, requireTerms: [" hut", "hütte"]) == nil)
        let shuttle = result("Zermatt", "https://zermatt.swiss/en", "From Täsch you continue by shuttle train.")
        #expect(BriefingText.note(from: shuttle, requireTerms: [" hut", "hütte"]) == nil)
        let first = result("Zermatt", "https://zermatt.swiss/en/huts", "Huts above Zermatt open in July.")
        #expect(BriefingText.note(from: first, requireTerms: [" hut"]) != nil)
        let hut = result("Zermatt", "https://zermatt.swiss/en/huts", "The Hörnlihütte opens in July.")
        #expect(BriefingText.note(from: hut, requireTerms: ["hut", "HÜTTE"]) != nil)
    }

    @Test func undatedPagesSayNothingAboutToday() throws {
        let text = "Weather Zermatt; Today. Currently, 40 cm of snow lies here. The path crosses the Gorner glacier."
        let undated = TavilyResult(title: "Zermatt", url: "https://bergfex.com/zermatt", content: text)
        #expect(BriefingText.note(from: undated)?.snippet == "The path crosses the Gorner glacier.")
        let dated = TavilyResult(title: "Zermatt", url: "https://bergfex.com/zermatt", content: text,
                                 publishedDate: "2026-11-28")
        #expect(BriefingText.note(from: dated)?.snippet.contains("Currently, 40 cm") == true)
    }

    @Test func theSameTextOnSeveralPagesIsKeptOnce() {
        let notes = ["https://zermatt.swiss/b", "https://www.zermatt.swiss/b", "https://zermatt.ch/b"].map {
            TripBriefing.Note(title: "Breithorn", url: $0, snippet: "The Breithorn is glaciated.", published: nil, score: nil)
        }
        #expect(TripBriefingBuilder.withoutRepeats(notes).map(\.url) == ["https://zermatt.swiss/b"])
    }
}
