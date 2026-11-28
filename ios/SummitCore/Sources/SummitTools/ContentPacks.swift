import Foundation
import SummitContract

/// The knowledge packs in `data/content/` (`data/content/SCHEMA.md`): stored, sourced text the app reads aloud.
/// The models only pick an entry id; every sentence comes from here.
public struct ContentPacks: Sendable {
    public enum Pack: String, Sendable, CaseIterable {
        case hazards = "hazards/hazards.json"
        case firstAid = "first-aid/first_aid.json"
        case gearFixes = "gear-fixes/gear_fixes.json"
        case emergency = "emergency/emergency.json"
        case dangerLevels = "avalanche/avalanche_danger_levels.json"
        case avalancheProblems = "avalanche/avalanche_problems.json"
        case avalancheConcepts = "avalanche/avalanche_concepts.json"
        case placeRegions = "slf-regions/place_regions.json"
    }

    public let directory: URL
    private let cache = PackCache()

    public init(directory: URL) { self.directory = directory }

    public func pack(_ pack: Pack) throws -> JSONValue {
        try cache.value(for: pack) {
            let url = directory.appending(path: pack.rawValue)
            guard FileManager.default.fileExists(atPath: url.path) else {
                throw ToolError.dataMissing("knowledge pack \(pack.rawValue) (data/content is on lane/content)")
            }
            return try JSONValue.parse(contentsOf: url)
        }
    }

    /// The entry with this id, or nil.
    public func entry(_ pack: Pack, id: String) throws -> JSONValue? {
        try self.pack(pack)["entries"]?.arrayValue?.first { $0["id"]?.stringValue == id }
    }

    /// A screen card from an entry: title, spoken summary, steps, then "Do not" and "Call for help if" lines, and
    /// the sources ("publisher: title").
    public static func card(kind: String, entry: JSONValue, asOf: Date? = nil) -> InfoCard {
        func strings(_ key: String) -> [String] { entry[key]?.arrayValue?.compactMap(\.stringValue) ?? [] }
        var steps = strings("steps")
        steps += strings("do_not").map { "Do not: \($0)" }
        steps += strings("call_for_help_if").map { "Call for help if: \($0)" }
        steps += strings("turn_back_if").map { "Turn back if: \($0)" }
        let sources = (entry["sources"]?.arrayValue ?? []).map { s -> String in
            [s["publisher"]?.stringValue, s["title"]?.stringValue].compactMap { $0 }.joined(separator: ": ")
        }
        return InfoCard(kind: kind, title: entry["title"]?.stringValue ?? kind,
                        summary: entry["spoken_summary"]?.stringValue ?? "", steps: steps, sources: sources,
                        asOf: asOf)
    }
}

final class PackCache: @unchecked Sendable {
    private let lock = NSLock()
    private var packs: [ContentPacks.Pack: JSONValue] = [:]

    func value(for pack: ContentPacks.Pack, load: () throws -> JSONValue) throws -> JSONValue {
        lock.lock(); defer { lock.unlock() }
        if let v = packs[pack] { return v }
        let v = try load()
        packs[pack] = v
        return v
    }
}

/// Region data loaded once and shared by all tools (places, height grid, packs).
public final class RegionData: @unchecked Sendable {
    public let resources: SummitResources
    private let lock = NSLock()
    private var placesCache: PlaceIndex?
    private var gridCache: TerrainGrid?
    public let packs: ContentPacks

    public init(resources: SummitResources) {
        self.resources = resources
        packs = ContentPacks(directory: resources.contentPacks)
    }

    public func places() throws -> PlaceIndex {
        lock.lock(); defer { lock.unlock() }
        if let placesCache { return placesCache }
        let index = try PlaceIndex(contentsOf: resources.terrainData.appending(path: "places.json"))
        placesCache = index
        return index
    }

    public func grid() throws -> TerrainGrid {
        lock.lock(); defer { lock.unlock() }
        if let gridCache { return gridCache }
        let grid = try TerrainGrid(directory: resources.terrainData)
        gridCache = grid
        return grid
    }
}
