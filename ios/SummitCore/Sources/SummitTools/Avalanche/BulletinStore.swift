import Foundation
import SummitContract

// The stored official SLF avalanche bulletin as a data service (not a registered tool: the terrain page answers
// `get_avalanche_forecast`). Reads `terrain/public/data/slf_zermatt.json` (sector 4222) and `slf_bulletin.json`
// (every region), finds a place's warning region (`slf-regions/place_regions.json`, or point-in-polygon on
// `slf_regions.geojson` for a GPS point) and checks the bulletin's validity against the context's clock.

/// One danger rating of a bulletin (a region can have several: by elevation band or time of day).
public struct BulletinDangerRating: Sendable, Equatable {
    /// CAAML `mainValue`: low, moderate, considerable, high, very_high, no_snow, no_rating.
    public let value: String
    /// 1 to 5; nil for no_snow / no_rating.
    public let level: Int?
    /// SLF subdivision at levels 2 to 4: "minus", "neutral" or "plus"; nil when not given.
    public let subdivision: String?
    /// all_day, earlier or later.
    public let timePeriod: String
    public let lowerBoundM: Int?
    public let upperBoundM: Int?
}

/// One avalanche problem with its aspects and elevations.
public struct BulletinProblem: Sendable, Equatable {
    /// CAAML `problemType` (wind_slab, persistent_weak_layers, no_distinct_avalanche_problem, ...).
    public let type: String
    /// The entry id in `avalanche/avalanche_problems.json`.
    public let packID: String
    public let dangerValue: String?
    public let level: Int?
    public let subdivision: String?
    /// "N", "NE", ... as in the bulletin.
    public let aspects: [String]
    public let lowerBoundM: Int?
    public let upperBoundM: Int?
    public let timePeriod: String
}

public enum BulletinValidity: String, Sendable, Equatable {
    case valid
    /// Past `validTime.endTime`: never present it as current.
    case expired
    /// Before `validTime.startTime`.
    case notYetValid = "not_yet_valid"
}

/// The structured forecast for one warning region, judged against one moment.
public struct AvalancheForecast: Sendable, Equatable {
    public let regionID: String
    public let regionName: String
    public let bulletinID: String?
    public let ratings: [BulletinDangerRating]
    public let problems: [BulletinProblem]
    public let publishedAt: Date?
    public let validFrom: Date
    public let validUntil: Date
    public let nextUpdate: Date?
    /// When the app's copy was downloaded (`fetched_at`).
    public let fetchedAt: Date?
    /// The file it came from (slf_zermatt.json or slf_bulletin.json).
    public let sourceFile: String
    public let validity: BulletinValidity

    /// The highest level of the day (README step 3), nil when no rating has a level.
    public var level: Int? { ratings.compactMap(\.level).max() }
    /// The subdivision of the highest rating.
    public var subdivision: String? { ratings.first { $0.level == level && level != nil }?.subdivision }
    public var isCurrent: Bool { validity == .valid }
    /// The "as of" time: publication, else the start of validity.
    public var issuedAt: Date { publishedAt ?? validFrom }
}

/// What the stored bulletins say about a place or point.
public enum BulletinLookup: Sendable, Equatable {
    case forecast(AvalancheForecast)
    /// Outside every SLF warning region: the Italian side of the border, which the SLF does not cover.
    case outsideSLFRegions
    /// Inside an SLF region, but no stored bulletin covers it.
    case noBulletin(regionID: String)
}

public final class BulletinStore: @unchecked Sendable {
    public static let zermattFile = "slf_zermatt.json"
    public static let allRegionsFile = "slf_bulletin.json"
    public static let regionsFile = "slf_regions.geojson"
    /// Region outlines are simplified: a point this close outside a Swiss region still counts as inside it.
    public static let borderToleranceM = 150.0

    /// Internal so the spoken summary (BulletinSpeech.swift) can read the packs.
    let data: RegionData
    private let lock = NSLock()
    /// Parsed files, with the path and modification date they were read from: a refreshed file is read again.
    private var files: [String: (file: CAAMLFile, url: URL, modified: Date?)] = [:]
    private var shapes: [RegionShape]?

    public init(data: RegionData) { self.data = data }

    // MARK: Regions

    /// The warning region ("CH-4222") of a named place: `place_regions.json`, else its coordinates. nil = Italy.
    public func regionID(forPlace name: String) throws -> String? {
        let canonical = (try? data.places())?.place(named: name)?.name ?? name
        if let id = (try? data.packs.pack(.placeRegions))?["places"]?[canonical]?.stringValue { return id }
        guard let place = try data.places().place(named: name) else { throw ToolError.failed("unknown place \(name)") }
        return try regionID(lat: place.lat, lon: place.lon)
    }

