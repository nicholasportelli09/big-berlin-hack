import CoreLocation
import Foundation
import Observation

struct PositionFix: Equatable {
    let lat: Double
    let lon: Double
    let elevation: Double?
    let accuracy: Double?
    let heading: Double?
    let isDemo: Bool
    let capturedAt: Date?

    static let demo = PositionFix(lat: 45.9908, lon: 7.70683, elevation: 2552, accuracy: nil,
                                  heading: 245, isDemo: true, capturedAt: nil)

    var isRecent: Bool { capturedAt.map { abs($0.timeIntervalSinceNow) < 30 } ?? isDemo }

    var isWithinTerrain: Bool {
        (45.925452...46.050776).contains(lat) && (7.619108...7.852073).contains(lon)
    }

    func coordinateAhead(metres: Double) -> (lat: Double, lon: Double)? {
        guard let heading, heading.isFinite else { return nil }
        let radians = Double.pi / 180
        let degrees = metres / 6_371_000 / radians
        let north = degrees * cos(heading * radians)
        let east = degrees * sin(heading * radians) / cos(lat * radians)
        return (lat + north, lon + east)
    }

    var lv95: [Int]? {
        guard (45.7...48.0).contains(lat), (5.8...10.6).contains(lon) else { return nil }
        let p = (lat * 3600 - 169028.66) / 10000
        let l = (lon * 3600 - 26782.5) / 10000
        // swisstopo's WGS84 → Swiss national grid approximation.
        let east = 2_600_072.37 + 211455.93 * l - 10938.51 * l * p
            - 0.36 * l * p * p - 44.54 * l * l * l
        let north = 1_200_147.07 + 308807.95 * p + 3745.25 * l * l
            + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p * p * p
        return [Int(east.rounded()), Int(north.rounded())]
    }
}

@MainActor @Observable
final class LocationService: NSObject, @preconcurrency CLLocationManagerDelegate {
    private(set) var position: PositionFix?
    private(set) var denied = false

    @ObservationIgnored private let manager = CLLocationManager()
    @ObservationIgnored private var location: CLLocation?
    @ObservationIgnored private var compass: Double?
    @ObservationIgnored private var requesting = false

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBest
    }

    func start() {
        requesting = true
        applyAuthorization(manager)
    }

    func stop() {
        requesting = false
        manager.stopUpdatingLocation()
        manager.stopUpdatingHeading()
        location = nil
        compass = nil
        position = nil
    }

    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        if requesting { applyAuthorization(manager) }
    }

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard requesting, let fix = locations.last, fix.horizontalAccuracy >= 0,
              abs(fix.timestamp.timeIntervalSinceNow) < 30 else { return }
        location = fix
        publish()
    }

    func locationManager(_ manager: CLLocationManager, didUpdateHeading newHeading: CLHeading) {
        guard requesting, newHeading.headingAccuracy >= 0 else { return }
        compass = newHeading.trueHeading >= 0 ? newHeading.trueHeading : newHeading.magneticHeading
        publish()
    }

    private func applyAuthorization(_ manager: CLLocationManager) {
        switch manager.authorizationStatus {
        case .notDetermined:
            manager.requestWhenInUseAuthorization()
        case .authorizedWhenInUse, .authorizedAlways:
            denied = false
            manager.startUpdatingLocation()
            if CLLocationManager.headingAvailable() { manager.startUpdatingHeading() }
        case .denied, .restricted:
            denied = true
            position = nil
        @unknown default:
            break
        }
    }

    private func publish() {
        guard let location, abs(location.timestamp.timeIntervalSinceNow) < 30 else {
            position = nil
            return
        }
        position = PositionFix(
            lat: location.coordinate.latitude, lon: location.coordinate.longitude,
            elevation: location.verticalAccuracy >= 0 ? location.altitude : nil,
            accuracy: location.horizontalAccuracy, heading: compass, isDemo: false, capturedAt: location.timestamp
        )
    }
}
