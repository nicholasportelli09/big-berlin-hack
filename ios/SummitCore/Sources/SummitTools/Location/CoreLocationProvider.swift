import CoreLocation
import Foundation
import SummitContract

/// Why there is no position. `spoken` is the fixed sentence the voice says instead.
public enum LocationError: Error, Equatable, CustomStringConvertible {
    /// The user said no (or the device restricts location): Settings > SUMMIT > Location.
    case permissionDenied
    /// The permission prompt is still open (the user has not answered it yet).
    case permissionPending
    /// No GPS fix arrived within the timeout (indoors, deep valley, first fix after a cold start).
    case noFix(timeoutS: Double)
    /// Core Location reported another failure.
    case failed(String)

    public var description: String {
        switch self {
        case .permissionDenied: return "location permission denied"
        case .permissionPending: return "location permission not answered yet"
        case .noFix(let t): return "no GPS fix within \(t) s"
        case .failed(let m): return "location failed: \(m)"
        }
    }

    public var spoken: String {
        switch self {
        case .permissionDenied: return "Location access is off. Turn it on in Settings for SUMMIT, then ask again."
        case .permissionPending: return "Allow location access for SUMMIT on the screen, then ask again."
        case .noFix, .failed: return "I have no GPS fix yet. Move under open sky and ask again."
        }
    }
}

/// GPS position and compass heading from Core Location. GPS works without any network.
///
/// The app needs `NSLocationWhenInUseUsageDescription` in its Info.plist, for example
/// "SUMMIT uses your position to show you on the map and to give rescuers your coordinates."
/// The first `current()` asks for permission; the manager and its delegate run on the main thread.
/// Heading (true north when the position is known, else magnetic) exists only on iOS; on macOS it is nil.
public final class CoreLocationProvider: NSObject, LocationProvider, CLLocationManagerDelegate, @unchecked Sendable {
    private struct State {
        var location: CLLocation?
        var headingDeg: Double?
        var denied = false
        var undetermined = false
        var failure: String?
    }

    /// How long `current()` waits for the first fix.
    public let timeoutS: Double
    /// Older fixes are not used: Core Location's first update can be the last known fix from hours ago, somewhere
    /// else.
    static let maxFixAgeS = 120.0
    private let lock = NSLock()
    private var state = State()
    /// Created and used on the main thread only.
    private var manager: CLLocationManager?

    public init(timeoutS: Double = 15) {
        self.timeoutS = timeoutS
        super.init()
    }

    /// The latest fix, waiting up to `timeoutS` for the first one.
    public func current() async throws -> Position {
        await MainActor.run { startIfNeeded() }
        let deadline = Date().addingTimeInterval(timeoutS)
        while true {
            let snapshot = lock.withLock { state }
            if snapshot.denied { throw LocationError.permissionDenied }
            if let fix = snapshot.location { return Self.position(fix, headingDeg: snapshot.headingDeg) }
            if Date() >= deadline {
                if snapshot.undetermined { throw LocationError.permissionPending }
                if let failure = snapshot.failure { throw LocationError.failed(failure) }
                throw LocationError.noFix(timeoutS: timeoutS)
            }
            try await Task.sleep(for: .milliseconds(200))
        }
    }

    /// Stops GPS and compass updates (call when the app goes to the background to save battery).
    @MainActor public func stop() {
        manager?.stopUpdatingLocation()
        #if os(iOS)
        manager?.stopUpdatingHeading()
        #endif
        // A restart waits for a new fix instead of returning the one from before the stop.
        lock.withLock { state.location = nil; state.headingDeg = nil }
    }

    @MainActor private func startIfNeeded() {
        let m = manager ?? CLLocationManager()
        if manager == nil {
            m.delegate = self
            m.desiredAccuracy = kCLLocationAccuracyBest
            manager = m
        }
        update(authorization: m.authorizationStatus)
        if m.authorizationStatus == .notDetermined { m.requestWhenInUseAuthorization() }
        m.startUpdatingLocation()
        #if os(iOS)
        if CLLocationManager.headingAvailable() { m.startUpdatingHeading() }
        #endif
    }

    private func update(authorization: CLAuthorizationStatus) {
        let denied = authorization == .denied || authorization == .restricted
        let undetermined = authorization == .notDetermined
        lock.withLock { state.denied = denied; state.undetermined = undetermined }
    }

    /// A fix worth using: Core Location gave it an accuracy, and it is at most `maxFixAgeS` old.
    static func isUsable(_ fix: CLLocation, now: Date = Date()) -> Bool {
        fix.horizontalAccuracy >= 0 && now.timeIntervalSince(fix.timestamp) <= maxFixAgeS
    }

    static func position(_ fix: CLLocation, headingDeg: Double?) -> Position {
        Position(latitude: fix.coordinate.latitude, longitude: fix.coordinate.longitude,
                 elevationM: fix.verticalAccuracy > 0 ? fix.altitude : nil, headingDeg: headingDeg,
                 accuracyM: fix.horizontalAccuracy >= 0 ? fix.horizontalAccuracy : nil, timestamp: fix.timestamp)
    }

    // MARK: CLLocationManagerDelegate (main thread)

    public func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        update(authorization: manager.authorizationStatus)
    }

    public func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        let now = Date()
        guard let fix = locations.last(where: { Self.isUsable($0, now: now) }) else { return }
        lock.withLock { state.location = fix; state.failure = nil }
    }

    public func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        let code = (error as? CLError)?.code
        if code == .denied { lock.withLock { state.denied = true }; return }
        if code == .locationUnknown { return }  // still searching; Core Location keeps trying
        lock.withLock { state.failure = error.localizedDescription }
    }

    #if os(iOS)
    public func locationManager(_ manager: CLLocationManager, didUpdateHeading newHeading: CLHeading) {
        let heading: Double?
        if newHeading.headingAccuracy < 0 { heading = nil }  // not calibrated / no reading
        else if newHeading.trueHeading >= 0 { heading = newHeading.trueHeading }
        else { heading = newHeading.magneticHeading }
        lock.withLock { state.headingDeg = heading }
    }
    #endif
}
