import Foundation
import SummitContract

// Tavily web search, used only before a trip (with signal) to fill the offline briefing. Never on the core path.
// The key is passed in by the app (SummitSecrets.tavilyAPIKey). It goes into the Authorization header and nowhere
// else: no error text, log line or stored file ever contains it.

/// Search settings for one Tavily query (POST /search body fields).
public struct TavilySearchOptions: Sendable, Equatable, Codable {
    public enum Depth: String, Sendable, Codable { case basic, advanced }
    public enum Topic: String, Sendable, Codable { case general, news }
    public enum TimeRange: String, Sendable, Codable { case day, week, month, year }

    public var depth: Depth
    public var maxResults: Int
    public var topic: Topic
    public var timeRange: TimeRange?
    public var includeDomains: [String]?

    public init(depth: Depth = .basic, maxResults: Int = 5, topic: Topic = .general, timeRange: TimeRange? = nil,
                includeDomains: [String]? = nil) {
        self.depth = depth; self.maxResults = maxResults; self.topic = topic
        self.timeRange = timeRange; self.includeDomains = includeDomains
    }
}

/// One search hit, as Tavily returns it.
public struct TavilyResult: Sendable, Equatable, Codable {
    public let title: String
    public let url: String
    public let content: String
    public let score: Double?
    public let publishedDate: String?

    public init(title: String, url: String, content: String, score: Double? = nil, publishedDate: String? = nil) {
        self.title = title; self.url = url; self.content = content; self.score = score; self.publishedDate = publishedDate
    }

    enum CodingKeys: String, CodingKey {
        case title, url, content, score
        case publishedDate = "published_date"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        url = try c.decode(String.self, forKey: .url)
        title = try c.decodeIfPresent(String.self, forKey: .title) ?? ""
        content = try c.decodeIfPresent(String.self, forKey: .content) ?? ""
        score = try? c.decodeIfPresent(Double.self, forKey: .score)
        publishedDate = try? c.decodeIfPresent(String.self, forKey: .publishedDate)
    }
}

/// Anything that can run a Tavily search. `TavilyClient` is the real one; the briefing builder takes this.
public protocol TavilySearching: Sendable {
    func search(_ query: String, options: TavilySearchOptions) async throws -> [TavilyResult]
}

/// `ResearchClient` over Tavily's REST search API.
public struct TavilyClient: ResearchClient, TavilySearching {
    public static let defaultEndpoint = URL(string: "https://api.tavily.com/search")!
    /// Tavily rejects longer queries.
    public static let maxQueryLength = 400
    /// Tavily's allowed range for `max_results`; anything outside is held to it rather than rejected by the API.
    public static let resultRange = 1...20

    let apiKey: String
    private let session: URLSession
    private let endpoint: URL
    private let timeout: TimeInterval
    private let defaults: TavilySearchOptions
    private let now: @Sendable () -> Date

    /// - Parameters:
    ///   - session: inject one with a stub `URLProtocol` in tests; `.shared` in the app.
    ///   - defaults: options `research(_:)` uses (basic depth, 5 results, general topic).
    public init(apiKey: String, session: URLSession = .shared, endpoint: URL = TavilyClient.defaultEndpoint,
                timeout: TimeInterval = 20, defaults: TavilySearchOptions = TavilySearchOptions(),
                now: @escaping @Sendable () -> Date = { Date() }) {
        self.apiKey = apiKey.trimmingCharacters(in: .whitespacesAndNewlines)
        self.session = session; self.endpoint = endpoint; self.timeout = timeout
        self.defaults = defaults; self.now = now
    }

    public func research(_ query: String) async throws -> [ResearchNote] {
        let results = try await search(query, options: defaults)
        let fetched = now()
        return results.map { ResearchNote(title: $0.title, summary: $0.content, url: $0.url, fetchedAt: fetched) }
    }

    public func search(_ query: String, options: TavilySearchOptions) async throws -> [TavilyResult] {
        guard !apiKey.isEmpty else { throw PartnerError.missingKey("TAVILY_API_KEY is not set") }
        let request = try makeRequest(query: query, options: options)
        let (data, response) = try await send(request)
        try Self.check(response)
        do {
            return try JSONDecoder().decode(TavilyResponse.self, from: data).results
        } catch {
            throw PartnerError.failed("Tavily answer could not be read")
        }
    }

