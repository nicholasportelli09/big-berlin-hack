import Foundation
import SummitContract

/// Distances, bearings, compass words and Swiss coordinates. Pure functions, no data files.
public enum Geo {
    static let earthRadiusM = 6_371_008.8

    /// Great-circle distance in metres.
    public static func distanceM(_ a: (lat: Double, lon: Double), _ b: (lat: Double, lon: Double)) -> Double {
        let p1 = a.lat * .pi / 180, p2 = b.lat * .pi / 180
        let dp = (b.lat - a.lat) * .pi / 180, dl = (b.lon - a.lon) * .pi / 180
        let h = sin(dp / 2) * sin(dp / 2) + cos(p1) * cos(p2) * sin(dl / 2) * sin(dl / 2)
        return 2 * earthRadiusM * asin(min(1, sqrt(h)))
    }

    /// Initial bearing from a to b, degrees clockwise from north, 0..<360.
    public static func bearingDeg(_ a: (lat: Double, lon: Double), _ b: (lat: Double, lon: Double)) -> Double {
        let p1 = a.lat * .pi / 180, p2 = b.lat * .pi / 180, dl = (b.lon - a.lon) * .pi / 180
        let y = sin(dl) * cos(p2)
        let x = cos(p1) * sin(p2) - sin(p1) * cos(p2) * cos(dl)
        return normalised(atan2(y, x) * 180 / .pi)
    }

    /// The point `distanceM` metres from `start` along `bearingDeg`.
    public static func destination(from start: (lat: Double, lon: Double), bearingDeg: Double,
                                   distanceM: Double) -> (lat: Double, lon: Double) {
        let d = distanceM / earthRadiusM, b = bearingDeg * .pi / 180
        let p1 = start.lat * .pi / 180, l1 = start.lon * .pi / 180
        let p2 = asin(sin(p1) * cos(d) + cos(p1) * sin(d) * cos(b))
        let l2 = l1 + atan2(sin(b) * sin(d) * cos(p1), cos(d) - sin(p1) * sin(p2))
        return (p2 * 180 / .pi, l2 * 180 / .pi)
    }

    public static func normalised(_ deg: Double) -> Double {
        let r = deg.truncatingRemainder(dividingBy: 360)
        return r < 0 ? r + 360 : r
    }

    /// "north", "north-east", ... (8 points), as spoken.
    public static func compassWord(_ deg: Double) -> String {
        let words = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]
        return words[Int((normalised(deg) + 22.5) / 45) % 8]
    }

    /// WGS84 -> Swiss LV95 (E, N), swisstopo's approximate formulas (about 1 m in Switzerland). Rega asks for
    /// these coordinates.
    public static func lv95(lat: Double, lon: Double) -> (e: Double, n: Double) {
        let p = (lat * 3600 - 169_028.66) / 10_000
        let l = (lon * 3600 - 26_782.5) / 10_000
        let e = 2_600_072.37 + 211_455.93 * l - 10_938.51 * l * p - 0.36 * l * p * p - 44.54 * l * l * l
        let n = 1_200_147.07 + 308_807.95 * p + 3_745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p
            + 119.79 * p * p * p
        return (e, n)
    }

    /// Swiss LV95 -> WGS84 (inverse approximate formulas).
    public static func wgs84(e: Double, n: Double) -> (lat: Double, lon: Double) {
        let y = (e - 2_600_000) / 1_000_000, x = (n - 1_200_000) / 1_000_000
        let lonS = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y * y * y
        let latS = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x
            - 0.0140 * x * x * x
        return (latS * 100 / 36, lonS * 100 / 36)
    }

    /// "2'617'049" the Swiss way, for screens.
    public static func swissGrouped(_ v: Double) -> String {
        let digits = String(Int(v.rounded()))
        var out = ""
        for (i, c) in digits.reversed().enumerated() {
            if i > 0 && i % 3 == 0 { out.append("'") }
            out.append(c)
        }
        return String(out.reversed())
    }
}

/// Text that is read aloud. Phone numbers digit by digit, as the content packs write them ("1 4 4").
public enum Spoken {
    public static func digits(_ number: String) -> String {
        number.filter(\.isNumber).map(String.init).joined(separator: " ")
    }

    /// "3261 metres" (whole metres; TTS reads the number).
    public static func metres(_ m: Double) -> String { "\(Int(m.rounded())) metres" }

    /// "1.4 kilometres" from 1 km, else metres rounded to 10.
    public static func distance(_ m: Double) -> String {
        if m >= 1_000 { return String(format: "%.1f kilometres", m / 1_000) }
        return "\(Int((m / 10).rounded()) * 10) metres"
    }
}
