import Foundation
@testable import SummitPartners
import SummitContract
import Testing

/// Reading official pages through Tavily. The page texts are from the live run of 28 Nov 2026.
enum Pages {
    static let monteRosa = """
        ## The road to us
        **The Monte Rosa Hut is closed.**
        **OPENING TIMES FOR 2027**
        **Ski touring season: 18 March 27 – 17 May 27**
        **Summer season: 18 June 27 – 18 September 27**
        Farmacia Romania
        Buy pills online, the summer season discount at https://spam.example
        #### Emergency Room is open
        During the unattended period, only one Emergency Room with **12 sleeping places** are open. Overnight stays in this room require you to bring the usual bivouac equipment (gas, cooker). Mattresses are available.**Reservations must be made online.** The overnight stay costs CHF 41.-
        Email: [info@monterosahuette.ch](https://monterosahuette.ch/mailto:info@monterosahuette.ch)
        """
    static let train = """
        # Gornergrat Railway: timetable
        02.11.2026 – 14.11.2026 Service suspended due to construction work No trains are running

        28.11.2026 – 12.12.2026 Every 24 minutes from 08:24 First train from Zermatt at 08:24

        13.12.2026 – 22.12.2026 Every 24 minutes from 08:24 First train from Zermatt at 08:24
        """
    static let monteRosaPage = TripPage(name: "Monte Rosa hut", url: "https://monterosahuette.ch/?lang=en",
                                        keep: ["^the monte rosa hut is", "summer season", "sleeping places", "reservations must be"],
                                        max: 6, places: ["Monte Rosa hut", "Monte Rosa hut trail"])
    static let trainPage = TripPage(name: "Gornergrat Railway", url: "https://www.gornergrat.ch/en/t",
                                    keep: [#"^\d{1,2}\.\d{1,2}\.\d{4}"#], max: 12, places: ["Gornergrat"])

    static func date(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }

    /// A reader and searcher with fixed answers.
    struct Fake: TavilySearching, TavilyExtracting {
        var pages: [String: String] = [:]
        var extractError: PartnerError?
        var results: [TavilyResult] = []
        var searchError: PartnerError?
        func extract(_ urls: [String]) async throws -> [TavilyPage] {
            if let extractError { throw extractError }
            return urls.compactMap { url in pages[url].map { TavilyPage(url: url, content: $0) } }
        }
        func search(_ query: String, options: TavilySearchOptions) async throws -> [TavilyResult] {
            if let searchError { throw searchError }
            return results
        }
    }

    static func briefing(_ fake: Fake, search: Bool = false, at now: Date = date("2026-11-28T20:00:00Z")) async -> TripBriefing {
        let config = TripResearchConfig(region: "Zermatt", topics: [
            TripResearchTopic(id: "huts", title: "Huts", query: "q", pages: [monteRosaPage], search: search),
            TripResearchTopic(id: "lifts", title: "Trains", query: "q", pages: [trainPage], search: search),
        ])
        return await TripBriefingBuilder(searcher: fake, config: config, now: { now }).build()
    }

    static let both = Fake(pages: [monteRosaPage.url: monteRosa, trainPage.url: train])
}

@Suite struct TavilyPageFacts {
    @Test func quotesWordForWordInOrderOfImportance() {
        #expect(PageFacts.notes(from: Pages.monteRosa, page: Pages.monteRosaPage).map(\.snippet) == [
            "The Monte Rosa Hut is closed.",
            "Summer season: 18 June 27 – 18 September 27",
            "During the unattended period, only one Emergency Room with 12 sleeping places are open.",
            "Reservations must be made online.",
        ])
    }

