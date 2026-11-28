import Foundation
@testable import SummitPartners
import SummitContract
import Synchronization
import Testing

// MARK: - URLProtocol stub (no real network). Routes are keyed by host, so parallel tests never share one.

final class TavilyStubProtocol: URLProtocol, @unchecked Sendable {
    typealias Handler = @Sendable (URLRequest, Data) throws -> (status: Int, body: Data)
    struct Captured: Sendable { let request: URLRequest; let body: Data }

    static let routes = Mutex<[String: Handler]>([:])
    static let captured = Mutex<[String: [Captured]]>([:])

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let host = request.url?.host() ?? ""
        let body = request.httpBody ?? request.httpBodyStream.map(Self.readAll) ?? Data()
        Self.captured.withLock { $0[host, default: []].append(Captured(request: request, body: body)) }
        guard let handler = Self.routes.withLock({ $0[host] }) else {
            client?.urlProtocol(self, didFailWithError: URLError(.unsupportedURL)); return
        }
        do {
            let (status, data) = try handler(request, body)
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1",
                                           headerFields: ["Content-Type": "application/json"])!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    override func stopLoading() {}

    private static func readAll(_ stream: InputStream) -> Data {
        stream.open(); defer { stream.close() }
        var data = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while stream.hasBytesAvailable {
            let n = stream.read(&buffer, maxLength: buffer.count)
            if n <= 0 { break }
            data.append(buffer, count: n)
        }
        return data
    }
}

/// One stubbed Tavily endpoint on its own host.
struct TavilyStub {
    let host: String
    let session: URLSession
    var endpoint: URL { URL(string: "https://\(host)/search")! }

    init(host: String = "\(UUID().uuidString.lowercased()).tavily.test",
         handler: @escaping TavilyStubProtocol.Handler) {
        self.host = host
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [TavilyStubProtocol.self]
        session = URLSession(configuration: config)
        TavilyStubProtocol.routes.withLock { $0[host] = handler }
        TavilyStubProtocol.captured.withLock { $0[host] = [] }
    }

    var requests: [TavilyStubProtocol.Captured] { TavilyStubProtocol.captured.withLock { $0[host] ?? [] } }

    func client(key: String = TavilyFixtures.key, now: @escaping @Sendable () -> Date = { Date() }) -> TavilyClient {
        TavilyClient(apiKey: key, session: session, endpoint: endpoint, timeout: 5, now: now)
    }

    static func json(_ object: Any, status: Int = 200) -> TavilyStubProtocol.Handler {
        let data = try! JSONSerialization.data(withJSONObject: object)
        return { _, _ in (status, data) }
    }
}

enum TavilyFixtures {
    static let key = "tvly-TEST-0123456789abcdef"

    static func response(_ results: [[String: Any]], query: String = "q") -> [String: Any] {
        ["query": query, "results": results, "response_time": 0.42]
    }

    static func result(_ title: String, url: String, content: String, published: String? = nil,
                       score: Double = 0.8) -> [String: Any] {
        var r: [String: Any] = ["title": title, "url": url, "content": content, "score": score]
        if let published { r["published_date"] = published }
        return r
    }

    static func bodyJSON(_ data: Data) -> [String: Any] {
        (try? JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]
    }

    static func describeAll(_ error: Error) -> String {
        [String(describing: error), String(reflecting: error), error.localizedDescription,
         (error as NSError).description].joined(separator: " | ")
    }
}

// MARK: - Client tests

@Suite("TavilyTests")
struct TavilyTests {
    @Test func requestShape() async throws {
        #expect(TavilyClient.defaultEndpoint.absoluteString == "https://api.tavily.com/search")
        let stub = TavilyStub(host: "api.tavily.com", handler: TavilyStub.json(TavilyFixtures.response([])))
        let client = TavilyClient(apiKey: TavilyFixtures.key, session: stub.session)
        _ = try await client.search("Zermatt snow", options: TavilySearchOptions())
        _ = try await client.search("Hörnli hut", options: TavilySearchOptions(
            depth: .advanced, maxResults: 3, topic: .news, timeRange: .week, includeDomains: ["zermatt.ch"]))

        let requests = stub.requests
        try #require(requests.count == 2)
        let first = requests[0]
        #expect(first.request.url == TavilyClient.defaultEndpoint)
        #expect(first.request.httpMethod == "POST")
        #expect(first.request.value(forHTTPHeaderField: "Authorization") == "Bearer \(TavilyFixtures.key)")
        #expect(first.request.value(forHTTPHeaderField: "Content-Type") == "application/json")
        let body = TavilyFixtures.bodyJSON(first.body)
        #expect(body["query"] as? String == "Zermatt snow")
        #expect(body["search_depth"] as? String == "basic")
        #expect(body["max_results"] as? Int == 5)
        #expect(body["topic"] as? String == "general")
        #expect(body["include_answer"] as? Bool == false)
        #expect(body["include_raw_content"] as? Bool == false)
        #expect(body["time_range"] == nil)
        #expect(body["include_domains"] == nil)

        let second = TavilyFixtures.bodyJSON(requests[1].body)
        #expect(second["search_depth"] as? String == "advanced")
        #expect(second["max_results"] as? Int == 3)
        #expect(second["topic"] as? String == "news")
        #expect(second["time_range"] as? String == "week")
        #expect(second["include_domains"] as? [String] == ["zermatt.ch"])
        #expect(second["include_answer"] as? Bool == false)
    }

