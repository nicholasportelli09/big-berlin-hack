// The one screen: the 3D map fills it, and every control floats on top as glass. No bar, no plates.

import SwiftUI

struct RootView: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        GeometryReader { geo in
            ZStack {
                MapWebView(bridge: state.bridge)
                    .ignoresSafeArea()

                if !state.mapReady {
                    Brand.snow.ignoresSafeArea()
                    VStack(spacing: 10) {
                        Text("SUMMIT").font(Brand.sans(22, .light)).tracking(11)
                        Text("Loading terrain…").font(Brand.sans(13)).foregroundStyle(Brand.ink2)
                    }
                    .foregroundStyle(Brand.ink)
                }

                if state.voice != .idle {
                    ListeningOverlay()
                        .transition(.opacity)
                }

                // The scripted stand-in says so on screen (review F2): no on-device models answer in this build.
                if state.isScripted {
                    VStack {
                        Text("Scripted demo · no on-device models")
                            .font(Brand.sans(12, .medium)).foregroundStyle(.white)
                            .padding(.horizontal, 12).padding(.vertical, 6)
                            .background(Capsule().fill(Color.black.opacity(0.65)))
                        Spacer()
                    }
                    .padding(.top, 2)
                    .allowsHitTesting(false)
                }

                VStack(spacing: 0) {
                    TopBar()
                    HStack(alignment: .top) {
                        LegendView()
                        Spacer(minLength: 8)
                        CompassButton()
                    }
                    .padding(.top, 10)
                    .opacity(state.voice == .idle ? 1 : 0)

                    Spacer(minLength: 0)

                    if state.detent == .peek && state.voice == .idle {
                        HStack(alignment: .bottom) {
                            if !state.firstPerson && !state.lookingAround { ScaleBar() }
                            Spacer(minLength: 8)
                            MapRail()
                        }
                        .padding(.bottom, 12)
                        .transition(.opacity)
                    }

                    if state.lineCard, state.detent == .peek, let route = state.route, let options = route.options,
                       let chosen = options.firstIndex(where: { $0.selected }) {
                        LineCard(number: chosen + 1, option: options[chosen], going: route.going == true)
                            .opacity(state.voice == .idle ? 1 : 0)
                            .padding(.horizontal, -2)
                            .transition(.move(edge: .bottom).combined(with: .opacity))
                    } else {
                        AnswerSheet(halfHeight: geo.size.height * 0.46, fullHeight: max(200, geo.size.height - 56 - 8 - 20 - 96))
                            .opacity(state.voice == .idle ? 1 : 0)
                            .padding(.horizontal, -2)
                    }

                    BottomButtons()
                        .padding(.top, 8)
                }
                .padding(.horizontal, Brand.margin)
                .padding(.top, 8)
                // The route search is playing on the map: nothing else on the screen until the lines draw.
                .opacity(state.searching ? 0 : 1)
                .allowsHitTesting(!state.searching)

                // The models' toast in the top row, left of SOS: loading, then "Models ready". It never takes a tap.
                if let toast = state.modelsToast, state.voice == .idle {
                    ModelsToastView(toast: toast)
                        .frame(maxWidth: max(0, geo.size.width - 2 * Brand.margin - Brand.tap - 10), alignment: .leading)
                        .padding(.leading, Brand.margin)
                        .padding(.top, 8 + (Brand.tap - ModelsToastView.height) / 2)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                        .allowsHitTesting(false)
                        .transition(.move(edge: .top).combined(with: .opacity))
                }

                // The numbered line buttons have one place on the left edge and stay there, whichever card is up.
                if state.detent == .peek && state.voice == .idle && !state.searching {
                    LineButtons()
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                        .padding(.leading, Brand.margin)
                        .offset(y: -96)
                        .transition(.opacity)
                }
            }
            .animation(.easeOut(duration: 0.25), value: state.searching)
            .animation(.easeOut(duration: 0.25), value: state.modelsToast)
            .animation(.easeOut(duration: 0.2), value: state.voice)
            .animation(.spring(response: 0.34, dampingFraction: 0.86), value: state.detent)
            .animation(.spring(response: 0.34, dampingFraction: 0.86), value: state.lineCard)
            .onChange(of: state.detent) { _ in reportCover(geo) }
            .onChange(of: state.mapReady) { _ in reportCover(geo) }
        }
        .fullScreenCover(item: $state.emergency) { payload in
            EmergencyView(payload: payload)
                .environmentObject(state)
        }
        .fullScreenCover(isPresented: $state.cameraOpen) {
            CameraCheckView()
                .environmentObject(state)
        }
        // Under the camera and emergency screens the map draws nothing and frees its drawing buffer and close-up
        // tiles (terrain lowmem.js), so the photo models have the memory.
        .onChange(of: state.cameraOpen || state.emergency != nil) { _, covered in
            state.bridge.ui("away(on)", ["on": covered])
        }
    }

    /// Tells the map what the native controls hide, so it frames places and routes in the part you can see.
    private func reportCover(_ geo: GeometryProxy) {
        let top = geo.safeAreaInsets.top + 8 + Brand.tap + 8
        let sheet: CGFloat
        switch state.detent {
        case .peek: sheet = 140 // the avalanche row plus the answer
        case .half: sheet = geo.size.height * 0.46
        case .full: sheet = max(200, geo.size.height - 56 - 8 - 20 - 96)
        }
        let bottom = geo.safeAreaInsets.bottom + 96 + 8 + sheet
        state.bridge.ui("cover(t, b)", ["t": Double(top), "b": Double(bottom)])
    }
}

