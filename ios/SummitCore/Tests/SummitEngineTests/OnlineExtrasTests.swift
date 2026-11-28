import Foundation
import SummitCore
import Synchronization
import Testing

/// Answers every request of one session from a closure; nothing leaves the Mac.
final class OnlineStub: URLProtocol, @unchecked Sendable {
    struct Request: Sendable { let host: String; let authorization: String?; let body: String }
    typealias Handler = @Sendable (Request) throws -> (Int, String)
    static let tokenHeader = "X-Online-Stub"
    private static let handlers = Mutex<[String: Handler]>([:])

    static func session(_ handler: @escaping Handler) -> URLSession {
        let token = UUID().uuidString
        handlers.withLock { $0[token] = handler }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [OnlineStub.self]
        configuration.httpAdditionalHeaders = [tokenHeader: token]
        return URLSession(configuration: configuration)
    }

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}

    override func startLoading() {
        let token = request.value(forHTTPHeaderField: Self.tokenHeader) ?? ""
        guard let handler = Self.handlers.withLock({ $0[token] }) else {
            client?.urlProtocol(self, didFailWithError: URLError(.unsupportedURL)); return
        }
        do {
            let (status, text) = try handler(Request(host: request.url?.host() ?? "",
                                                     authorization: request.value(forHTTPHeaderField: "Authorization"),
                                                     body: Self.body(of: request)))
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1",
                                           headerFields: ["Content-Type": "application/json"])!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Data(text.utf8))
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    private static func body(of request: URLRequest) -> String {
        if let data = request.httpBody { return String(decoding: data, as: UTF8.self) }
        guard let stream = request.httpBodyStream else { return "" }
        stream.open()
        defer { stream.close() }
        var data = Data(), buffer = [UInt8](repeating: 0, count: 4096)
        while stream.hasBytesAvailable {
            let n = stream.read(&buffer, maxLength: buffer.count)
            if n <= 0 { break }
            data.append(buffer, count: n)
        }
        return String(decoding: data, as: UTF8.self)
    }
}

/// A count that a stub can raise from any thread.
final class Counter: Sendable {
    private let value = Mutex(0)
    func add() { value.withLock { $0 += 1 } }
    var count: Int { value.withLock { $0 } }
}

/// A small SummitAssets folder (no models) and the phone's writable folder, in a temporary place.
struct FakeInstall {
    let root = FileManager.default.temporaryDirectory.appending(path: "summit-install-\(UUID().uuidString)")
    var assets: URL { root.appending(path: "App/SummitAssets") }
    var writable: URL { root.appending(path: "Support/SummitModels") }
    var data: URL { assets.appending(path: "terrain/public/data") }
    var bulletins: URL { root.appending(path: "Support/SummitBulletins") }
    static let bulletinFiles = ["slf_bulletin.geojson", "slf_zermatt.json", "slf_bulletin.json"]
    static let keys = ["TAVILY_API_KEY": "test-tavily", "VONAGE_API_KEY": "test-key", "VONAGE_API_SECRET": "test-secret"]

    init() throws {
        let fm = FileManager.default, repo = PipelinePaths.repo
        try fm.createDirectory(at: assets.appending(path: "Config"), withIntermediateDirectories: true)
        try fm.createDirectory(at: data, withIntermediateDirectories: true)
        for name in ["summit-models.json", "trip-research.json"] {
            try fm.copyItem(at: repo.appending(path: "ios/SummitCore/Config/\(name)"),
                            to: assets.appending(path: "Config/\(name)"))
        }
        try fm.copyItem(at: repo.appending(path: "shared"), to: assets.appending(path: "shared"))
        for name in Self.bulletinFiles {
            try fm.copyItem(at: repo.appending(path: "terrain/public/data/\(name)"), to: data.appending(path: name))
        }
    }

    func open(_ keys: [String: String] = FakeInstall.keys) throws -> SummitApp {
        try SummitApp.fromFolder(assets, writableModels: writable, environment: keys)
    }

    func remove() { try? FileManager.default.removeItem(at: root) }
}

/// Tavily through the functions the app calls.
@Suite struct TripBriefingFromTheApp {
    /// Tavily's answer for the shipped config's pages, one of which has a sentence the config quotes.
    static let hits = #"{"results":[{"url":"https://monterosahuette.ch/?lang=en","raw_content":"**The Monte Rosa Hut is closed.**"}]}"#

