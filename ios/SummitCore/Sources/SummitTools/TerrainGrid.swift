import Foundation
import SummitContract

/// The 10 m height grid (`terrain.json` + `heightmap_u16.bin`, CONTRACT section 3): elevation, slope angle and
/// aspect at any point inside the demo region. Row 0 is north; cells are 10 m in Swiss LV95.
public struct TerrainGrid: Sendable {
    public struct Info: Sendable, Decodable {
        public let bboxLV95: [Double]
        public let width: Int
        public let height: Int
        public let minM: Double
        public let maxM: Double
        public let cellM: Double
        public let attribution: String?

        enum CodingKeys: String, CodingKey {
            case bboxLV95 = "bbox_lv95", width, height, minM = "min_m", maxM = "max_m", cellM = "cell_m", attribution
        }
    }

    public let info: Info
    let values: [UInt16]

    public init(directory: URL) throws {
        let info = try JSONDecoder().decode(Info.self, from: Data(contentsOf: directory.appending(path: "terrain.json")))
        let raw = try Data(contentsOf: directory.appending(path: "heightmap_u16.bin"))
        let count = info.width * info.height
        guard raw.count == count * 2 else {
            throw ToolError.dataMissing("heightmap_u16.bin has \(raw.count) bytes, expected \(count * 2)")
        }
        self.info = info
        values = raw.withUnsafeBytes { buf in
            (0..<count).map { UInt16(littleEndian: buf.loadUnaligned(fromByteOffset: $0 * 2, as: UInt16.self)) }
        }
    }

    /// Grid position (fractional column, row) of a WGS84 point, nil outside the region.
    func cell(lat: Double, lon: Double) -> (x: Double, y: Double)? {
        let p = Geo.lv95(lat: lat, lon: lon)
        let b = info.bboxLV95
        let x = (p.e - b[0]) / info.cellM - 0.5, y = (b[3] - p.n) / info.cellM - 0.5
        guard x >= 0, y >= 0, x <= Double(info.width - 1), y <= Double(info.height - 1) else { return nil }
        return (x, y)
    }

    func raw(_ col: Int, _ row: Int) -> Double {
        let c = min(max(col, 0), info.width - 1), r = min(max(row, 0), info.height - 1)
        return info.minM + Double(values[r * info.width + c]) / 65_535 * (info.maxM - info.minM)
    }

    /// Elevation in metres (bilinear), nil outside the region.
    public func elevationM(lat: Double, lon: Double) -> Double? {
        guard let p = cell(lat: lat, lon: lon) else { return nil }
        let c = Int(p.x), r = Int(p.y), fx = p.x - Double(c), fy = p.y - Double(r)
        let top = raw(c, r) * (1 - fx) + raw(c + 1, r) * fx
        let bottom = raw(c, r + 1) * (1 - fx) + raw(c + 1, r + 1) * fx
        return top * (1 - fy) + bottom * fy
    }

    /// Slope angle (degrees) and aspect (the compass direction the slope faces, i.e. downhill, degrees from north)
    /// from the height differences around the point over `radiusCells` cells (1 = 10 m each side).
    public func slope(lat: Double, lon: Double, radiusCells: Int = 1) -> (angleDeg: Double, aspectDeg: Double)? {
        guard let p = cell(lat: lat, lon: lon) else { return nil }
        let c = Int(p.x.rounded()), r = Int(p.y.rounded()), k = max(1, radiusCells)
        let run = 2 * Double(k) * info.cellM
        let dzEast = (raw(c + k, r) - raw(c - k, r)) / run
        let dzNorth = (raw(c, r - k) - raw(c, r + k)) / run  // row 0 is north
        let angle = atan(sqrt(dzEast * dzEast + dzNorth * dzNorth)) * 180 / .pi
        let aspect = Geo.normalised(atan2(-dzEast, -dzNorth) * 180 / .pi)
        return (angle, aspect)
    }
}
