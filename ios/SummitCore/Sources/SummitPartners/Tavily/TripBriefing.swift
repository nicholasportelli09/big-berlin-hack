import Foundation
import SummitContract

// Pre-trip research: with signal, run the topics in Config/trip-research.json through Tavily and keep the quoted
// snippets on the phone as a JSON file. Offline, the app reads that file and shows it as cards, always labelled
// "Web research from <date>, not checked by the team." and marked out of date after `valid_hours`.

/// One research topic from `Config/trip-research.json`.
public struct TripResearchTopic: Codable, Sendable, Equatable {
    public let id: String
    public let title: String
    public let query: String
    public let topic: TavilySearchOptions.Topic
    public let timeRange: TavilySearchOptions.TimeRange?
    public let includeDomains: [String]?
    /// A quoted snippet must contain one of these, or it is dropped (ski lockers under "huts"). nil = any.
    public let requireTerms: [String]?

    public init(id: String, title: String, query: String, topic: TavilySearchOptions.Topic = .general,
                timeRange: TavilySearchOptions.TimeRange? = nil, includeDomains: [String]? = nil,
                requireTerms: [String]? = nil) {
        self.id = id; self.title = title; self.query = query; self.topic = topic
        self.timeRange = timeRange; self.includeDomains = includeDomains; self.requireTerms = requireTerms
    }

    enum CodingKeys: String, CodingKey {
        case id, title, query, topic
        case timeRange = "time_range", includeDomains = "include_domains", requireTerms = "require_terms"
    }
}

/// `Config/trip-research.json`.
public struct TripResearchConfig: Codable, Sendable, Equatable {
    public let region: String
    public let validHours: Int
    public let maxResults: Int
    public let searchDepth: TavilySearchOptions.Depth
    public let topics: [TripResearchTopic]
    /// A result must mention one of these (title, snippet or address) to be kept: drops pages about other places
    /// (a live run returned forecasts for Texas). nil = keep everything.
    public let regionTerms: [String]?
    /// A result that mentions one of these is dropped (another "Matterhorn": Matterhorn Peak in California).
    public let excludeTerms: [String]?

    public init(region: String, validHours: Int = 72, maxResults: Int = 5,
                searchDepth: TavilySearchOptions.Depth = .basic, topics: [TripResearchTopic],
                regionTerms: [String]? = nil, excludeTerms: [String]? = nil) {
        self.region = region; self.validHours = validHours; self.maxResults = maxResults
        self.searchDepth = searchDepth; self.topics = topics; self.regionTerms = regionTerms
        self.excludeTerms = excludeTerms
    }

    enum CodingKeys: String, CodingKey {
        case region, topics
        case validHours = "valid_hours", maxResults = "max_results", searchDepth = "search_depth"
        case regionTerms = "region_terms", excludeTerms = "exclude_terms"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        region = try c.decode(String.self, forKey: .region)
        validHours = try c.decodeIfPresent(Int.self, forKey: .validHours) ?? 72
        maxResults = try c.decodeIfPresent(Int.self, forKey: .maxResults) ?? 5
        searchDepth = try c.decodeIfPresent(TavilySearchOptions.Depth.self, forKey: .searchDepth) ?? .basic
        topics = try c.decode([TripResearchTopic].self, forKey: .topics)
        regionTerms = try c.decodeIfPresent([String].self, forKey: .regionTerms)
        excludeTerms = try c.decodeIfPresent([String].self, forKey: .excludeTerms)
    }

    public static func load(from url: URL) throws -> TripResearchConfig {
        try JSONDecoder().decode(TripResearchConfig.self, from: Data(contentsOf: url))
    }

    func options(for topic: TripResearchTopic) -> TavilySearchOptions {
        TavilySearchOptions(depth: searchDepth, maxResults: maxResults, topic: topic.topic,
                            timeRange: topic.timeRange, includeDomains: topic.includeDomains)
    }
}

/// The stored briefing (the JSON file on the phone).
public struct TripBriefing: Codable, Sendable, Equatable {
    public struct Note: Codable, Sendable, Equatable {
        public let title: String
        public let url: String
        public let snippet: String
        public let published: String?
        public let score: Double?
        public init(title: String, url: String, snippet: String, published: String? = nil, score: Double? = nil) {
            self.title = title; self.url = url; self.snippet = snippet; self.published = published; self.score = score
        }
    }

    public struct Item: Codable, Sendable, Equatable {
        public let id: String
        public let title: String
        public let query: String
        public let notes: [Note]
        /// Set only on an item kept from an earlier briefing because this topic failed on refresh: its own
        /// research date. nil = the briefing's `created_at`.
        public let fetchedAt: Date?
        public init(id: String, title: String, query: String, notes: [Note], fetchedAt: Date? = nil) {
            self.id = id; self.title = title; self.query = query; self.notes = notes; self.fetchedAt = fetchedAt
        }

