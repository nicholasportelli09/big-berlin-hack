import UIKit
import UIKit.UIGestureRecognizerSubclass

/// `-summit-show-taps`: draws a short ripple where each touch lands, so screen recordings show the taps.
/// It sits on the window, never claims a touch and never delays one.
final class TapRipple: UIGestureRecognizer, UIGestureRecognizerDelegate {
    static func install() {
        let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows)
        guard let window = windows.first(where: \.isKeyWindow) ?? windows.first,
              !(window.gestureRecognizers ?? []).contains(where: { $0 is TapRipple }) else { return }
        let ripple = TapRipple(target: nil, action: nil)
        ripple.cancelsTouchesInView = false
        ripple.delaysTouchesBegan = false
        ripple.delaysTouchesEnded = false
        ripple.delegate = ripple
        window.addGestureRecognizer(ripple)
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        if let window = view {
            for touch in touches { draw(at: touch.location(in: window), in: window) }
        }
        state = .failed
    }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }

    private func draw(at point: CGPoint, in window: UIView) {
        let size: CGFloat = 46
        let ring = CAShapeLayer()
        ring.path = UIBezierPath(ovalIn: CGRect(x: -size / 2, y: -size / 2, width: size, height: size)).cgPath
        ring.position = point
        ring.fillColor = UIColor.white.withAlphaComponent(0.28).cgColor
        ring.strokeColor = UIColor.white.withAlphaComponent(0.85).cgColor
        ring.lineWidth = 2
        ring.zPosition = 10_000
        window.layer.addSublayer(ring)

        let fade = CABasicAnimation(keyPath: "opacity")
        fade.fromValue = 1
        fade.toValue = 0
        let grow = CABasicAnimation(keyPath: "transform.scale")
        grow.fromValue = 0.7
        grow.toValue = 1.35
        let group = CAAnimationGroup()
        group.animations = [fade, grow]
        group.duration = 0.5
        group.timingFunction = CAMediaTimingFunction(name: .easeOut)
        CATransaction.begin()
        CATransaction.setCompletionBlock { ring.removeFromSuperlayer() }
        ring.opacity = 0
        ring.add(group, forKey: "ripple")
        CATransaction.commit()
    }
}