    @Test func noBriefingIsNil() throws {
        let install = try FakeInstall(); defer { install.remove() }
        #expect(try install.open().tripBriefing() == nil)
    }

    @Test func refreshSavesAndWinsOverTheShippedOne() async throws {
        let install = try FakeInstall(); defer { install.remove() }
        let summit = try install.open()
        let old = TripBriefing(region: "Shipped", createdAt: Date(timeIntervalSince1970: 1_790_000_000), validHours: 72,
                               items: [], errors: [])
        try FileManager.default.createDirectory(at: summit.bundledBriefingFile.deletingLastPathComponent(),
                                                withIntermediateDirectories: true)
        try old.save(to: summit.bundledBriefingFile)
        #expect(summit.tripBriefing()?.region == "Shipped")

        let wrongKey = Counter()
        let session = OnlineStub.session { request in
            if request.authorization != "Bearer test-tavily" { wrongKey.add() }
            return (200, Self.hits)
        }
        let briefing = try await summit.refreshTripBriefing(connectivity: FixedConnectivity(online: true), session: session)
        #expect(wrongKey.count == 0)
        #expect(briefing.items.contains { !$0.notes.isEmpty })
        // A new start of the app reads it back, as cards with their label.
        let again = try #require(try install.open().tripBriefing())
        #expect(again.region == "Zermatt / Matterhorn")
        #expect(!again.cards(now: Date()).isEmpty)
        // The key is in the request only, never in the saved file.
        #expect(!(try String(contentsOf: summit.refreshedBriefingFile, encoding: .utf8)).contains("test-tavily"))
    }

    @Test func theNewerOfTheTwoIsShown() throws {
        let install = try FakeInstall(); defer { install.remove() }
        let summit = try install.open()
        func make(_ region: String, _ hoursOld: Double) -> TripBriefing {
            TripBriefing(region: region, createdAt: Date().addingTimeInterval(-hoursOld * 3600), items: [])
        }
        try make("Refreshed", 24).save(to: summit.refreshedBriefingFile)
        try make("Shipped", 2).save(to: summit.bundledBriefingFile)
        #expect(summit.tripBriefing()?.region == "Shipped")
        try make("Wrong clock", -48).save(to: summit.refreshedBriefingFile)
        #expect(summit.tripBriefing()?.region == "Shipped")
    }

    @Test func aPartialFirstRefreshKeepsTheShippedTopics() async throws {
        let install = try FakeInstall(); defer { install.remove() }
        let summit = try install.open()
        try TripBriefing(region: "Shipped", createdAt: Date().addingTimeInterval(-13 * 3600), items: [
            .init(id: "trails", title: "Trails", query: "q", notes: [
                .init(title: "", url: "https://zermatt.swiss/x", snippet: "Closed trail section: A to B", label: "Europaweg",
                      places: ["Zermatt"])])]).save(to: summit.bundledBriefingFile)
        let session = OnlineStub.session { request in
            if request.body.contains("monterosahuette") { return (200, Self.hits) }
            return (500, "{}")
        }
        _ = try await summit.refreshTripBriefing(connectivity: FixedConnectivity(online: true), session: session)
        let cards = try #require(summit.tripBriefing()).cards(about: ["Zermatt"], now: Date())
        #expect(cards.first?.summary.contains("Closed trail section: A to B") == true)
    }

    @Test func aDamagedRefreshedBriefingFallsBackToTheShippedOne() throws {
        let install = try FakeInstall(); defer { install.remove() }
        let summit = try install.open()
        let fm = FileManager.default
        try fm.createDirectory(at: summit.bundledBriefingFile.deletingLastPathComponent(), withIntermediateDirectories: true)
        try fm.createDirectory(at: summit.appFiles, withIntermediateDirectories: true)
        try TripBriefing(region: "Shipped", createdAt: Date(timeIntervalSince1970: 1_790_000_000), validHours: 72,
                         items: [], errors: []).save(to: summit.bundledBriefingFile)
        try Data("{broken".utf8).write(to: summit.refreshedBriefingFile)
        #expect(summit.tripBriefing()?.region == "Shipped")
    }