    /// The warning region containing a point (within `borderToleranceM` of its outline), or nil.
    public func regionID(lat: Double, lon: Double) throws -> String? {
        let shapes = try regionShapes()
        if let hit = shapes.first(where: { $0.contains(lat: lat, lon: lon) }) { return hit.id }
        let near = shapes.map { ($0, $0.distanceM(lat: lat, lon: lon)) }.min { $0.1 < $1.1 }
        if let near, near.1 <= Self.borderToleranceM { return near.0.id }
        return nil
    }

    public func regionName(_ id: String) -> String? { (try? regionShapes())?.first { $0.id == id }?.name }

    // MARK: Forecasts

    /// The bulletin for a canonical place name or `my_position` (the GPS fix), judged at `context.now()`.
    public func lookup(place: String, context: ToolContext) async throws -> BulletinLookup {
        if place == PlaceIndex.myPosition {
            let p = try await context.location.current()
            return try lookup(lat: p.latitude, lon: p.longitude, now: context.now())
        }
        guard let region = try regionID(forPlace: place) else { return .outsideSLFRegions }
        return try lookup(regionID: region, now: context.now())
    }

    public func lookup(lat: Double, lon: Double, now: Date) throws -> BulletinLookup {
        guard let region = try regionID(lat: lat, lon: lon) else { return .outsideSLFRegions }
        return try lookup(regionID: region, now: now)
    }

    public func lookup(regionID: String, now: Date) throws -> BulletinLookup {
        guard let found = try bulletin(for: regionID, now: now) else { return .noBulletin(regionID: regionID) }
        return .forecast(Self.forecast(found.bulletin, regionID: regionID, file: found.file, fallbackName:
                                        regionName(regionID), fetchedAt: found.fetchedAt, now: now))
    }

    /// The vision interpreter's "avalanche danger today: <1-5>" value: the highest level, or "unknown" when the
    /// bulletin is missing, expired, not yet valid, or the place is outside the SLF regions.
    public static func visionDangerValue(_ lookup: BulletinLookup) -> String {
        guard case .forecast(let f) = lookup, f.isCurrent, let level = f.level else { return "unknown" }
        return String(level)
    }

    /// The same, for a place (or `my_position`); any failure gives "unknown".
    public func visionDangerValue(place: String, context: ToolContext) async -> String {
        guard let found = try? await lookup(place: place, context: context) else { return "unknown" }
        return Self.visionDangerValue(found)
    }

    // MARK: Loading

    private typealias StoredBulletin = (bulletin: CAAMLBulletin, file: String, fetchedAt: Date?)

    private func bulletin(for regionID: String, now: Date) throws -> StoredBulletin? {
        // slf_zermatt.json first (small); the full file only when it has nothing valid now for this region, so a
        // refreshed slf_bulletin.json still wins over a stale Zermatt copy.
        var missing: String?
        var candidates: [StoredBulletin] = []
        for name in [Self.zermattFile, Self.allRegionsFile] {
            let file: CAAMLFile
            do { file = try caaml(name) } catch ToolError.dataMissing(let f) { missing = f; continue }
            candidates += file.all.filter { $0.regions.contains { $0.regionID == regionID } }
                .map { ($0, name, BulletinDates.parse(file.fetchedAt)) }
            if let best = Self.pick(candidates, now: now), Self.isValid(best.bulletin, at: now) { return best }
        }
        if let best = Self.pick(candidates, now: now) { return best }
        if let missing { throw ToolError.dataMissing(missing) }
        return nil
    }

    private static func isValid(_ b: CAAMLBulletin, at now: Date) -> Bool {
        guard let s = BulletinDates.parse(b.validTime.startTime), let e = BulletinDates.parse(b.validTime.endTime)
        else { return false }
        return s <= now && now < e
    }

    /// The bulletin valid at `now`, else the one that starts latest.
    private static func pick(_ items: [StoredBulletin], now: Date) -> StoredBulletin? {
        if let current = items.first(where: { isValid($0.bulletin, at: now) }) { return current }
        return items.max {
            (BulletinDates.parse($0.bulletin.validTime.startTime) ?? .distantPast)
                < (BulletinDates.parse($1.bulletin.validTime.startTime) ?? .distantPast)
        }
    }