    /// monterosahuette.ch carried injected pharmacy advertising: lines with links never get in, even on a match.
    @Test func injectedAdvertisingStaysOut() {
        let page = TripPage(name: "x", url: "https://monterosahuette.ch", keep: ["."], max: 50)
        let quotes = PageFacts.notes(from: Pages.monteRosa, page: page).map(\.snippet).joined(separator: " ")
        let linked = PageFacts.notes(from: "[The Monte Rosa Hut is open all winter](https://spam.example/x)", page: Pages.monteRosaPage)
        #expect(linked.isEmpty)
        for word in ["http", "@", "pills", "Farmacia"] { #expect(!quotes.contains(word), "\(word)") }
    }

    @Test(arguments: ["The route is safe for everyone.", "Emergency shelter open now for all",
                      "There is no danger on this route.", "The avalanche situation is low here.",
                      "Pay to IBAN CH15 0076 5001 0361"])
    func theWordingRulesHoldOnPagesToo(_ sentence: String) {
        #expect(PageFacts.notes(from: sentence, page: TripPage(name: "x", url: "https://x.ch", keep: ["."])).isEmpty)
    }

    @Test(arguments: ["For safety reasons the emergency shelter is closed until further notice.",
                      "The Monte Rosa Hut is currently closed.", "Service suspended due to avalanche danger.",
                      "All trains are cancelled.", "Der Weg ist gesperrt."])
    func aClosureThatCannotBeQuotedIsStillAnnounced(_ sentence: String) {
        let notes = PageFacts.notes(from: "Summer season: 18 June 27\n" + sentence, page: Pages.monteRosaPage)
        #expect(notes.map(\.snippet) == [PageFacts.hiddenWarning, "Summer season: 18 June 27"])
        #expect(Wording.violations(in: PageFacts.hiddenWarning).isEmpty && BriefingText.isAllowed(PageFacts.hiddenWarning))
        #expect(BriefingText.clean(PageFacts.hiddenWarning) == PageFacts.hiddenWarning)
    }

    @Test func standingClosureWordingIsNotNews() {
        let page = TripPage(name: "Shelter", url: "https://h.ch", keep: ["mattresses"], ignore: ["when the hut is closed"])
        let notes = PageFacts.notes(from: "It is open when the hut is closed. It consists of 20 mattresses.", page: page)
        #expect(notes.map(\.snippet) == ["It consists of 20 mattresses."])
    }

    /// The shipped patterns quote warnings, never their opposite.
    @Test(arguments: ["A mountain guide is not necessary for experienced climbers.",
                      "No crampons are required when the glacier is snow-free.",
                      "There are no dangerous crevasses on the normal route.", "The Europaweg is passable.",
                      "A rope must be used only by beginners.", "The Monte Rosa Hut is open all winter, buy here."])
    func shippedPatternsDoNotMatchReassurance(_ sentence: String) throws {
        let config = try TripResearchConfig.load(from: BriefingFixtures.configURL)
        for page in config.topics.flatMap({ $0.pages ?? [] }) {
            #expect(PageFacts.notes(from: sentence, page: page).isEmpty, "\(page.name)")
        }
    }

    @Test func aChangedPageAddsNothing() {
        #expect(PageFacts.notes(from: "Welcome to our new website about mountains.", page: Pages.monteRosaPage).isEmpty)
    }

    @Test func longSentencesAreCutAndABrokenPatternIsHarmless() {
        let long = String(repeating: "glacier route ", count: 60)
        let notes = PageFacts.notes(from: long, page: TripPage(name: "x", url: "https://x.ch", keep: ["[", "glacier"]))
        #expect(notes.count == 1 && notes[0].snippet.count <= 300 && notes[0].snippet.hasSuffix("…"))
    }

    @Test(arguments: [("2026-11-27T22:59:00Z", true), ("2026-11-27T23:01:00Z", false),   // starts at Swiss midnight
                      ("2026-12-12T22:59:00Z", false), ("2026-12-12T23:01:00Z", true)])  // the last day counts in full
    func timetableRowsApplyOnTheirDaysOnly(_ iso: String, _ outside: Bool) {
        #expect(DatedRow.isOutside("28.11.2026 – 12.12.2026 Every 24 minutes", now: Pages.date(iso)) == outside)
    }

    @Test func textWithoutARangeAlwaysApplies() {
        #expect(!DatedRow.isOutside("Summer season: 18 June 27", now: Date()))
    }

    @Test(arguments: ["20.04.2026 to 01.11.2026 Every 24 minutes", "20.04.2026 until 01.11.2026 x", "20.04.2026 − 01.11.2026 x",
                      "24.12.2026 Last train at 16:00", "20.04.2026 / 01.11.2026 x", "31.02.2026 – 99.99.2026 x",
                      "20.04. – 01.11.2026 x"])
    func expiredOtherDayOrUnreadableRowsAreHidden(_ row: String) {
        #expect(DatedRow.isOutside(row, now: Pages.date("2026-11-28T12:00:00Z")))
    }

    @Test func aSingleDateIsThatDay() {
        #expect(!DatedRow.isOutside("24.12.2026 Last train at 16:00", now: Pages.date("2026-12-24T12:00:00Z")))
    }
}

@Suite struct TavilyPagesBriefing {
    let now = Pages.date("2026-11-28T20:00:00Z")

