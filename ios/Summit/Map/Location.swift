// GPS and compass for the map and the emergency report. A fix outside the bundled map area (the Zermatt region)
// is not passed on, so the demo position stays in place when the phone is somewhere else.

import CoreLocation

final class LocationProvider: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private var heading: Double?
    var onFix: ((_ lat: Double, _ lon: Double, _ heading: Double?, _ accuracy: Double) -> Void)?

    func start() {
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBest
        manager.requestWhenInUseAuthorization()
        manager.startUpdatingLocation()
        if CLLocationManager.headingAvailable() { manager.startUpdatingHeading() }
    }

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let fix = locations.last else { return }
        let c = fix.coordinate
        guard (45.92...46.06).contains(c.latitude), (7.60...7.84).contains(c.longitude) else { return }
        let h = heading
        let report = onFix
        DispatchQueue.main.async { report?(c.latitude, c.longitude, h, fix.horizontalAccuracy) }
    }

    func locationManager(_ manager: CLLocationManager, didUpdateHeading newHeading: CLHeading) {
        heading = newHeading.trueHeading >= 0 ? newHeading.trueHeading : newHeading.magneticHeading
    }

    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {}
}