    @Test func parsesResultsIncludingMissingPublishedDate() async throws {
        let stub = TavilyStub(handler: TavilyStub.json(TavilyFixtures.response([
            TavilyFixtures.result("Hut news", url: "https://www.hoernlihuette.ch/en", content: "The hut opens in July.",
                                  published: "2026-11-20"),
            TavilyFixtures.result("Snow", url: "https://zermatt.ch/snow", content: "Fresh snow above 2500 m."),
        ])))
        let results = try await stub.client().search("huts", options: TavilySearchOptions())
        #expect(results.count == 2)
        #expect(results[0].publishedDate == "2026-11-20")
        #expect(results[0].score == 0.8)
        #expect(results[1].publishedDate == nil)
        #expect(results[1].content == "Fresh snow above 2500 m.")

        let fetched = Date(timeIntervalSince1970: 1_795_000_000)
        let notes = try await stub.client(now: { fetched }).research("huts")
        #expect(notes == [
            ResearchNote(title: "Hut news", summary: "The hut opens in July.", url: "https://www.hoernlihuette.ch/en",
                         fetchedAt: fetched),
            ResearchNote(title: "Snow", summary: "Fresh snow above 2500 m.", url: "https://zermatt.ch/snow",
                         fetchedAt: fetched),
        ])
    }

    @Test(arguments: [401, 403])
    func badKeyIsMissingKeyAndNeverLeaksTheKey(status: Int) async throws {
        let stub = TavilyStub(handler: TavilyStub.json(["detail": ["error": "Unauthorized"]], status: status))
        do {
            _ = try await stub.client().research("snow")
            Issue.record("expected an error")
        } catch let error as PartnerError {
            guard case .missingKey = error else { Issue.record("got \(error)"); return }
            #expect(!TavilyFixtures.describeAll(error).contains(TavilyFixtures.key))
            #expect(!TavilyFixtures.describeAll(error).contains("tvly-"))
        }
    }

    @Test func rateLimited() async throws {
        let stub = TavilyStub(handler: TavilyStub.json(["detail": "Too many"], status: 429))
        await #expect(throws: PartnerError.failed("Tavily rate limit reached (HTTP 429): try again later")) {
            _ = try await stub.client().research("snow")
        }
    }

    @Test func otherStatusCarriesTheCode() async throws {
        let stub = TavilyStub(handler: TavilyStub.json(["detail": "oops"], status: 502))
        do {
            _ = try await stub.client().research("snow")
            Issue.record("expected an error")
        } catch {
            #expect(error as? PartnerError == .failed("Tavily search failed (HTTP 502)"))
            #expect(!TavilyFixtures.describeAll(error).contains(TavilyFixtures.key))
        }
    }

    @Test(arguments: ["", "   \n"])
    func emptyKeyMakesNoRequest(key: String) async throws {
        let stub = TavilyStub(handler: TavilyStub.json(TavilyFixtures.response([])))
        do {
            _ = try await stub.client(key: key).research("snow")
            Issue.record("expected an error")
        } catch {
            guard case .missingKey? = error as? PartnerError else { Issue.record("got \(error)"); return }
        }
        #expect(stub.requests.isEmpty)
    }

    @Test func timeoutIsAClearError() async throws {
        let stub = TavilyStub { _, _ in throw URLError(.timedOut) }
        do {
            _ = try await stub.client().research("snow")
            Issue.record("expected an error")
        } catch {
            #expect(error as? PartnerError == .failed("Tavily did not answer within 5 s"))
        }
    }

    @Test func noConnectionIsOffline() async throws {
        let stub = TavilyStub { _, _ in throw URLError(.notConnectedToInternet) }
        await #expect(throws: PartnerError.offline) { _ = try await stub.client().research("snow") }
    }

    @Test func tooLongOrEmptyQueryMakesNoRequest() async throws {
        let stub = TavilyStub(handler: TavilyStub.json(TavilyFixtures.response([])))
        await #expect(throws: PartnerError.self) {
            _ = try await stub.client().research(String(repeating: "a", count: 400))
        }
        await #expect(throws: PartnerError.failed("Tavily query is empty")) {
            _ = try await stub.client().research("  ")
        }
        #expect(stub.requests.isEmpty)
    }

    @Test func unreadableAnswer() async throws {
        let stub = TavilyStub { _, _ in (200, Data("not json".utf8)) }
        await #expect(throws: PartnerError.failed("Tavily answer could not be read")) {
            _ = try await stub.client().research("snow")
        }
    }

    @Test func maxResultsIsHeldToTavilysRange() async throws {
        let stub = TavilyStub(handler: TavilyStub.json(TavilyFixtures.response([])))
        _ = try await stub.client().search("snow", options: TavilySearchOptions(maxResults: 50))
        _ = try await stub.client().search("snow", options: TavilySearchOptions(maxResults: 0))
        let sent = stub.requests.map { TavilyFixtures.bodyJSON($0.body)["max_results"] as? Int }
        #expect(sent == [20, 1])
    }

    @Test func cancelledRequestIsCancellationNotAFailure() async throws {
        let stub = TavilyStub { _, _ in throw URLError(.cancelled) }
        await #expect(throws: CancellationError.self) { _ = try await stub.client().research("snow") }
    }

    // Live: only with TAVILY_API_KEY set. One query, 3 results; prints titles only (never the key).
    static let liveKey = ProcessInfo.processInfo.environment["TAVILY_API_KEY"] ?? ""

    @Test(.enabled(if: !liveKey.isEmpty, "TAVILY_API_KEY not set"))
    func liveOneQuery() async throws {
        let client = TavilyClient(apiKey: Self.liveKey)
        let results = try await client.search("Zermatt Matterhorn mountain conditions",
                                              options: TavilySearchOptions(maxResults: 3, timeRange: .month))
        #expect(!results.isEmpty)
        #expect(results.count <= 3)
        for result in results {
            #expect(!result.url.isEmpty)
            print("Tavily live result: \(result.title)")
        }
    }
}
