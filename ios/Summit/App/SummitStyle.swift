import SwiftUI

enum SummitStyle {
    static let ink = Color(red: 0.03, green: 0.06, blue: 0.09)
    static let panel = Color(red: 0.05, green: 0.09, blue: 0.13)
    static let ice = Color(red: 0.50, green: 0.89, blue: 1)
    static let amber = Color(red: 1, green: 0.67, blue: 0.29)
    static let red = Color(red: 0.98, green: 0.32, blue: 0.29)
    static let muted = Color(red: 0.72, green: 0.78, blue: 0.83)
    static let edge = Color.white.opacity(0.16)
}

struct InstrumentPanel: ViewModifier {
    @Environment(\.accessibilityReduceTransparency) private var opaque
    var radius: CGFloat = 20

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        content
            .background {
                shape.fill(SummitStyle.panel.opacity(opaque ? 1 : 0.93))
            }
            .overlay {
                shape.strokeBorder(SummitStyle.edge, lineWidth: 1)
                    .allowsHitTesting(false)
            }
    }
}

extension View {
    func instrumentPanel(radius: CGFloat = 20) -> some View {
        modifier(InstrumentPanel(radius: radius))
    }
}

struct OfflineBadge: View {
    var body: some View {
        Label("Offline", systemImage: "antenna.radiowaves.left.and.right.slash")
            .font(.system(.caption, design: .monospaced, weight: .semibold))
            .foregroundStyle(SummitStyle.ice)
            .padding(.horizontal, 11)
            .padding(.vertical, 8)
            .instrumentPanel(radius: 20)
            .accessibilityHint("Uses data stored on this device")
    }
}

struct SummitWordmark: View {
    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: "mountain.2")
                .font(.system(size: 22, weight: .medium))
                .foregroundStyle(SummitStyle.ice)
                .accessibilityHidden(true)
            Text("SUMMIT")
                .font(.system(.headline, design: .default, weight: .semibold))
                .tracking(3)
        }
        .foregroundStyle(.white)
        .accessibilityElement(children: .combine)
    }
}

struct MapIconButton: View {
    let icon: String
    let label: String
    var tint: Color = .white
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: icon)
                .font(.system(size: 18, weight: .medium))
                .foregroundStyle(tint)
                .frame(width: 48, height: 48)
                .instrumentPanel(radius: 20)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }
}