    /// The file to read: the refreshed copy in `bulletinCache` when there is one, else the shipped copy.
    func bulletinURL(_ name: String) -> URL {
        if let cache = data.resources.bulletinCache {
            let refreshed = cache.appending(path: name)
            if FileManager.default.fileExists(atPath: refreshed.path) { return refreshed }
        }
        return data.resources.terrainData.appending(path: name)
    }

    private func caaml(_ name: String) throws -> CAAMLFile {
        lock.lock(); defer { lock.unlock() }
        let url = bulletinURL(name)
        guard FileManager.default.fileExists(atPath: url.path) else {
            throw ToolError.dataMissing("terrain/public/data/\(name)")
        }
        let modified = (try? FileManager.default.attributesOfItem(atPath: url.path))?[.modificationDate] as? Date
        if let cached = files[name], cached.url == url, cached.modified == modified { return cached.file }
        do {
            let file = try JSONDecoder().decode(CAAMLFile.self, from: Data(contentsOf: url))
            files[name] = (file, url, modified)
            return file
        } catch {
            throw ToolError.failed("\(url.lastPathComponent) is not a readable SLF bulletin: \(error)")
        }
    }

    private func regionShapes() throws -> [RegionShape] {
        lock.lock(); defer { lock.unlock() }
        if let shapes { return shapes }
        let url = data.resources.terrainData.appending(path: Self.regionsFile)
        guard FileManager.default.fileExists(atPath: url.path) else {
            throw ToolError.dataMissing("terrain/public/data/\(Self.regionsFile)")
        }
        let parsed = try RegionShape.load(JSONValue.parse(contentsOf: url))
        shapes = parsed
        return parsed
    }

    private static func forecast(_ b: CAAMLBulletin, regionID: String, file: String, fallbackName: String?,
                                 fetchedAt: Date?, now: Date) -> AvalancheForecast {
        let from = BulletinDates.parse(b.validTime.startTime) ?? .distantPast
        let until = BulletinDates.parse(b.validTime.endTime) ?? .distantPast
        let validity: BulletinValidity = now < from ? .notYetValid : (now >= until ? .expired : .valid)
        let ratings = b.dangerRatings.map {
            BulletinDangerRating(value: $0.mainValue, level: BulletinWords.level($0.mainValue),
                                 subdivision: $0.customData?.swiss?.subdivision, timePeriod: $0.validTimePeriod ?? "all_day",
                                 lowerBoundM: $0.elevation?.lower, upperBoundM: $0.elevation?.upper)
        }
        let problems = (b.avalancheProblems ?? []).map {
            BulletinProblem(type: $0.problemType, packID: BulletinWords.problemPackID($0.problemType),
                            dangerValue: $0.dangerRatingValue, level: $0.dangerRatingValue.flatMap(BulletinWords.level),
                            subdivision: $0.customData?.swiss?.subdivision, aspects: $0.aspects ?? [],
                            lowerBoundM: $0.elevation?.lower, upperBoundM: $0.elevation?.upper,
                            timePeriod: $0.validTimePeriod ?? "all_day")
        }
        let name = b.regions.first { $0.regionID == regionID }?.name ?? fallbackName ?? regionID
        return AvalancheForecast(regionID: regionID, regionName: name, bulletinID: b.bulletinID, ratings: ratings,
                                 problems: problems, publishedAt: BulletinDates.parse(b.publicationTime),
                                 validFrom: from, validUntil: until, nextUpdate: BulletinDates.parse(b.nextUpdate),
                                 fetchedAt: fetchedAt, sourceFile: file, validity: validity)
    }
}

// MARK: - Dates

enum BulletinDates {
    static func parse(_ text: String?) -> Date? {
        guard let text else { return nil }
        let f = ISO8601DateFormatter()
        if let d = f.date(from: text) { return d }
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f.date(from: text)
    }

    /// "Friday 27 November, 5 PM" in Swiss local time.
    static func spoken(_ date: Date) -> String {
        let zone = TimeZone(identifier: "Europe/Zurich") ?? .current
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = zone
        f.dateFormat = calendar.component(.minute, from: date) == 0 ? "EEEE d MMMM, h a" : "EEEE d MMMM, h:mm a"
        return f.string(from: date)
    }
}

// MARK: - CAAML decoding (only the fields used)

struct CAAMLFile: Decodable {
    let fetchedAt: String?
    let bulletin: CAAMLBulletin?
    let bulletins: [CAAMLBulletin]?
    enum CodingKeys: String, CodingKey { case fetchedAt = "fetched_at", bulletin, bulletins }
    var all: [CAAMLBulletin] { (bulletins ?? []) + (bulletin.map { [$0] } ?? []) }
}

