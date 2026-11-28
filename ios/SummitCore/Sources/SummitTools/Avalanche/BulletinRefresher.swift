import Foundation
import SummitContract

/// Keeps the SLF avalanche bulletin current by itself: when the phone has a network and a newer bulletin is due
/// (the stored one has passed its `nextUpdate`, or none is valid now), it downloads the current bulletin from the
/// SLF's public API, checks it, and saves it in `SummitResources.bulletinCache`. `BulletinStore` and the terrain
/// page then read the new copy; offline, the last saved copy is used and spoken with its validity as before.
///
/// The SLF asks apps not to poll, so nothing is fetched while the stored bulletin is current, and a failed or
/// unchanged attempt waits `minimumInterval` before the next one. Only a bulletin that parses, has validity times
/// and was published later than the stored one replaces it; a broken download never overwrites a good copy.
/// Licence CC BY 4.0: the page shows "Source: SLF" (unchanged).
public actor BulletinRefresher {
    public enum Outcome: Sendable, Equatable {
        /// The stored bulletin is current; the next check is worth doing at `next`.
        case notDue(next: Date?)
        /// A check ran less than `minimumInterval` ago.
        case tooSoon
        case offline
        /// A newer bulletin was saved.
        case updated(publishedAt: Date)
        /// The SLF has nothing newer yet.
        case unchanged
        case failed(String)
    }

    public typealias Fetch = @Sendable (URL) async throws -> Data

    public static let api = URL(string: "https://aws.slf.ch/api")!
    public static let bulletinJSON = api.appending(path: "bulletin/caaml/en/json")
    public static let bulletinGeoJSON = api.appending(path: "bulletin/caaml/en/geojson")
    public static let geoJSONFile = "slf_bulletin.geojson"
    /// The SLF asks apps not to poll: at most one attempt per half hour.
    public static let minimumInterval: TimeInterval = 30 * 60

    let cache: URL
    let shipped: URL
    let connectivity: Connectivity
    let fetch: Fetch
    let now: @Sendable () -> Date
    private var lastAttempt: Date?

    /// Nil when `resources` has no `bulletinCache`.
    public init?(resources: SummitResources, connectivity: Connectivity, fetch: @escaping Fetch = BulletinRefresher.download,
                 now: @escaping @Sendable () -> Date = { Date() }) {
        guard let cache = resources.bulletinCache else { return nil }
        self.cache = cache
        shipped = resources.terrainData
        self.connectivity = connectivity
        self.fetch = fetch
        self.now = now
    }

    /// Downloads a newer bulletin when one is due and the phone is online. Safe to call often.
    public func refreshIfDue() async -> Outcome {
        let moment = now()
        let state = storedState()
        if let next = state.nextCheck, moment < next, state.validNow(moment) { return .notDue(next: next) }
        if let last = lastAttempt, moment.timeIntervalSince(last) < Self.minimumInterval { return .tooSoon }
        // Set before the await, so the start and the network handler cannot both download.
        let before = lastAttempt
        lastAttempt = moment
        guard await connectivity.isOnline() else {
            lastAttempt = before
            return .offline
        }
        do {
            return try await download(newerThan: state.published, at: moment)
        } catch {
            return .failed("\(error)")
        }
    }

    /// Copies the bulletin shipped in the app into `bulletinCache` when that folder has none, an unreadable one or
    /// an older one (a new app version installed over an old cache). The map page and the backend then read the
    /// same files. A newer downloaded bulletin is never replaced. Returns true when files were copied.
    @discardableResult
    public static func installShippedBulletin(resources: SummitResources) throws -> Bool {
        guard let cache = resources.bulletinCache else { return false }
        let fm = FileManager.default
        guard let shipped = published(in: resources.terrainData) else { return false }
        if let cached = published(in: cache), cached >= shipped { return false }
        try fm.createDirectory(at: cache, withIntermediateDirectories: true)
        // The full bulletin last, as in `download`: it is the file that decides which copy is newest.
        for name in [geoJSONFile, BulletinStore.zermattFile, BulletinStore.allRegionsFile] {
            let source = resources.terrainData.appending(path: name), target = cache.appending(path: name)
            guard fm.fileExists(atPath: source.path) else {
                try? fm.removeItem(at: target)  // an old extract must not win over the new full file
                continue
            }
            try Data(contentsOf: source).write(to: target, options: .atomic)
        }
        return true
    }

    private static func published(in folder: URL) -> Date? {
        guard let data = try? Data(contentsOf: folder.appending(path: BulletinStore.allRegionsFile)),
              let file = try? JSONDecoder().decode(CAAMLFile.self, from: data) else { return nil }
        return state(of: file.all).published
    }

    // MARK: Stored copy

    struct StoredState {
        let published: Date?
        let nextCheck: Date?
        let validity: [(Date, Date)]
        func validNow(_ moment: Date) -> Bool { validity.contains { $0.0 <= moment && moment < $0.1 } }
    }

    /// The newest stored bulletin (refreshed copy, else the shipped one): its publication, when the SLF plans the
    /// next one (`nextUpdate`, else the end of validity), and the validity windows.
    func storedState() -> StoredState {
        let refreshed = cache.appending(path: BulletinStore.allRegionsFile)
        let url = FileManager.default.fileExists(atPath: refreshed.path)
            ? refreshed : shipped.appending(path: BulletinStore.allRegionsFile)
        guard let data = try? Data(contentsOf: url), let file = try? JSONDecoder().decode(CAAMLFile.self, from: data)
        else { return StoredState(published: nil, nextCheck: nil, validity: []) }
        return Self.state(of: file.all)
    }

    static func state(of bulletins: [CAAMLBulletin]) -> StoredState {
        let published = bulletins.compactMap { BulletinDates.parse($0.publicationTime) }.max()
        let newest = bulletins.filter { BulletinDates.parse($0.publicationTime) == published }
        let next = newest.compactMap { BulletinDates.parse($0.nextUpdate) ?? BulletinDates.parse($0.validTime.endTime) }.min()
        let validity = bulletins.compactMap { b -> (Date, Date)? in
            guard let s = BulletinDates.parse(b.validTime.startTime), let e = BulletinDates.parse(b.validTime.endTime)
            else { return nil }
            return (s, e)
        }
        return StoredState(published: published, nextCheck: next, validity: validity)
    }

    // MARK: Download

    private func download(newerThan stored: Date?, at moment: Date) async throws -> Outcome {
        let raw = try await fetch(Self.bulletinJSON)
        let parsed = try JSONDecoder().decode(CAAMLFile.self, from: raw)
        let state = Self.state(of: parsed.all)
        guard !parsed.all.isEmpty, state.validity.count == parsed.all.count, let published = state.published else {
            return .failed("the SLF answer has no dated bulletins")
        }
        if let stored, published <= stored { return .unchanged }

        let geo = try await fetch(Self.bulletinGeoJSON)
        guard let features = (try JSONSerialization.jsonObject(with: geo) as? [String: Any])?["features"] as? [Any],
              !features.isEmpty else { return .failed("the SLF map answer has no regions") }

        guard var full = try JSONSerialization.jsonObject(with: raw) as? [String: Any] else {
            return .failed("the SLF answer is not a JSON object")
        }
        let fetchedAt = ISO8601DateFormatter().string(from: moment)
        full["fetched_at"] = fetchedAt
        try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        // The map file, then the Zermatt extract, then the full bulletin last: the store reads the full file as the
        // refreshed copy, so a stop part-way leaves either the old set or a usable new one.
        try geo.write(to: cache.appending(path: Self.geoJSONFile), options: .atomic)
        try writeZermatt(from: full["bulletins"] as? [[String: Any]] ?? [], fetchedAt: fetchedAt)
        try JSONSerialization.data(withJSONObject: full).write(to: cache.appending(path: BulletinStore.allRegionsFile),
                                                               options: .atomic)
        return .updated(publishedAt: published)
    }

    /// `slf_zermatt.json` in the shipped layout ({fetched_at, sector, bulletin}), for the shipped file's sector. When
    /// no new bulletin covers it, any old refreshed extract is removed so it cannot win over the new full file.
    private func writeZermatt(from bulletins: [[String: Any]], fetchedAt: String) throws {
        let target = cache.appending(path: BulletinStore.zermattFile)
        guard let data = try? Data(contentsOf: shipped.appending(path: BulletinStore.zermattFile)),
              let shippedZermatt = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let sector = shippedZermatt["sector"] as? [String: Any],
              let sectorID = (sector["sector_id"] as? String) ?? (sector["sector_id"] as? Int).map(String.init),
              let match = bulletins.first(where: { bulletin in
                  (bulletin["regions"] as? [[String: Any]] ?? []).contains {
                      ($0["regionID"] as? String)?.hasSuffix("-\(sectorID)") == true
                  }
              })
        else {
            try? FileManager.default.removeItem(at: target)
            return
        }
        let extract: [String: Any] = ["fetched_at": fetchedAt, "sector": sector, "bulletin": match]
        try JSONSerialization.data(withJSONObject: extract).write(to: target, options: .atomic)
    }

    /// One GET with a generic client name (no user data), 60 s timeout; anything but HTTP 200 is an error.
    public static let download: Fetch = { url in
        var request = URLRequest(url: url, timeoutInterval: 60)
        request.setValue(WebIdentity.userAgent, forHTTPHeaderField: "User-Agent")
        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw ToolError.failed("SLF answered \((response as? HTTPURLResponse)?.statusCode ?? -1) for \(url.path)")
        }
        return data
    }
}
