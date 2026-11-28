import Foundation
import SummitContract

/// One named place from `terrain/public/data/places.json`.
public struct Place: Sendable, Equatable, Decodable {
    public let name: String
    public let aliases: [String]
    public let lat: Double
    public let lon: Double
    public let elevationM: Double?
    public let kind: String

    enum CodingKeys: String, CodingKey { case name, aliases, lat, lon, elevationM = "elevation_m", kind }

    public init(name: String, aliases: [String] = [], lat: Double, lon: Double, elevationM: Double?, kind: String) {
        self.name = name; self.aliases = aliases; self.lat = lat; self.lon = lon
        self.elevationM = elevationM; self.kind = kind
    }

    public var point: (lat: Double, lon: Double) { (lat, lon) }
}

/// The region's places. Tool arguments carry canonical names (the models map aliases); `my_position` means the
/// user's GPS position.
public struct PlaceIndex: Sendable {
    public static let myPosition = "my_position"
    public let places: [Place]

    public init(places: [Place]) { self.places = places }

    public init(contentsOf url: URL) throws {
        places = try JSONDecoder().decode([Place].self, from: Data(contentsOf: url))
    }

    /// By canonical name, or by alias, ignoring case and accents ("hornli hut" finds "Hörnli hut").
    public func place(named name: String) -> Place? {
        if let exact = places.first(where: { $0.name == name }) { return exact }
        let key = Self.fold(name)
        return places.first { Self.fold($0.name) == key || $0.aliases.contains { Self.fold($0) == key } }
    }

    /// The nearest named place and its distance in metres.
    public func nearest(to point: (lat: Double, lon: Double)) -> (place: Place, distanceM: Double)? {
        places.map { ($0, Geo.distanceM(point, $0.point)) }.min { $0.1 < $1.1 }
    }

    static func fold(_ s: String) -> String {
        s.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: nil)
            .trimmingCharacters(in: .whitespaces)
    }
}