    @Test func offlineAndNoKeySendNothing() async throws {
        let install = try FakeInstall(); defer { install.remove() }
        let calls = Counter()
        let session = OnlineStub.session { _ in calls.add(); return (200, Self.hits) }
        await #expect(throws: PartnerError.offline) {
            try await install.open().refreshTripBriefing(connectivity: FixedConnectivity(online: false), session: session)
        }
        await #expect(throws: PartnerError.missingKey("TAVILY_API_KEY")) {
            try await install.open([:]).refreshTripBriefing(connectivity: FixedConnectivity(online: true), session: session)
        }
        #expect(calls.count == 0)
    }
}

/// Vonage through the functions the app calls.
@Suite struct OutboxFromTheApp {
    static let number = "41791234567"
    static let accepted = #"{"message-count":"1","messages":[{"to":"41791234567","message-id":"m1","status":"0"}]}"#

    static func report() -> EmergencyReport {
        EmergencyReport(call: ToolCall(name: "create_emergency_report", arguments: [JSONMember("incident_type", .string("fall"))]),
                        createdAt: Date(timeIntervalSince1970: 1_795_000_000), position: nil, lv95: nil,
                        nearestPlace: nil, transcript: "my friend fell", readout: "", sms: "Emergency in the mountains.",
                        cards: [])
    }

    @Test func contactsAreSavedAndADamagedFileIsAnError() throws {
        let install = try FakeInstall(); defer { install.remove() }
        let summit = try install.open()
        #expect(try summit.trustedContacts().contacts.isEmpty)
        try summit.saveTrustedContacts(TrustedContacts().adding(name: "Test", number: "079 123 45 67"))
        #expect(try install.open().trustedContacts().numbers == [Self.number])
        try Data("{broken".utf8).write(to: summit.contactsFile)
        #expect(throws: PartnerError.self) { try summit.trustedContacts() }
    }

    @Test func missingKeysAreNamed() throws {
        let install = try FakeInstall(); defer { install.remove() }
        #expect(throws: PartnerError.missingKey("VONAGE_API_KEY")) {
            try install.open([:]).makeOutbox(connectivity: FixedConnectivity(online: true))
        }
    }

    @Test func aReportQueuedOfflineGoesOutOnceAfterARestart() async throws {
        let install = try FakeInstall(); defer { install.remove() }
        let sent = Counter(), wrong = Counter()
        let session = OnlineStub.session { request in
            sent.add()
            if !request.body.contains("to=\(Self.number)") || !request.body.contains("api_key=test-key") { wrong.add() }
            return (200, Self.accepted)
        }
        // Offline: queued, nothing sent.
        let first = try install.open()
        let contacts = try TrustedContacts().adding(name: "Test", number: Self.number)
        try first.saveTrustedContacts(contacts)
        let offline = try first.makeOutbox(connectivity: FixedConnectivity(online: false), session: session)
        try await offline.enqueue(Self.report(), contacts: first.trustedContacts())
        #expect(await offline.flush().online == false)
        #expect(sent.count == 0)
        // The app restarts with signal: it goes out once, and never again.
        let outbox = try install.open().makeOutbox(connectivity: FixedConnectivity(online: true), session: session)
        #expect(await outbox.pending.count == 1)
        #expect(await outbox.flush().delivered.count == 1)
        _ = await outbox.flush()
        let third = try install.open().makeOutbox(connectivity: FixedConnectivity(online: true), session: session)
        _ = await third.flush()
        #expect(sent.count == 1 && wrong.count == 0)
        // The keys are not in the saved outbox.
        #expect(!(try String(contentsOf: first.outboxFile, encoding: .utf8)).contains("test-secret"))
    }

    @Test func aRefusedTextStaysQueued() async throws {
        let install = try FakeInstall(); defer { install.remove() }
        let session = OnlineStub.session { _ in
            (200, #"{"message-count":"1","messages":[{"status":"29","error-text":"Non-Whitelisted Destination"}]}"#)
        }
        let outbox = try install.open().makeOutbox(connectivity: FixedConnectivity(online: true), session: session)
        try await outbox.enqueue(Self.report(), contacts: [Self.number])
        let summary = await outbox.flush()
        #expect(summary.delivered.isEmpty && summary.failed.count == 1)
        #expect(await outbox.pending.count == 1)
    }
}

/// The bulletin shipped in the app reaches the folder the map page reads, and never replaces a newer download.
@Suite struct ShippedBulletin {
    static let shippedDate = "2026-11-27T16:00:00Z"

    func move(_ file: URL, to day: String) throws {
        let text = try String(contentsOf: file, encoding: .utf8).replacingOccurrences(of: Self.shippedDate, with: day)
        try Data(text.utf8).write(to: file, options: .atomic)
    }

