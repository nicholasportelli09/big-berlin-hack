import Foundation
import SummitContract

// Building the briefing (with signal only). Nothing on the offline core calls this or waits for it.

public struct TripBriefingBuilder: Sendable {
    private let searcher: any TavilySearching
    private let config: TripResearchConfig
    private let maxConcurrent: Int
    private let now: @Sendable () -> Date

    public init(searcher: any TavilySearching, config: TripResearchConfig, maxConcurrent: Int = 2,
                now: @escaping @Sendable () -> Date = { Date() }) {
        self.searcher = searcher; self.config = config
        self.maxConcurrent = max(1, maxConcurrent); self.now = now
    }

    /// Runs every topic (at most `maxConcurrent` at a time). A failing topic goes into `errors`; the rest stay.
    public func build() async -> TripBriefing { await run().briefing }

    /// Builds and saves only when there is signal and at least one new snippet came back, so a failed refresh
    /// never replaces an older usable briefing. A topic that fails or comes back empty this time keeps its item
    /// from the file at `url` while that item is still within `valid_hours`, with its own (older) date, so a partial
    /// refresh loses nothing and never passes old research off as new.
    /// Throws `.offline`; `.missingKey` when Tavily rejects the key; otherwise `.failed` when nothing came back.
    @discardableResult
    public func refresh(saveTo url: URL, connectivity: any Connectivity) async throws -> TripBriefing {
        guard await connectivity.isOnline() else { throw PartnerError.offline }
        let (built, failures) = await run()
        try Task.checkCancellation()
        guard built.hasNotes else { throw Self.nothingSaved(built, failures: failures) }
        // A previous file that cannot be read is simply replaced.
        let previous = (try? TripBriefing.load(from: url)) ?? nil
        let briefing = previous.map { built.keepingUsable(from: $0, order: config.topics.map(\.id)) } ?? built
        try briefing.save(to: url)
        return briefing
    }

    func run() async -> (briefing: TripBriefing, failures: [Error]) {
        let topics = config.topics
        var outcomes = [Result<[TavilyResult], Error>?](repeating: nil, count: topics.count)
        await withTaskGroup(of: (Int, Result<[TavilyResult], Error>).self) { group in
            var next = 0
            func start() {
                guard next < topics.count else { return }
                let index = next, topic = topics[index], options = config.options(for: topic), searcher = searcher
                next += 1
                group.addTask {
                    do { return (index, .success(try await searcher.search(topic.query, options: options))) }
                    catch { return (index, .failure(error)) }
                }
            }
            for _ in 0..<maxConcurrent { start() }
            for await (index, outcome) in group {
                outcomes[index] = outcome
                start()
            }
        }
        var items: [TripBriefing.Item] = []
        var errors: [TripBriefing.TopicError] = []
        var failures: [Error] = []
        for (topic, outcome) in zip(topics, outcomes) {
            switch outcome {
            case .success(let results)?:
                items.append(.init(id: topic.id, title: topic.title, query: topic.query,
                                   notes: Self.withoutRepeats(results.compactMap {
                                       BriefingText.note(from: $0, regionTerms: config.regionTerms,
                                                         excludeTerms: config.excludeTerms,
                                                         requireTerms: topic.requireTerms)
                                   })))
            case .failure(let error)?:
                failures.append(error)
                errors.append(.init(id: topic.id, message: BriefingText.message(for: error)))
            case nil:
                errors.append(.init(id: topic.id, message: "Search did not run"))
            }
        }
        let briefing = TripBriefing(region: config.region, createdAt: now(),
                                    validHours: min(config.validHours, TripBriefing.maxValidHours),
                                    items: items, errors: errors)
        return (briefing, failures)
    }

    /// The same text on several pages (zermatt.ch, zermatt.swiss, www.zermatt.swiss) is kept once.
    static func withoutRepeats(_ notes: [TripBriefing.Note]) -> [TripBriefing.Note] {
        var seen = Set<String>()
        return notes.filter { seen.insert($0.snippet.lowercased()).inserted }
    }

    /// A rejected key stays `.missingKey` (and no signal `.offline`) so the app can say what to fix.
    static func nothingSaved(_ briefing: TripBriefing, failures: [Error]) -> PartnerError {
        if let first = failures.first as? PartnerError {
            switch first {
            case .missingKey, .offline: return first
            default: break
            }
        }
        return .failed(briefing.errors.first.map { "No research saved: \($0.message)" }
                       ?? "No research saved: no usable results")
    }
}

extension TripBriefing {
    /// This briefing, with each topic that has no notes now replaced by the same topic from `old` when that one
    /// has notes and is still current. Kept items carry their own date (`fetched_at`). `errors` stay as they are.
    func keepingUsable(from old: TripBriefing, order: [String]) -> TripBriefing {
        let fresh = Dictionary(items.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        let kept = Dictionary(old.items.compactMap { item -> (String, Item)? in
            let date = old.date(of: item)
            guard !item.notes.isEmpty, !old.isStale(date: date, now: createdAt) else { return nil }
            return (item.id, Item(id: item.id, title: item.title, query: item.query, notes: item.notes,
                                  fetchedAt: date))
        }, uniquingKeysWith: { first, _ in first })
        let merged = order.compactMap { id -> Item? in
            if let item = fresh[id], !item.notes.isEmpty { return item }
            return kept[id] ?? fresh[id]
        }
        return TripBriefing(region: region, createdAt: createdAt, validHours: validHours, items: merged,
                            errors: errors)
    }
}
