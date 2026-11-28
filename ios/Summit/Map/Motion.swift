// The phone's orientation for look-around mode: which way the back camera points (heading and pitch) and how far
// the phone is rolled. The map page turns its view to match (window.summit.ui.orient), so the screen works like a
// window onto the terrain model. Runs only while look-around is on.

import CoreMotion
import Foundation

final class MotionProvider {
    private let manager = CMMotionManager()
    private let queue = OperationQueue()
    /// heading: degrees clockwise from north. pitch: degrees above the horizon. roll: degrees clockwise.
    var onOrientation: ((_ heading: Double, _ pitch: Double, _ roll: Double) -> Void)?

    var isAvailable: Bool { manager.isDeviceMotionAvailable }

    func start() {
        guard manager.isDeviceMotionAvailable, !manager.isDeviceMotionActive else { return }
        manager.deviceMotionUpdateInterval = 1.0 / 30.0
        // X points to magnetic north and Z up, so the attitude gives a compass heading.
        manager.startDeviceMotionUpdates(using: .xMagneticNorthZVertical, to: queue) { [weak self] motion, _ in
            guard let self, let motion else { return }
            let m = motion.attitude.rotationMatrix
            // The matrix is documented loosely, so find out which way it maps instead of assuming: gravity is known
            // in both frames (straight down in the reference frame, motion.gravity in the phone's frame).
            let g = motion.gravity
            let viaColumn = (-m.m13 - g.x) * (-m.m13 - g.x) + (-m.m23 - g.y) * (-m.m23 - g.y) + (-m.m33 - g.z) * (-m.m33 - g.z)
            let viaRow = (-m.m31 - g.x) * (-m.m31 - g.x) + (-m.m32 - g.y) * (-m.m32 - g.y) + (-m.m33 - g.z) * (-m.m33 - g.z)
            // Each phone axis written in the reference frame (x = north, y = west, z = up).
            let right: (Double, Double, Double)
            let top: (Double, Double, Double)
            let front: (Double, Double, Double) // out of the screen, toward the user
            if viaColumn <= viaRow {
                // reference -> phone: the phone's axes are the rows
                right = (m.m11, m.m12, m.m13); top = (m.m21, m.m22, m.m23); front = (m.m31, m.m32, m.m33)
            } else {
                right = (m.m11, m.m21, m.m31); top = (m.m12, m.m22, m.m32); front = (m.m13, m.m23, m.m33)
            }
            // The back camera looks along -front.
            let look = (-front.0, -front.1, -front.2)
            let pitch = asin(max(-1, min(1, look.2))) * 180 / .pi
            var heading: Double
            if abs(look.2) < 0.96 {
                heading = atan2(-look.1, look.0) * 180 / .pi // east is -y
            } else {
                // Pointing almost straight up or down: the top edge of the phone gives the direction instead.
                let s: Double = look.2 > 0 ? -1 : 1
                heading = atan2(-top.1 * s, top.0 * s) * 180 / .pi
            }
            if heading < 0 { heading += 360 }
            let roll = atan2(-right.2, top.2) * 180 / .pi
            let report = self.onOrientation
            DispatchQueue.main.async { report?(heading, pitch, abs(look.2) < 0.96 ? roll : 0) }
        }
    }

    func stop() {
        if manager.isDeviceMotionActive { manager.stopDeviceMotionUpdates() }
    }
}
