// Summit brand tokens for SwiftUI. Same values as brand/tokens.css; brand/README.md explains them.
// Fonts: add brand/fonts/ios/*.ttf to the app target and list them under UIAppFonts in Info.plist:
//   Geist-ExtraLight.ttf, Geist-Light.ttf, Geist-Regular.ttf, Geist-Medium.ttf, Geist-SemiBold.ttf,
//   GeistMono-Regular.ttf, GeistMono-Medium.ttf   (SIL Open Font License 1.1, brand/fonts/OFL.txt)

import SwiftUI

extension Color {
    init(hex: UInt32, opacity: Double = 1) {
        self.init(.sRGB,
                  red: Double((hex >> 16) & 0xFF) / 255,
                  green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255,
                  opacity: opacity)
    }
}

enum Summit {

    // MARK: Colour
    enum Palette {
        // 1. main: liquid glass / white
        static let white      = Color(hex: 0xFFFFFF)
        static let snow       = Color(hex: 0xF4F6F8)            // solid fallback (Reduce Transparency)
        static let glassEdge  = Color.white.opacity(0.62)        // 1 pt rim on glass
        static let glassEdgeDim = Color.white.opacity(0.30)
        // 2. secondary: orange, one accent per screen
        static let orange     = Color(hex: 0xFF5A1F)             // talk ring, active, selection
        static let orangeInk  = Color(hex: 0xC2410C)             // orange text on white or glass
        static let orangeSoft = Color(hex: 0xFF5A1F, opacity: 0.14)
        static let onOrange   = Color.white
        // 3. black: type, icons, dark glass
        static let ink        = Color(hex: 0x0A0A0B)
        static let ink2       = Color(hex: 0x0A0A0B, opacity: 0.64)
        static let ink3       = Color(hex: 0x0A0A0B, opacity: 0.46)
        static let hairline   = Color(hex: 0x0A0A0B, opacity: 0.10)
        static let glassDark  = Color(hex: 0x0A0A0B, opacity: 0.55) // listening overlay, camera
        // map labels sit straight on the terrain with a dark halo, no plate
        static let mapLabel   = Color.white
    }

    /// Official EAWS avalanche danger scale. Not brand colours: never use them for decoration.
    enum Danger {
        static let level: [Int: Color] = [
            1: Color(hex: 0xCCFF66), 2: Color(hex: 0xFFFF00), 3: Color(hex: 0xFF9900),
            4: Color(hex: 0xFF0000), 5: Color(hex: 0xA00000),
        ]
        static func numeral(_ lvl: Int) -> Color { lvl == 5 ? .white : Color(hex: 0x0A0A0B) }
        static let warn    = Color(hex: 0xFFB020)               // stale bulletin, named slopes
        static let slope30 = Color(hex: 0xF5E400)
        static let slope35 = Color(hex: 0xFF9800)
        static let slope40 = Color(hex: 0xF02020)
        static let slope45 = Color(hex: 0xA020F0)
    }

    enum Route {
        static let one   = Color.white                          // draw with a 1.5 pt black casing
        static let two   = Color(hex: 0x4CC9FF)
        static let three = Color(hex: 0xC86BFF)
    }

    /// Emergency state only (SOS button, emergency screen).
    enum Emergency {
        static let red        = Color(hex: 0xE2231A)
        static let onRed      = Color.white
        static let background = Color(hex: 0x140504)
    }

    // MARK: Type (Geist + Geist Mono)
    enum Typeface {
        static func sans(_ size: CGFloat, _ weight: Font.Weight = .regular) -> Font {
            let name: String
            switch weight {
            case .ultraLight, .thin: name = "Geist-ExtraLight"
            case .light:             name = "Geist-Light"
            case .medium:            name = "Geist-Medium"
            case .semibold, .bold, .heavy, .black: name = "Geist-SemiBold"
            default:                 name = "Geist-Regular"
            }
            return .custom(name, size: size)
        }
        static func mono(_ size: CGFloat, _ weight: Font.Weight = .regular) -> Font {
            .custom(weight == .medium ? "GeistMono-Medium" : "GeistMono-Regular", size: size)
        }

        static let micro   = sans(11, .medium)   // caps, tracking 1.3 (≈0.12em)
        static let small   = sans(13)
        static let body    = sans(15)
        static let lead    = sans(19)            // the answer
        static let title   = sans(24, .light)
        static let display = sans(34, .ultraLight) // transcript, big numbers
        static let readout = mono(13)            // elevation, slope, grid, times, phone numbers
        static let readoutLarge = mono(24)       // emergency position
    }

    // MARK: Space, shape, size
    enum Space { static let s1: CGFloat = 4, s2: CGFloat = 8, s3: CGFloat = 12, s4: CGFloat = 16, s5: CGFloat = 24, s6: CGFloat = 32, margin: CGFloat = 16 }
    enum Radius { static let xs: CGFloat = 8, s: CGFloat = 12, m: CGFloat = 20, l: CGFloat = 32 } // use .continuous corners
    enum Size { static let tap: CGFloat = 56, talk: CGFloat = 84, icon: CGFloat = 24, hairline: CGFloat = 1, iconStroke: CGFloat = 1.5 }

    // MARK: Glass (values match the CSS fallback)
    enum Glass {
        static let buttonFill: Double = 0.24   // white opacity
        static let panelFill: Double = 0.58
        static let strongFill: Double = 0.82
        static let buttonBlur: CGFloat = 22
        static let panelBlur: CGFloat = 30
        static let saturation: Double = 1.8
        static let shadowOpacity: Double = 0.16
        static let shadowRadius: CGFloat = 12
        static let shadowY: CGFloat = 6
    }
}

// MARK: - Glass surfaces

extension View {
    /// Liquid glass on iOS 26+, ultra-thin material with a white rim before that. Never a dark plate.
    @ViewBuilder
    func summitGlass<S: Shape>(_ shape: S, interactive: Bool = true) -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(interactive ? .regular.interactive() : .regular, in: shape)
        } else {
            self.background(.ultraThinMaterial, in: shape)
                .overlay(shape.stroke(Summit.Palette.glassEdge, lineWidth: Summit.Size.hairline))
                .shadow(color: .black.opacity(Summit.Glass.shadowOpacity), radius: Summit.Glass.shadowRadius, y: Summit.Glass.shadowY)
        }
    }
}

/// Layers, camera, locate, zoom: glass circle, thin black icon, orange when on.
struct SummitMapButton: View {
    let symbol: String           // "square.3.layers.3d", "camera", "location", "plus", "minus"
    var isOn = false
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Image(systemName: symbol)
                .font(.system(size: 20, weight: .light))
                .foregroundStyle(isOn ? Summit.Palette.orange : Summit.Palette.ink)
                .frame(width: Summit.Size.tap, height: Summit.Size.tap)
        }
        .buttonStyle(.plain)
        .summitGlass(Circle())
    }
}

/// Microphone: glass circle with a thin orange ring; fills orange while listening.
struct SummitTalkButton: View {
    var isListening: Bool
    var body: some View {
        Image(systemName: "mic")
            .font(.system(size: 28, weight: .light))
            .foregroundStyle(isListening ? Summit.Palette.onOrange : Summit.Palette.orange)
            .frame(width: Summit.Size.talk, height: Summit.Size.talk)
            .background(Circle().fill(isListening ? Summit.Palette.orange : .clear))
            .summitGlass(Circle())
            .overlay(Circle().stroke(Summit.Palette.orange, lineWidth: 1.5))
            .accessibilityLabel("Hold to talk")
    }
}