// MARK: - top: SOS (the avalanche level is at the top of the answer sheet, AvalancheRow)

struct TopBar: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        HStack(spacing: 10) {
            Spacer(minLength: 0)
            Button { state.sos() } label: {
                Text("SOS")
                    .font(Brand.sans(14, .semibold)).tracking(1.4)
                    .foregroundStyle(.white)
                    .frame(width: Brand.tap, height: Brand.tap)
                    .background(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).fill(Brand.sos))
                    .shadow(color: Brand.sos.opacity(0.35), radius: 9, y: 6)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Emergency")
        }
    }
}

/// The avalanche level in one line at the top of the sheet, always there, also folded: the number on its colour,
/// the word, and an "Out of date" tag when the bulletin is. The issue and validity times are in the Bulletin pane.
/// A tap opens the bulletin.
struct AvalancheRow: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        Button { state.openBulletin() } label: {
            HStack(spacing: 10) {
                DangerSquare(level: state.bulletin?.level, size: 30, radius: 8, font: Brand.sans(17, .semibold))
                Text(title).font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink).lineLimit(1)
                if stale {
                    Text("Out of date")
                        .font(Brand.sans(11, .semibold))
                        .foregroundStyle(Brand.warnInk)
                        .padding(.horizontal, 7).padding(.vertical, 4)
                        .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(Color(hex: 0xFFD24D)))
                } else if state.bulletin?.level == nil {
                    Text("none stored on this phone").font(Brand.mono(11)).foregroundStyle(Brand.ink2).lineLimit(1)
                }
                Spacer(minLength: 0)
            }
            .padding(.bottom, 10)
            .overlay(alignment: .bottom) { Rectangle().fill(Brand.hairline).frame(height: 1) }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel("Avalanche danger. \(title).\(stale ? " Out of date." : "") Open details.")
    }

    private var stale: Bool { state.bulletin?.stale ?? false }

    private var title: String {
        guard let level = state.bulletin?.level else { return "No avalanche bulletin" }
        return "\(level.word.prefix(1).uppercased())\(level.word.dropFirst()) · level \(level.n)"
    }
}

/// The danger number on the official EAWS colour. The colour is never the only signal: the number is always there.
struct DangerSquare: View {
    let level: DangerLevel?
    let size: CGFloat
    let radius: CGFloat
    let font: Font

    var body: some View {
        Text(level.map { String($0.n) } ?? "–")
            .font(font)
            .foregroundStyle(level?.n == 5 ? Color.white : Brand.ink)
            .frame(width: size, height: size)
            .background(RoundedRectangle(cornerRadius: radius, style: .continuous).fill(level.map { Color(css: $0.color) } ?? Color.gray.opacity(0.4)))
    }
}

// MARK: - instrument overlays

/// One control: the dial with the direction as letters, and under it the degrees and the altitude. The altitude is the
/// position's, or the tapped point's while one is marked (orange dot); a tap then puts that point away.
struct CompassButton: View {
    @EnvironmentObject var state: AppState