    /// The exact request sent (visible for tests).
    func makeRequest(query: String, options: TavilySearchOptions) throws -> URLRequest {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { throw PartnerError.failed("Tavily query is empty") }
        guard trimmed.count < Self.maxQueryLength else {
            throw PartnerError.failed("Tavily query is too long (\(trimmed.count) characters, under 400 allowed)")
        }
        var request = URLRequest(url: endpoint, timeoutInterval: timeout)
        request.httpMethod = "POST"
        setHeaders(on: &request)
        request.httpBody = try JSONEncoder().encode(TavilyRequestBody(query: trimmed, options: options))
        return request
    }

    func send(_ request: URLRequest) async throws -> (Data, URLResponse) {
        do {
            return try await session.data(for: request)
        } catch let error as URLError where error.code == .cancelled {
            throw CancellationError()
        } catch let error as URLError {
            throw Self.partnerError(for: error, timeout: timeout)
        } catch is CancellationError {
            throw CancellationError()
        } catch {
            throw PartnerError.failed("Tavily request failed")
        }
    }

    func setHeaders(on request: inout URLRequest) {
        request.setValue("Bearer \(apiKey)", forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue(WebIdentity.userAgent, forHTTPHeaderField: "User-Agent")
    }

    static func partnerError(for error: URLError, timeout: TimeInterval) -> PartnerError {
        switch error.code {
        case .timedOut:
            return .failed("Tavily did not answer within \(Int(timeout)) s")
        case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed, .internationalRoamingOff,
             .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed:
            return .offline
        default:
            // Only the numeric code: URLError's own text can carry the request URL.
            return .failed("Tavily request failed (network error \(error.code.rawValue))")
        }
    }

    static func check(_ response: URLResponse) throws {
        guard let http = response as? HTTPURLResponse else { throw PartnerError.failed("Tavily gave no HTTP answer") }
        switch http.statusCode {
        case 200: return
        case 401, 403: throw PartnerError.missingKey("Tavily rejected the API key (HTTP \(http.statusCode))")
        case 429: throw PartnerError.failed("Tavily rate limit reached (HTTP 429): try again later")
        default: throw PartnerError.failed("Tavily search failed (HTTP \(http.statusCode))")
        }
    }
}

// MARK: - Wire format

struct TavilyRequestBody: Encodable {
    let query: String
    let options: TavilySearchOptions

    enum CodingKeys: String, CodingKey {
        case query, topic
        case searchDepth = "search_depth", maxResults = "max_results", timeRange = "time_range"
        case includeAnswer = "include_answer", includeRawContent = "include_raw_content"
        case includeDomains = "include_domains"
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(query, forKey: .query)
        try c.encode(options.depth.rawValue, forKey: .searchDepth)
        let range = TavilyClient.resultRange
        try c.encode(min(max(options.maxResults, range.lowerBound), range.upperBound), forKey: .maxResults)
        try c.encode(options.topic.rawValue, forKey: .topic)
        try c.encodeIfPresent(options.timeRange?.rawValue, forKey: .timeRange)
        // Team rule: quoted web snippets with their source only, never a model-written answer.
        try c.encode(false, forKey: .includeAnswer)
        try c.encode(false, forKey: .includeRawContent)
        if let domains = options.includeDomains, !domains.isEmpty {
            try c.encode(domains, forKey: .includeDomains)
        }
    }
}

struct TavilyResponse: Decodable {
    let query: String?
    let results: [TavilyResult]
    let responseTime: Double?

    enum CodingKeys: String, CodingKey {
        case query, results
        case responseTime = "response_time"
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        query = try c.decodeIfPresent(String.self, forKey: .query)
        results = try c.decode([TavilyResult].self, forKey: .results)
        // Tavily has sent this as a number and as a string; neither matters for the briefing.
        responseTime = (try? c.decodeIfPresent(Double.self, forKey: .responseTime)) ?? nil
    }
}