    @Test func everyQuoteNamesItsSubjectAndSource() async {
        let card = await Pages.briefing(Pages.both).cards(now: now)[0]
        #expect(card.summary == "Monte Rosa hut: The Monte Rosa Hut is closed. (monterosahuette.ch)")
        #expect(card.steps[0].contains("not checked by the team"))
        #expect(card.sources == ["https://monterosahuette.ch/?lang=en"])
    }

    @Test func theTrainCardShowsOnlyTheRowForThatDay() async {
        let briefing = await Pages.briefing(Pages.both)
        #expect(briefing.cards(now: now)[1].summary.contains("28.11.2026 – 12.12.2026 Every 24 minutes"))
        #expect(briefing.cards(now: now)[1].steps.count == 1)
        #expect(briefing.cards(now: Pages.date("2026-12-14T10:00:00Z"))[1].summary.contains("13.12.2026 – 22.12.2026"))
    }

    @Test func cardsAboutAPlace() async {
        let briefing = await Pages.briefing(Pages.both)
        #expect(briefing.cards(about: ["Monte Rosa hut trail"], now: now).map(\.title) == ["Huts"])
        #expect(briefing.cards(about: ["Gornergrat", "Monte Rosa hut"], now: now).map(\.title) == ["Huts", "Trains"])
        #expect(briefing.cards(about: ["Breithorn", "my_position"], now: now).isEmpty)
        #expect(briefing.cards(about: ["Gornergrat"], now: Pages.date("2027-06-01T10:00:00Z")).isEmpty)  // no row for that day
    }

    @Test func readAloud() async {
        let spoken = await Pages.briefing(Pages.both).spokenSummary(now: now)
        #expect(spoken == "Web research from 28 Nov 2026, not checked by the team. Monte Rosa hut: The Monte Rosa Hut is "
                + "closed. Gornergrat Railway: 28.11.2026 – 12.12.2026 Every 24 minutes from 08:24 First train from Zermatt at 08:24.")
        #expect(await Pages.briefing(Pages.Fake()).spokenSummary(now: now) == nil)
    }

    @Test func aClosureOnTheSameDayComesFirstOnTheCardAndAloud() async {
        let rows = Pages.train + "\n\n05.12.2026 – 06.12.2026 Service suspended due to construction work No trains are running"
        let briefing = await Pages.briefing(Pages.Fake(pages: [Pages.trainPage.url: rows, Pages.monteRosaPage.url: Pages.monteRosa]))
        let day = Pages.date("2026-12-05T10:00:00Z")
        #expect(briefing.cards(now: day)[1].summary.contains("No trains are running"))
        #expect(briefing.spokenSummary(now: day)?.contains("No trains are running") == true)
        #expect(briefing.spokenSummary(now: day)?.contains("Every 24 minutes") == false)
    }

