import Foundation
import SummitContract

/// One page as Tavily read it (POST /extract, markdown).
public struct TavilyPage: Sendable, Equatable {
    public let url: String
    public let content: String

    public init(url: String, content: String) {
        self.url = url; self.content = content
    }
}

/// Anything that can read web pages through Tavily. `TavilyClient` is the real one.
public protocol TavilyExtracting: Sendable {
    /// The pages Tavily could read; unreadable ones are left out. Throws when the request itself failed.
    func extract(_ urls: [String]) async throws -> [TavilyPage]
}

extension TavilyClient: TavilyExtracting {
    public static let extractEndpoint = URL(string: "https://api.tavily.com/extract")!
    /// Tavily's limit per request.
    public static let maxExtractURLs = 20
    static let extractTimeout: TimeInterval = 60

    public func extract(_ urls: [String]) async throws -> [TavilyPage] {
        guard !apiKey.isEmpty else { throw PartnerError.missingKey("TAVILY_API_KEY is not set") }
        guard !urls.isEmpty else { return [] }
        guard urls.count <= Self.maxExtractURLs else {
            throw PartnerError.failed("Tavily reads at most \(Self.maxExtractURLs) pages at once")
        }
        var request = URLRequest(url: Self.extractEndpoint, timeoutInterval: Self.extractTimeout)
        request.httpMethod = "POST"
        setHeaders(on: &request)
        request.httpBody = try JSONEncoder().encode(ExtractBody(urls: urls))
        let (data, response) = try await send(request)
        try Self.check(response)
        do {
            return try JSONDecoder().decode(ExtractResponse.self, from: data).results.map {
                TavilyPage(url: $0.url, content: $0.rawContent ?? "")
            }
        } catch {
            throw PartnerError.failed("Tavily answer could not be read")
        }
    }

    private struct ExtractBody: Encodable {
        let urls: [String]
        let depth = "basic"
        let format = "markdown"

        enum CodingKeys: String, CodingKey { case urls, format, depth = "extract_depth" }
    }

    private struct ExtractResponse: Decodable {
        struct Page: Decodable {
            let url: String
            let rawContent: String?

            enum CodingKeys: String, CodingKey { case url, rawContent = "raw_content" }
        }
        let results: [Page]
    }
}