    private static let winds = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    private var degrees: Int { ((Int(state.view.bearing.rounded()) % 360) + 360) % 360 }
    private var wind: String { Self.winds[Int((Double(degrees) / 45).rounded()) % 8] }
    private var altitude: Double? { state.picked?.elevation_m ?? state.view.altitude_m }

    var body: some View {
        Button { if state.picked != nil { state.clearPicked() } else { state.northUp() } } label: {
            VStack(spacing: 0) {
                // The dial: the letters alone in the middle, the north mark on the rim, clear of them.
                ZStack {
                    Triangle()
                        .fill(Brand.orange)
                        .frame(width: 6, height: 5.5)
                        .offset(y: -21.5)
                        .rotationEffect(.degrees(-state.view.bearing))
                    Text(wind)
                        .font(Brand.sans(14, .medium))
                        .foregroundStyle(Brand.ink)
                }
                .frame(width: Brand.tap, height: Brand.tap)
                Text(String(format: "%03d°", degrees))
                    .font(Brand.mono(10.5))
                    .foregroundStyle(Brand.ink2)
                    .padding(.top, -3)
                    .padding(.bottom, altitude == nil ? 10 : 4)
                if let altitude {
                    HStack(spacing: 3) {
                        if state.picked != nil { Circle().fill(Brand.orange).frame(width: 6, height: 6) }
                        Text("\(thin(altitude)) m")
                            .font(Brand.mono(10.5))
                            .foregroundStyle(Brand.ink)
                            .lineLimit(1)
                            .fixedSize()
                    }
                    .padding(.bottom, 10)
                }
            }
            .frame(width: Brand.tap)
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .glass(.button, in: Capsule())
        .accessibilityLabel(state.picked != nil
            ? "Marked point, \(Int(altitude ?? 0)) metres. Tap to put it away."
            : "Compass, \(wind), \(degrees) degrees\(altitude.map { ", altitude \(Int($0)) metres" } ?? ""). Tap for north up.")
    }
}

struct Triangle: Shape {
    func path(in rect: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: rect.midX, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.maxX, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.minX, y: rect.maxY))
        p.closeSubpath()
        return p
    }
}

/// What the colours on the map mean, shown only while that layer is on.
struct LegendView: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if state.layers.slope {
                row("Slope", Brand.slope)
            }
            if state.layers.avalanche, let level = state.bulletin?.level {
                row("Bulletin", [("named slopes over 30°", Color(css: level.color))])
            }
            if state.layers.routes {
                row("Routes", [("trail", Color(hex: 0xFBC100)), ("mountain", Color(hex: 0xFD0000)), ("ski", Color(hex: 0x6E8BFF))])
            }
        }
    }

    private func row(_ name: String, _ items: [(String, Color)]) -> some View {
        HStack(spacing: 8) {
            Cap(name)
            ForEach(items.indices, id: \.self) { i in
                HStack(spacing: 4) {
                    RoundedRectangle(cornerRadius: 2).fill(items[i].1).frame(width: 10, height: 10)
                    Text(items[i].0).font(Brand.mono(11)).foregroundStyle(Brand.ink)
                }
            }
        }
        .padding(.horizontal, 10)
        .frame(height: 28)
        .glass(.panel, in: RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous))
    }
}

struct ScaleBar: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(state.view.scale_m >= 1000 ? "\(Int(state.view.scale_m / 1000)) km" : "\(Int(state.view.scale_m)) m")
                .font(Brand.mono(11))
            ScaleShape()
                .stroke(Color.white, lineWidth: 1.5)
                .frame(width: max(12, state.view.scale_px), height: 6)
        }
        .foregroundStyle(.white)
        .shadow(color: .black.opacity(0.9), radius: 2)
        .accessibilityHidden(true)
    }
}

struct ScaleShape: Shape {
    func path(in rect: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: rect.minX, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.minX, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.maxX, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.maxX, y: rect.minY))
        return p
    }
}

