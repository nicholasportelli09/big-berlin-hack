// Summit brand tokens for SwiftUI: light liquid glass, one orange accent, black type, Geist + Geist Mono.
// Same values as brand/tokens.css and brand/SummitTheme.swift (brand/README.md explains each one).

import SwiftUI
import CoreText

extension Color {
    init(hex: UInt32, opacity: Double = 1) {
        self.init(.sRGB,
                  red: Double((hex >> 16) & 0xFF) / 255,
                  green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255,
                  opacity: opacity)
    }

    /// "#ff9900" from the map page (danger and route colours).
    init(css: String) {
        let s = css.trimmingCharacters(in: CharacterSet(charactersIn: "# "))
        self.init(hex: UInt32(s, radix: 16) ?? 0x888888)
    }
}

enum Brand {
    // main: liquid glass / white
    static let snow = Color(hex: 0xF4F6F8)
    static let glassEdge = Color.white.opacity(0.62)
    // holo glass (design/holographic): foil rim and cold glow on every glass shape
    static let holoGlow = Color(hex: 0xBEE8FF, opacity: 0.7)
    static let holoRim = LinearGradient(
        stops: [.init(color: .white, location: 0),
                .init(color: Color(hex: 0xAAE4FF, opacity: 0.95), location: 0.28),
                .init(color: Color.white.opacity(0.55), location: 0.52),
                .init(color: Color(hex: 0xD6C4FF, opacity: 0.9), location: 0.78),
                .init(color: .white, location: 1)],
        startPoint: .topLeading, endPoint: .bottomTrailing)
    // secondary: orange, one accent per screen
    static let orange = Color(hex: 0xFF5A1F)
    static let orangeInk = Color(hex: 0xC2410C) // orange text on white or glass
    static let orangeSoft = Color(hex: 0xFF5A1F, opacity: 0.12)
    // third: black
    static let ink = Color(hex: 0x0A0A0B)
    static let ink2 = Color(hex: 0x0A0A0B, opacity: 0.66)
    static let ink3 = Color(hex: 0x0A0A0B, opacity: 0.5)
    static let hairline = Color(hex: 0x0A0A0B, opacity: 0.1)
    static let glassDark = Color(hex: 0x0A0A0B, opacity: 0.55)
    // kept apart from the brand
    static let warn = Color(hex: 0xFFB020)
    static let warnInk = Color(hex: 0x8A4B00)
    static let sos = Color(hex: 0xE2231A)
    static let sosBackground = Color(hex: 0x140504)
    static let sosLine = Color(hex: 0x6B2A24)
    static let slope: [(String, Color)] = [("30°", Color(hex: 0xF5E400)), ("35°", Color(hex: 0xFF9800)), ("40°", Color(hex: 0xF02020)), ("45°+", Color(hex: 0xA020F0))]

    // sizes
    static let tap: CGFloat = 56
    static let talk: CGFloat = 84
    static let margin: CGFloat = 14
    static let radiusS: CGFloat = 12
    static let radiusM: CGFloat = 20
    static let radiusL: CGFloat = 28

    static func sans(_ size: CGFloat, _ weight: Font.Weight = .regular) -> Font {
        let name: String
        switch weight {
        case .ultraLight, .thin: name = "Geist-ExtraLight"
        case .light: name = "Geist-Light"
        case .medium: name = "Geist-Medium"
        case .semibold, .bold, .heavy, .black: name = "Geist-SemiBold"
        default: name = "Geist-Regular"
        }
        return .custom(name, size: size)
    }

    static func mono(_ size: CGFloat, medium: Bool = false) -> Font {
        .custom(medium ? "GeistMono-Medium" : "GeistMono-Regular", size: size)
    }

    /// The fonts ship in the app bundle. Registering them here means no Info.plist entry is needed.
    static func registerFonts() {
        for url in Bundle.main.urls(forResourcesWithExtension: "ttf", subdirectory: nil) ?? [] {
            CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
        }
    }
}

// MARK: - Glass

enum GlassKind {
    case button // mostly clear: floating round buttons
    case panel // readable text on top: chips, the answer card
    case strong // the open sheet, long text

    var tint: Double {
        switch self {
        case .button: return 0.1
        case .panel: return 0.42
        case .strong: return 0.72
        }
    }
}