    @Test func firstLaunchCopiesAllThreeFiles() throws {
        let install = try FakeInstall(); defer { install.remove() }
        _ = try install.open()
        for name in FakeInstall.bulletinFiles {
            #expect(try Data(contentsOf: install.bulletins.appending(path: name))
                == Data(contentsOf: install.data.appending(path: name)))
        }
    }

    @Test func aNewerDownloadIsKept() throws {
        let install = try FakeInstall(); defer { install.remove() }
        _ = try install.open()
        let cached = install.bulletins.appending(path: "slf_bulletin.json")
        try move(cached, to: "2026-11-28T16:00:00Z")
        let before = try Data(contentsOf: cached)
        _ = try install.open()
        #expect(try Data(contentsOf: cached) == before)
    }

    @Test func anAppUpdateWithANewerBulletinReplacesTheOldCache() throws {
        let install = try FakeInstall(); defer { install.remove() }
        _ = try install.open()
        let shipped = install.data.appending(path: "slf_bulletin.json")
        try move(shipped, to: "2026-11-28T16:00:00Z")
        _ = try install.open()
        #expect(try Data(contentsOf: install.bulletins.appending(path: "slf_bulletin.json")) == Data(contentsOf: shipped))
    }

    @Test func aDamagedCacheIsReplaced() throws {
        let install = try FakeInstall(); defer { install.remove() }
        _ = try install.open()
        let cached = install.bulletins.appending(path: "slf_bulletin.json")
        try Data("{broken".utf8).write(to: cached)
        _ = try install.open()
        #expect(try Data(contentsOf: cached) == Data(contentsOf: install.data.appending(path: "slf_bulletin.json")))
    }
}

/// The stored briefing shows up in normal turns: quotes about the places the turn is about.
@Suite(.enabled(if: PipelinePaths.hasPacks)) struct WebCardsInATurn {
    typealias K = ScriptedModel.Key
    static let when = ISO8601DateFormatter().date(from: "2026-11-28T20:00:00Z")!
    static let briefing = TripBriefing(region: "Zermatt", createdAt: when, items: [
        .init(id: "huts", title: "Huts", query: "q", notes: [
            .init(title: "", url: "https://monterosahuette.ch", snippet: "The Monte Rosa Hut is closed.",
                  label: "Monte Rosa hut", places: ["Monte Rosa hut", "Monte Rosa hut trail"])])])

    func plan(_ said: String, _ label: String, _ call: String, briefing: TripBriefing? = briefing) async throws -> TurnPlan {
        let role: ModelRole = label == "emergency" ? .emergency : .controller
        return try await SummitPipeline(model: ScriptedModel(answers: [K(.router, said): label, K(role, said): call]),
                                        describer: FakeDescriber(text: ""), resources: PipelinePaths.resources,
                                        location: FixedLocation.hornliHut, briefing: { briefing }, now: { Self.when })
            .handle(transcript: said)
    }

    @Test func aTurnAboutThePlaceCarriesTheQuoteButDoesNotSpeakIt() async throws {
        let plan = try await plan("fly to the monte rosa hut", "controller",
                                  ScriptedModel.toolCall("fly_to", [("place", "Monte Rosa hut")]))
        #expect(plan.webCards.map(\.summary) == ["Monte Rosa hut: The Monte Rosa Hut is closed. (monterosahuette.ch)"])
        #expect(plan.webCards[0].steps[0].contains("not checked by the team"))
        #expect(plan.sentence == nil && plan.cards.isEmpty)
    }

    @Test func routesCountToo() async throws {
        let plan = try await plan("show the monte rosa trail", "controller",
                                  ScriptedModel.toolCall("show_route", [("route", "Monte Rosa hut trail")]))
        #expect(plan.webCards.count == 1)
    }

    @Test func otherPlacesNoBriefingAndEmergenciesShowNone() async throws {
        let fly = { (place: String) in ScriptedModel.toolCall("fly_to", [("place", place)]) }
        #expect(try await plan("a", "controller", fly("Furi")).webCards.isEmpty)
        #expect(try await plan("b", "controller", fly("Monte Rosa hut"), briefing: nil).webCards.isEmpty)
        let emergency = try await plan("help at the monte rosa hut", "emergency", "broken")
        #expect(emergency.emergency != nil && emergency.webCards.isEmpty)
    }
}
