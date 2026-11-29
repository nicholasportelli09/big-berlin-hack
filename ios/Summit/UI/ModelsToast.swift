// The on-device models' loading state as a small glass toast (Wiktor, 29 Nov 12:48): not a control, it never takes
// a tap. While the launch warm-up runs it counts the seconds; when it ends it says "Models ready" for about two seconds.

import SwiftUI

struct ModelsToastView: View {
    static let height: CGFloat = 40
    let toast: AppState.ModelsToast

    var body: some View {
        HStack(spacing: 8) {
            switch toast {
            case .loading(let since):
                ProgressView().controlSize(.small).tint(Brand.ink)
                TimelineView(.periodic(from: since, by: 1)) { context in
                    Text("Loading the on-device models · \(max(0, Int(context.date.timeIntervalSince(since)))) s")
                        .monospacedDigit()
                }
            case .ready:
                Image(systemName: "checkmark.circle.fill").foregroundStyle(Brand.orange)
                Text("Models ready")
            }
        }
        .font(Brand.sans(13, .medium))
        .foregroundStyle(Brand.ink)
        .lineLimit(1)
        .minimumScaleFactor(0.8)
        .padding(.horizontal, 14)
        .frame(height: Self.height)
        .glass(.panel, in: Capsule())
        .accessibilityElement(children: .combine)
    }
}