extension View {
    /// Liquid glass on iOS 26, a thin material with a white tint and rim before that. Never a dark plate.
    /// Every glass shape also gets the holo rim and its cold glow (design/holographic).
    func glass<S: Shape>(_ kind: GlassKind, in shape: S) -> some View {
        self.modifier(GlassBase(kind: kind, shape: shape))
            .modifier(HoloRim(shape: shape))
    }

    /// Small HUD corner brackets just outside a card. Only on the cards that matter (danger chip, point readout,
    /// emergency position), never everywhere.
    func hudTicks(_ color: Color = .white, glow: Color = Brand.holoGlow) -> some View {
        overlay(HUDTicks().stroke(color, lineWidth: 1).shadow(color: glow, radius: 3).padding(-5).allowsHitTesting(false))
    }
}

private struct GlassBase<S: Shape>: ViewModifier {
    let kind: GlassKind
    let shape: S
    @ViewBuilder
    func body(content: Content) -> some View {
        #if compiler(>=6.2)
        if #available(iOS 26.0, *) {
            content.background(shape.fill(Color.white.opacity(kind.tint)))
                .glassEffect(.regular, in: shape)
        } else {
            content.modifier(MaterialGlass(kind: kind, shape: shape))
        }
        #else
        content.modifier(MaterialGlass(kind: kind, shape: shape))
        #endif
    }
}

/// Holo glass: a 1 pt foil rim (white with a pale ice and lilac sheen) and a soft cold glow around the shape.
/// The glow is a blurred stroke behind the glass, so text and icons on top cast no glow. Off with Reduce Transparency.
private struct HoloRim<S: Shape>: ViewModifier {
    let shape: S
    @Environment(\.accessibilityReduceTransparency) private var reduce
    @ViewBuilder
    func body(content: Content) -> some View {
        if reduce {
            content.overlay(shape.stroke(Brand.glassEdge, lineWidth: 1).allowsHitTesting(false))
        } else {
            content
                .background(shape.stroke(Brand.holoGlow, lineWidth: 3).blur(radius: 7).allowsHitTesting(false))
                .overlay(shape.stroke(Brand.holoRim, lineWidth: 1).allowsHitTesting(false))
        }
    }
}

/// Eight short lines, two at each corner.
struct HUDTicks: Shape {
    var length: CGFloat = 10
    func path(in r: CGRect) -> Path {
        var p = Path()
        let l = length
        for (x, y, dx, dy) in [(r.minX, r.minY, l, l), (r.maxX, r.minY, -l, l), (r.minX, r.maxY, l, -l), (r.maxX, r.maxY, -l, -l)] {
            p.move(to: CGPoint(x: x + dx, y: y)); p.addLine(to: CGPoint(x: x, y: y)); p.addLine(to: CGPoint(x: x, y: y + dy))
        }
        return p
    }
}

private struct MaterialGlass<S: Shape>: ViewModifier {
    let kind: GlassKind
    let shape: S
    func body(content: Content) -> some View {
        content
            .background(shape.fill(Color.white.opacity(kind.tint)))
            .background(shape.fill(.ultraThinMaterial))
            .shadow(color: .black.opacity(0.16), radius: 12, y: 6)
    }
}

/// Layers, camera, locate, zoom: a 56 pt glass circle with a thin black icon, orange when on. No label, no plate.
struct MapButton: View {
    let symbol: String
    let label: String
    var isOn = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: symbol)
                .font(.system(size: 20, weight: .light))
                .foregroundStyle(isOn ? Brand.orange : Brand.ink)
                .frame(width: Brand.tap, height: Brand.tap)
                .contentShape(Circle())
        }
        .buttonStyle(.plain)
        .glass(.button, in: Circle())
        .overlay(Circle().stroke(isOn ? Brand.orange : .clear, lineWidth: 1))
        .accessibilityLabel(label)
    }
}

/// Small caps label: 11 pt medium, tracked.
struct Cap: View {
    let text: String
    var color: Color = Brand.ink3
    init(_ text: String, color: Color = Brand.ink3) { self.text = text; self.color = color }
    var body: some View {
        Text(text.uppercased()).font(Brand.sans(11, .medium)).tracking(1.3).foregroundStyle(color)
    }
}

/// 2619010 -> "2 619 010" (thin spaces), as on the map page.
func thin(_ value: Double) -> String {
    let n = Int(value.rounded())
    let digits = String(abs(n))
    var out = ""
    for (i, ch) in digits.enumerated() {
        if i > 0 && (digits.count - i) % 3 == 0 { out.append("\u{2009}") }
        out.append(ch)
    }
    return (n < 0 ? "-" : "") + out
}