        enum CodingKeys: String, CodingKey {
            case id, title, query, notes
            case fetchedAt = "fetched_at"
        }
    }

    public struct TopicError: Codable, Sendable, Equatable {
        public let id: String
        public let message: String
        public init(id: String, message: String) { self.id = id; self.message = message }
    }

    public let region: String
    public let createdAt: Date
    public let validHours: Int
    public let items: [Item]
    public let errors: [TopicError]

    public init(region: String, createdAt: Date, validHours: Int = 72, items: [Item], errors: [TopicError] = []) {
        self.region = region; self.createdAt = createdAt; self.validHours = validHours
        self.items = items; self.errors = errors
    }

    enum CodingKeys: String, CodingKey {
        case region, items, errors
        case createdAt = "created_at", validHours = "valid_hours"
    }

    /// The longest a briefing counts as current, whatever its file says (team rule: 72 hours).
    public static let maxValidHours = 72
    /// A date this far ahead of the phone's clock means its age is unknown, so it is treated as out of date.
    static let clockTolerance: TimeInterval = 3600

    /// `valid_hours` from the file, held to 0...72 so an edited or odd file can never keep old research "current".
    public var effectiveValidHours: Int { min(max(validHours, 0), Self.maxValidHours) }

    /// True when older than `valid_hours` (or dated in the future): such a briefing must be shown as out of date,
    /// never as current.
    public func isStale(now: Date) -> Bool { isStale(date: createdAt, now: now) }

    /// The research date of one item (its own when kept from an earlier briefing).
    public func date(of item: Item) -> Date { item.fetchedAt ?? createdAt }

    func isStale(date: Date, now: Date) -> Bool {
        let age = now.timeIntervalSince(date)
        return age < -Self.clockTolerance || age > TimeInterval(effectiveValidHours) * 3600
    }

    /// Whether any topic brought back at least one usable snippet.
    public var hasNotes: Bool { items.contains { !$0.notes.isEmpty } }
}

/// What the app has on the phone right now.
public enum BriefingStatus: Sendable, Equatable {
    case fresh(TripBriefing)
    /// Older than `valid_hours`. Show it only labelled as out of date.
    case stale(TripBriefing)
    case missing
}

// MARK: - File

extension TripBriefing {
    public func save(to url: URL) throws {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        let data = try encoder.encode(self)
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try data.write(to: url, options: .atomic)
    }

    /// The briefing at `url`, or nil when there is no file. A file that cannot be read throws.
    public static func load(from url: URL) throws -> TripBriefing? {
        guard FileManager.default.fileExists(atPath: url.path) else { return nil }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(TripBriefing.self, from: Data(contentsOf: url))
    }

    public static func status(at url: URL, now: Date) throws -> BriefingStatus {
        guard let briefing = try load(from: url) else { return .missing }
        return briefing.isStale(now: now) ? .stale(briefing) : .fresh(briefing)
    }
}

// MARK: - Cards

extension TripBriefing {
    /// "Web research from 28 Nov 2026, not checked by the team." plus an out-of-date line when stale.
    public func label(now: Date) -> String { label(date: createdAt, now: now) }

    func label(date: Date, now: Date) -> String {
        let base = "Web research from \(Self.dayText(date)), not checked by the team."
        guard isStale(date: date, now: now) else { return base }
        if date.timeIntervalSince(now) > Self.clockTolerance {
            return base + " Out of date: its date is after today, so its age is unknown."
        }
        return base + " Out of date: older than \(effectiveValidHours) hours, conditions may have changed."
    }

    /// One card per item: summary = the first snippet, steps = the label then the other snippets, each snippet
    /// ending with its source domain; sources = the URLs. Every text is re-checked against the wording rules.
    /// Each card is labelled and aged by its own item's date (an item kept from an earlier refresh keeps its date).
    public func cards(now: Date) -> [InfoCard] {
        items.map { item in
            let itemDate = date(of: item)
            let label = label(date: itemDate, now: now)
            let stale = isStale(date: itemDate, now: now)
            let quoted = item.notes.compactMap { note -> (text: String, url: String)? in
                let snippet = BriefingText.clean(note.snippet)
                let domain = BriefingText.domain(of: note.url)
                guard !snippet.isEmpty, !domain.isEmpty, Wording.violations(in: note.url).isEmpty else { return nil }
                return ("\(snippet) (\(domain))", note.url)
            }
            let title = Wording.check(stale ? "\(item.title) (out of date)" : item.title)
            let summary = quoted.first?.text ?? "No usable web results for this topic."
            return InfoCard(kind: "research", title: title, summary: summary,
                            steps: [label] + quoted.dropFirst().map(\.text), sources: quoted.map(\.url),
                            asOf: itemDate)
        }
    }

    static func dayText(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(identifier: "Europe/Zurich") ?? .gmt
        formatter.dateFormat = "d MMM yyyy"
        return formatter.string(from: date)
    }
}