    func refreshed(_ fake: Pages.Fake, over old: TripBriefing) async throws -> TripBriefing {
        let url = FileManager.default.temporaryDirectory.appending(path: "merge-\(UUID().uuidString)/b.json")
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let other = TripPage(name: "Hörnli hut", url: "https://hoernlihuette.ch", keep: ["open from"], places: ["Hörnli hut"])
        let config = TripResearchConfig(region: "Zermatt", topics: [
            TripResearchTopic(id: "huts", title: "Huts", query: "q", pages: [Pages.monteRosaPage, other], search: false)])
        return try await TripBriefingBuilder(searcher: fake, config: config, now: { now })
            .refresh(saveTo: url, connectivity: FixedConnectivity(online: true), previous: old)
    }

    var oldHuts: TripBriefing {
        TripBriefing(region: "Zermatt", createdAt: now.addingTimeInterval(-10 * 3600), items: [
            .init(id: "huts", title: "Huts", query: "q", notes: [
                .init(title: "", url: "https://hoernlihuette.ch", snippet: "Open from June 2026.", label: "Hörnli hut", places: ["Hörnli hut"]),
                .init(title: "", url: Pages.monteRosaPage.url, snippet: "Old statement.", label: "Monte Rosa hut")])])
    }

    @Test func anUnreadPageKeepsItsOldQuotesUnderTheOldDate() async throws {
        let merged = try await refreshed(Pages.Fake(pages: [Pages.monteRosaPage.url: Pages.monteRosa]), over: oldHuts)
        #expect(merged.items[0].notes.map(\.snippet).contains("Open from June 2026."))
        #expect(!merged.items[0].notes.map(\.snippet).contains("Old statement."))
        #expect(merged.date(of: merged.items[0]) == oldHuts.createdAt)
        #expect(merged.errors.map(\.message) == ["1 of 2 pages could not be read"])
    }

    @Test func aWithdrawnStatementDoesNotComeBack() async throws {
        let merged = try await refreshed(Pages.Fake(pages: [Pages.monteRosaPage.url: "A new page without facts.",
                                                            "https://hoernlihuette.ch": "Open from June 2027."]), over: oldHuts)
        #expect(merged.items[0].notes.map(\.snippet) == ["Open from June 2027."])
        #expect(merged.errors.isEmpty && merged.date(of: merged.items[0]) == now)
    }

    @Test func oneUnreadablePageKeepsTheOtherTopic() async {
        let briefing = await Pages.briefing(Pages.Fake(pages: [Pages.trainPage.url: Pages.train]))
        #expect(briefing.items.map(\.id) == ["lifts"])
        #expect(briefing.errors.map(\.id) == ["huts"])
    }

    @Test func pagesFailingKeepsTheSearchAndTheOtherWayRound() async {
        let hit = TavilyResult(title: "t", url: "https://zermatt.ch/x", content: "The hut opens in July for hikers.")
        let noPages = await Pages.briefing(Pages.Fake(extractError: .failed("x"), results: [hit]), search: true)
        #expect(noPages.items[0].notes.map(\.snippet) == ["The hut opens in July for hikers."])
        #expect(noPages.errors.map(\.id) == ["huts", "lifts"])
        var fake = Pages.both
        fake.searchError = .failed("y")
        #expect(await Pages.briefing(fake, search: true).items[0].notes.count == 4)
    }

    @Test func aClosingSlashStillMatches() {
        #expect(TripBriefingBuilder.sameAddress("https://a.ch/x/", "https://a.ch/x"))
        #expect(!TripBriefingBuilder.sameAddress("https://a.ch/x", "https://a.ch/y"))
    }

    @Test func savedAndLoadedWithLabelsAndPlaces() async throws {
        let url = FileManager.default.temporaryDirectory.appending(path: "pages-\(UUID().uuidString)/b.json")
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
        let briefing = await Pages.briefing(Pages.both)
        try briefing.save(to: url)
        #expect(try TripBriefing.load(from: url) == briefing)
    }

