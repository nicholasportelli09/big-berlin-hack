// While the talk button is held: dark glass over the map, the live transcript, and a waveform.

import SwiftUI

struct ListeningOverlay: View {
    @EnvironmentObject var state: AppState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        ZStack(alignment: .bottomLeading) {
            Rectangle().fill(.ultraThinMaterial).environment(\.colorScheme, .dark)
            Brand.glassDark
            VStack(alignment: .leading, spacing: 14) {
                Cap(state.voice == .listening ? "Listening" : state.phase + "…", color: Brand.orange)
                Text(state.transcript.isEmpty ? " " : state.transcript + (state.voice == .listening ? " …" : ""))
                    .font(Brand.sans(34, .ultraLight))
                    .foregroundStyle(.white)
                    .fixedSize(horizontal: false, vertical: true)
                // Still moving, low and slow, after release: the phone is working, not frozen.
                Waveform(level: state.voice == .listening ? state.level : 0.22, moving: !reduceMotion)
                    .frame(height: 56)
                HStack {
                    Text(state.voice == .listening ? "Release to send"
                         : state.gettingReady ? "Still loading: the first answer takes longer" : "On this phone")
                    Spacer()
                    Text("on device · EN DE FR IT")
                }
                .font(Brand.mono(11))
                .foregroundStyle(.white.opacity(0.58))
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 150)
        }
        .ignoresSafeArea()
        .accessibilityElement(children: .combine)
    }
}

struct Waveform: View {
    let level: Double
    let moving: Bool

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: !moving)) { context in
            let t = context.date.timeIntervalSinceReferenceDate
            Canvas { ctx, size in
                let count = 44
                let step = size.width / CGFloat(count)
                for i in 0..<count {
                    let centre = 1 - abs(Double(i) / Double(count - 1) - 0.5) * 1.3
                    let wobble = abs(sin(t * 7.5 + Double(i) * 1.7) * sin(t * 3.2 + Double(i) * 0.6))
                    let h = max(3, CGFloat(level * centre * (0.25 + 0.75 * wobble)) * size.height)
                    let bar = CGRect(x: CGFloat(i) * step + step * 0.25, y: (size.height - h) / 2, width: step * 0.5, height: h)
                    ctx.fill(Path(bar), with: .color(Brand.orange))
                }
            }
        }
        .accessibilityHidden(true)
    }
}
