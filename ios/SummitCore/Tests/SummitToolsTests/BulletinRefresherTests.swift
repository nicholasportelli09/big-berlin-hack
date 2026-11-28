import Foundation
import SummitContract
@testable import SummitTools
import Testing

/// The bulletin refreshes itself: the stored copy (published 27 Nov 16:00 UTC, next update 28 Nov 16:00 UTC) is
/// replaced by "tomorrow's" (the same file moved one day later) only when due, online, readable and newer.
@Suite struct BulletinRefresherTests {
    static func time(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }
    static let beforeNext = time("2026-11-28T10:00:00Z")
    static let afterNext = time("2026-11-28T17:00:00Z")
    static let shipped = ToolPaths.repo.appending(path: "terrain/public/data")

    /// Counts requests and answers each URL from a table.
    final class FakeSLF: @unchecked Sendable {
        private let lock = NSLock()
        private var answers: [URL: Data]
        private(set) var requests: [URL] = []
        init(_ answers: [URL: Data]) { self.answers = answers }
        func fetch(_ url: URL) throws -> Data {
            lock.lock(); defer { lock.unlock() }
            requests.append(url)
            guard let data = answers[url] else { throw ToolError.failed("no fake answer for \(url)") }
            return data
        }
        var count: Int { lock.lock(); defer { lock.unlock() }; return requests.count }
    }

    /// The shipped bulletin moved one day later (published 28 Nov 16:00, valid to 29 Nov 16:00).
    static func tomorrow() throws -> Data {
        let text = try String(contentsOf: shipped.appending(path: BulletinStore.allRegionsFile), encoding: .utf8)
            .replacingOccurrences(of: "2026-11-28T16:00:00Z", with: "2026-11-29T16:00:00Z")
            .replacingOccurrences(of: "2026-11-27T16:00:00Z", with: "2026-11-28T16:00:00Z")
        return Data(text.utf8)
    }

    static func newSLF() throws -> FakeSLF {
        FakeSLF([BulletinRefresher.bulletinJSON: try tomorrow(),
                 BulletinRefresher.bulletinGeoJSON: try Data(contentsOf: shipped.appending(path: BulletinRefresher.geoJSONFile))])
    }

    let cache = FileManager.default.temporaryDirectory.appending(path: "slf-refresh-\(UUID().uuidString)")
    var resources: SummitResources {
        SummitResources(root: ToolPaths.repo, contentDirectory: ToolPaths.content, bulletinCache: cache)
    }

    func refresher(_ slf: FakeSLF, online: Bool = true, now: Date) -> BulletinRefresher {
        BulletinRefresher(resources: resources, connectivity: FixedConnectivity(online: online),
                          fetch: { try slf.fetch($0) }, now: { now })!
    }

    func cached(_ name: String) -> Bool { FileManager.default.fileExists(atPath: cache.appending(path: name).path) }

    @Test func noCacheFolderMeansNoRefresher() {
        let plain = SummitResources(root: ToolPaths.repo)
        #expect(BulletinRefresher(resources: plain, connectivity: FixedConnectivity(online: true)) == nil)
    }

    @Test func currentBulletinIsNotFetchedAgain() async throws {
        let slf = try Self.newSLF()
        let outcome = await refresher(slf, now: Self.beforeNext).refreshIfDue()
        #expect(outcome == .notDue(next: Self.time("2026-11-28T16:00:00Z")))
        #expect(slf.count == 0)
    }

    @Test func dueBulletinIsDownloadedAndReadByTheStore() async throws {
        let store = BulletinStore(data: RegionData(resources: resources))
        guard case .forecast(let before) = try store.lookup(regionID: "CH-4222", now: Self.afterNext) else {
            Issue.record("no stored forecast"); return
        }
        #expect(before.validity == .expired)

        let slf = try Self.newSLF()
        let outcome = await refresher(slf, now: Self.afterNext).refreshIfDue()
        #expect(outcome == .updated(publishedAt: Self.time("2026-11-28T16:00:00Z")))
        #expect(slf.count == 2)
        #expect(cached(BulletinStore.allRegionsFile) && cached(BulletinStore.zermattFile)
                && cached(BulletinRefresher.geoJSONFile))

        // The same store instance reads the new file: no restart needed.
        guard case .forecast(let after) = try store.lookup(regionID: "CH-4222", now: Self.afterNext) else {
            Issue.record("no refreshed forecast"); return
        }
        #expect(after.validity == .valid && after.regionName == "Zermatt")
        #expect(after.sourceFile == BulletinStore.zermattFile)
        #expect(after.publishedAt == Self.time("2026-11-28T16:00:00Z"))
        #expect(after.fetchedAt == Self.afterNext)
        #expect(after.level == before.level)

        // Now current again: the next call does not touch the network.
        let again = await refresher(slf, now: Self.afterNext.addingTimeInterval(3600)).refreshIfDue()
        #expect(again == .notDue(next: Self.time("2026-11-29T16:00:00Z")))
        #expect(slf.count == 2)
        try? FileManager.default.removeItem(at: cache)
    }

    @Test func offlineDoesNothing() async throws {
        let slf = try Self.newSLF()
        #expect(await refresher(slf, online: false, now: Self.afterNext).refreshIfDue() == .offline)
        #expect(slf.count == 0 && !cached(BulletinStore.allRegionsFile))
    }

    @Test func sameBulletinIsNotRewritten() async throws {
        let slf = FakeSLF([BulletinRefresher.bulletinJSON:
                            try Data(contentsOf: Self.shipped.appending(path: BulletinStore.allRegionsFile))])
        #expect(await refresher(slf, now: Self.afterNext).refreshIfDue() == .unchanged)
        #expect(slf.count == 1 && !cached(BulletinStore.allRegionsFile))
    }

    @Test func brokenAnswerNeverReplacesTheStoredCopyAndWaitsBeforeRetrying() async throws {
        let slf = FakeSLF([BulletinRefresher.bulletinJSON: Data("<html>maintenance</html>".utf8)])
        let first = refresher(slf, now: Self.afterNext)
        guard case .failed = await first.refreshIfDue() else { Issue.record("expected a failure"); return }
        #expect(!cached(BulletinStore.allRegionsFile))
        #expect(await first.refreshIfDue() == .tooSoon)
        #expect(slf.count == 1)

        let noMap = FakeSLF([BulletinRefresher.bulletinJSON: try Self.tomorrow(),
                             BulletinRefresher.bulletinGeoJSON: Data(#"{"type":"FeatureCollection","features":[]}"#.utf8)])
        guard case .failed = await refresher(noMap, now: Self.afterNext).refreshIfDue() else {
            Issue.record("expected a failure on an empty map"); return
        }
        #expect(!cached(BulletinStore.allRegionsFile) && !cached(BulletinRefresher.geoJSONFile))
    }

    /// One real request to the SLF (opt-in: SUMMIT_LIVE_SLF=1): the live answer parses and is newer or equal.
    @Test(.enabled(if: ProcessInfo.processInfo.environment["SUMMIT_LIVE_SLF"] == "1"))
    func liveSLFAnswerParses() async throws {
        let live = BulletinRefresher(resources: resources, connectivity: FixedConnectivity(online: true))!
        let outcome = await live.refreshIfDue()
        print("live SLF: \(outcome)")
        switch outcome {
        case .updated, .unchanged, .notDue: break
        default: Issue.record("live refresh: \(outcome)")
        }
        try? FileManager.default.removeItem(at: cache)
    }
}