    /// Every place and route in the shipped config is a name the models can say.
    @Test func shippedPlacesExistInTheToolSchema() throws {
        let repo = BriefingFixtures.configURL.deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
        let schema = try String(contentsOf: repo.appending(path: "shared/tools.json"), encoding: .utf8)
        let config = try TripResearchConfig.load(from: BriefingFixtures.configURL)
        let pages = config.topics.flatMap { $0.pages ?? [] }
        #expect(pages.count >= 8)
        for page in pages {
            #expect(page.url.hasPrefix("https://") && !page.keep.isEmpty)
            #expect(Wording.violations(in: page.name).isEmpty)
            for pattern in page.keep { #expect(throws: Never.self) { try NSRegularExpression(pattern: pattern) } }
            for place in page.places ?? [] { #expect(schema.contains("\"\(place)\""), "\(place)") }
        }
    }
}

@Suite struct TavilyExtractRequests {
    @Test func sendsTheRightRequestAndNoProjectName() async throws {
        let body = Data(#"{"results":[{"url":"https://a.ch","raw_content":"Text."}],"failed_results":[{"url":"https://b.ch","error":"404"}]}"#.utf8)
        let session = VonageStub.session { request in
            #expect(request.url?.absoluteString == "https://api.tavily.com/extract" && request.method == "POST")
            return (200, body)
        }
        let pages = try await TavilyClient(apiKey: "k", session: session).extract(["https://a.ch", "https://b.ch"])
        #expect(pages == [TavilyPage(url: "https://a.ch", content: "Text.")])
        #expect(WebIdentity.userAgent == "Mozilla/5.0")
    }

    @Test(arguments: [(401, PartnerError.missingKey("Tavily rejected the API key (HTTP 401)")),
                      (429, PartnerError.failed("Tavily rate limit reached (HTTP 429): try again later")),
                      (200, PartnerError.failed("Tavily answer could not be read"))])
    func badAnswersAreErrors(_ status: Int, _ expected: PartnerError) async {
        let session = VonageStub.session { _ in (status, Data("oops".utf8)) }
        await #expect(throws: expected) { try await TavilyClient(apiKey: "k", session: session).extract(["https://a.ch"]) }
    }

    @Test func noKeyOrTooManyPagesSendsNothing() async {
        let session = VonageStub.session { _ in Issue.record("a request was sent"); return (200, Data()) }
        await #expect(throws: PartnerError.self) { try await TavilyClient(apiKey: " ", session: session).extract(["https://a.ch"]) }
        await #expect(throws: PartnerError.self) {
            try await TavilyClient(apiKey: "k", session: session).extract(Array(repeating: "https://a.ch", count: 21))
        }
    }
}

@Suite struct BriefingAutoRefreshTests {
    actor Calls { var n = 0; func add() { n += 1 } }
    let now = Pages.date("2026-11-28T20:00:00Z")

    func stored(hoursOld: Double) -> TripBriefing {
        TripBriefing(region: "Z", createdAt: now.addingTimeInterval(-hoursOld * 3600), items: [])
    }

    @Test func onlyWhenOldAndOnline() async {
        let calls = Calls()
        func auto(_ briefing: TripBriefing?) -> BriefingAutoRefresh {
            BriefingAutoRefresh(stored: { briefing }, refresh: { await calls.add(); return self.stored(hoursOld: 0) }, now: { now })
        }
        #expect(await auto(stored(hoursOld: 1)).refreshIfDue(connectivity: FixedConnectivity(online: true)) == .current)
        let old = auto(stored(hoursOld: 13))
        #expect(await old.refreshIfDue(connectivity: FixedConnectivity(online: false)) == .offline)
        #expect(await calls.n == 0)
        #expect(await old.refreshIfDue(connectivity: FixedConnectivity(online: true)) == .updated)  // not held back by the offline try
        #expect(await old.refreshIfDue(connectivity: FixedConnectivity(online: true)) == .tooSoon)
        #expect(await auto(nil).refreshIfDue(connectivity: FixedConnectivity(online: true)) == .updated)
        #expect(await auto(stored(hoursOld: -5)).refreshIfDue(connectivity: FixedConnectivity(online: true)) == .updated)  // dated ahead
        #expect(await calls.n == 3)
    }

    @Test func anIncompleteBriefingIsTriedAgainSooner() async {
        let incomplete = TripBriefing(region: "Z", createdAt: now.addingTimeInterval(-3 * 3600), items: [],
                                      errors: [.init(id: "huts", message: "x")])
        let auto = BriefingAutoRefresh(stored: { incomplete }, refresh: { incomplete }, now: { now })
        #expect(await auto.refreshIfDue(connectivity: FixedConnectivity(online: true)) == .updated)
    }

    /// Waits for a condition instead of a fixed time: a loaded Mac must not fail the test.
    func until(_ condition: () async -> Bool) async throws {
        for _ in 0..<3000 where await !condition() { try await Task.sleep(for: .milliseconds(10)) }
        #expect(await condition())
    }

    @Test(.timeLimit(.minutes(2))) func steadySignalStillRetriesAndAStoppedNetworkCanStartAgain() async throws {
        let calls = Calls()
        let network = NetworkConnectivity()
        network.receive(online: true)
        let auto = BriefingAutoRefresh(stored: { nil }, refresh: { await calls.add(); throw PartnerError.failed("x") },
                                       now: { Date() })
        await auto.start(network: network, every: .milliseconds(20))
        try await until { await calls.n >= 1 }
        try await Task.sleep(for: .milliseconds(150))
        #expect(await calls.n == 1)  // checked often, sent once: the half hour between tries holds
        network.stop()
        try await Task.sleep(for: .milliseconds(100))
        let second = Calls()
        let later = BriefingAutoRefresh(stored: { nil }, refresh: { await second.add(); throw PartnerError.failed("x") })
        network.receive(online: true)
        await later.start(network: network, every: .milliseconds(20))
        try await until { await second.n >= 1 }
        #expect(await second.n == 1)
        await later.stop()
        await auto.stop()
    }

    @Test func twoCallersSendOnce() async {
        let calls = Calls()
        let auto = BriefingAutoRefresh(stored: { nil }, refresh: {
            await calls.add(); try await Task.sleep(for: .milliseconds(50)); return self.stored(hoursOld: 0)
        }, now: { now })
        async let a = auto.refreshIfDue(connectivity: FixedConnectivity(online: true))
        async let b = auto.refreshIfDue(connectivity: FixedConnectivity(online: true))
        #expect(Set([await a, await b]) == [.updated, .tooSoon])
        #expect(await calls.n == 1)
    }

    @Test func aFailureWaitsAndIsNotACrash() async {
        let auto = BriefingAutoRefresh(stored: { nil }, refresh: { throw PartnerError.offline }, now: { now })
        #expect(await auto.refreshIfDue(connectivity: FixedConnectivity(online: true)) == .failed)
        #expect(await auto.refreshIfDue(connectivity: FixedConnectivity(online: true)) == .tooSoon)
    }
}

@Suite struct KeyChecks {
    func check(_ status: Int, _ body: String = "{}") -> KeyCheck {
        KeyCheck(session: VonageStub.session { _ in (status, Data(body.utf8)) })
    }

    @Test func readsEachServicesAnswer() async {
        #expect(await check(200, #"{"account":{"plan_usage":23,"plan_limit":1000}}"#).tavily("k") == .works("23 of 1000 credits used"))
        #expect(await check(200, #"{"remaining_credits":119586}"#).gradium("k") == .works("119586 credits left"))
        #expect(await check(200, #"{"value":21.81755}"#).vonage(key: "k", secret: "s") == .works("balance 21.82"))
    }

    @Test func saysWhatIsWrongWithoutTheKey() async {
        #expect(await check(401).gradium("very-secret") == .rejected)
        #expect(await check(503).tavily("very-secret") == .unreachable("HTTP 503"))
        #expect(await check(200).tavily("") == .missing)
        #expect(await check(200).vonage(key: "k", secret: nil) == .missing)
        #expect(!"\(await check(401).vonage(key: "very-secret", secret: "very-secret"))".contains("very-secret"))
    }
}