struct CAAMLBulletin: Decodable {
    struct ValidTime: Decodable { let startTime: String; let endTime: String }
    struct Region: Decodable { let regionID: String; let name: String? }
    struct Swiss: Decodable { let subdivision: String? }
    struct Custom: Decodable {
        let swiss: Swiss?
        enum CodingKeys: String, CodingKey { case swiss = "CH" }
    }
    struct Rating: Decodable {
        let mainValue: String
        let validTimePeriod: String?
        let elevation: CAAMLElevation?
        let customData: Custom?
    }
    struct Problem: Decodable {
        let problemType: String
        let dangerRatingValue: String?
        let validTimePeriod: String?
        let elevation: CAAMLElevation?
        let aspects: [String]?
        let customData: Custom?
    }
    let bulletinID: String?
    let validTime: ValidTime
    let nextUpdate: String?
    let publicationTime: String?
    let regions: [Region]
    let dangerRatings: [Rating]
    let avalancheProblems: [Problem]?
}

/// CAAML bounds are strings ("2400", or "treeline"); only metres are kept.
struct CAAMLElevation: Decodable {
    let lower: Int?
    let upper: Int?
    enum CodingKeys: String, CodingKey { case lowerBound, upperBound }
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func metres(_ key: CodingKeys) -> Int? {
            if let s = try? c.decode(String.self, forKey: key) { return Int(s) }
            return try? c.decode(Int.self, forKey: key)
        }
        lower = metres(.lowerBound); upper = metres(.upperBound)
    }
}

// MARK: - Region polygons

struct RegionShape: Sendable {
    let id: String
    let name: String
    /// Rings of (lon, lat); the first is the outline, the others holes.
    let rings: [[(Double, Double)]]

    static func load(_ geo: JSONValue) throws -> [RegionShape] {
        guard let features = geo["features"]?.arrayValue else {
            throw ToolError.failed("\(BulletinStore.regionsFile) has no features")
        }
        return features.compactMap { f in
            guard let sector = f["properties"]?["sector_id"]?.stringValue, let geometry = f["geometry"] else { return nil }
            let name = f["properties"]?["sector_names"]?["en"]?.stringValue ?? f["properties"]?["sector_name"]?.stringValue
            let polygons: [JSONValue]
            switch geometry["type"]?.stringValue {
            case "Polygon": polygons = [geometry["coordinates"] ?? .null]
            case "MultiPolygon": polygons = geometry["coordinates"]?.arrayValue ?? []
            default: return nil
            }
            let rings = polygons.flatMap { $0.arrayValue ?? [] }.map { ring in
                (ring.arrayValue ?? []).compactMap { pt -> (Double, Double)? in
                    guard let a = pt.arrayValue, a.count >= 2, let lon = number(a[0]), let lat = number(a[1]) else { return nil }
                    return (lon, lat)
                }
            }
            return RegionShape(id: "CH-\(sector)", name: name ?? sector, rings: rings)
        }
    }

    static func number(_ v: JSONValue) -> Double? {
        switch v { case .double(let d): return d; case .int(let i): return Double(i); default: return nil }
    }

    /// Even-odd rule over every ring (outline and holes; MultiPolygon parts are disjoint).
    func contains(lat: Double, lon: Double) -> Bool {
        var inside = false
        for ring in rings where ring.count > 2 {
            var j = ring.count - 1
            for i in 0..<ring.count {
                let (xi, yi) = ring[i], (xj, yj) = ring[j]
                if (yi > lat) != (yj > lat), lon < (xj - xi) * (lat - yi) / (yj - yi) + xi { inside.toggle() }
                j = i
            }
        }
        return inside
    }

    /// Distance in metres from the point to the nearest outline edge (local flat approximation).
    func distanceM(lat: Double, lon: Double) -> Double {
        let mPerLat = 111_195.0, mPerLon = 111_195.0 * cos(lat * .pi / 180)
        var best = Double.infinity
        for ring in rings where ring.count > 1 {
            for i in 1..<ring.count {
                let ax = (ring[i - 1].0 - lon) * mPerLon, ay = (ring[i - 1].1 - lat) * mPerLat
                let bx = (ring[i].0 - lon) * mPerLon, by = (ring[i].1 - lat) * mPerLat
                let dx = bx - ax, dy = by - ay, len = dx * dx + dy * dy
                let t = len > 0 ? max(0, min(1, -(ax * dx + ay * dy) / len)) : 0
                best = min(best, hypot(ax + t * dx, ay + t * dy))
            }
        }
        return best
    }
}