struct MapRail: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        VStack(spacing: 10) {
            VStack(spacing: 0) {
                zoomButton("plus", "Zoom in") { state.zoom(0.5) }
                Rectangle().fill(Brand.ink.opacity(0.12)).frame(width: Brand.tap, height: 1)
                zoomButton("minus", "Zoom out") { state.zoom(2) }
            }
            .glass(.button, in: Capsule())
            MapButton(symbol: "iphone.radiowaves.left.and.right", label: "Look around: the view turns with the phone", isOn: state.lookingAround) { state.toggleLookAround() }
            MapButton(symbol: "arrow.triangle.turn.up.right.diamond", label: "Navigation: choose where to go", isOn: state.route != nil) { state.openNavigation() }
        }
    }

    private func zoomButton(_ symbol: String, _ label: String, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol)
                .font(.system(size: 20, weight: .light))
                .foregroundStyle(Brand.ink)
                .frame(width: Brand.tap, height: Brand.tap)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }
}

// MARK: - bottom: three floating buttons

struct BottomButtons: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        HStack {
            Spacer()
            MapButton(symbol: "square.3.layers.3d", label: "Layers", isOn: state.detent != .peek && state.tab == .layers) {
                if state.detent != .peek && state.tab == .layers {
                    state.detent = .peek
                } else {
                    state.tab = .layers
                    state.detent = .half
                }
            }
            .opacity(state.voice == .idle ? 1 : 0.4)
            Spacer()
            TalkButton()
            Spacer()
            MapButton(symbol: "camera", label: "Camera hazard check") {
                state.photo = nil
                state.hazard = nil
                state.cameraOpen = true
            }
            .opacity(state.voice == .idle ? 1 : 0.4)
            Spacer()
        }
        .frame(height: 96)
    }
}

/// Hold to talk. A short tap latches instead (easier with gloves): tap once to start, tap again to send.
struct TalkButton: View {
    @EnvironmentObject var state: AppState
    @State private var pressedAt: Date?
    @State private var latched = false

    var body: some View {
        let listening = state.voice == .listening
        Image(systemName: "mic")
            .font(.system(size: 28, weight: .light))
            .foregroundStyle(listening ? Color.white : Brand.orange)
            .frame(width: Brand.talk, height: Brand.talk)
            .background(Circle().fill(listening ? Brand.orange : Color.clear))
            .glass(.button, in: Circle())
            .overlay(Circle().stroke(Brand.orange, lineWidth: 1.5))
            .overlay(Circle().stroke(Brand.orange.opacity(0.1), lineWidth: 6).padding(-4))
            .scaleEffect(pressedAt == nil ? 1 : 0.96)
            .contentShape(Circle())
            .gesture(
                DragGesture(minimumDistance: 0)
                    .onChanged { _ in
                        guard pressedAt == nil else { return }
                        pressedAt = Date()
                        if !latched { state.talkDown() }
                    }
                    .onEnded { _ in
                        let held = Date().timeIntervalSince(pressedAt ?? Date())
                        pressedAt = nil
                        if latched {
                            latched = false
                            state.talkUp()
                        } else if held < 0.35 {
                            latched = true
                        } else {
                            state.talkUp()
                        }
                    }
            )
            .accessibilityLabel(listening ? "Listening. Tap to send." : "Hold to talk")
            .accessibilityAddTraits(.isButton)
    }
}

/// Talk button for the full-screen states (emergency, camera), so they can be worked by voice alone:
/// tap, speak, tap again to send. White on dark.
struct ScreenTalkButton: View {
    @EnvironmentObject var state: AppState
    let hint: String

    var body: some View {
        let listening = state.voice == .listening
        HStack(spacing: 12) {
            Button {
                if listening { state.talkUp() } else { state.talkDown() }
            } label: {
                Image(systemName: "mic")
                    .font(.system(size: 22, weight: .light))
                    .foregroundStyle(Color.white)
                    .frame(width: Brand.tap, height: Brand.tap)
                    .background(Circle().fill(listening ? Brand.orange : Color.black.opacity(0.32)))
                    .overlay(Circle().stroke(listening ? Brand.orange : Color.white.opacity(0.85), lineWidth: 1.5))
                    .contentShape(Circle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(listening ? "Listening. Tap to send." : "Tap to talk")

            let line = state.voice == .idle ? hint : (state.transcript.isEmpty ? (state.voice == .listening ? "Listening…" : state.phase + "…") : state.transcript)
            if !line.isEmpty {
                Text(line).font(Brand.sans(13)).foregroundStyle(Color.white.opacity(0.85)).lineLimit(2)
            }
        }
    }
}
