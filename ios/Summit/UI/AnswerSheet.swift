// The answer: a floating glass card above the buttons. Drag it up (or tap it) and it grows into the sheet with
// the bulletin, the route options and the layers. Detail on demand, nothing deeper than one tap.

import SwiftUI

struct AnswerSheet: View {
    @EnvironmentObject var state: AppState
    let halfHeight: CGFloat
    let fullHeight: CGFloat

    var body: some View {
        VStack(spacing: 0) {
            head
            if state.detent != .peek {
                tabs
                ScrollView {
                    Group {
                        switch state.tab {
                        case .bulletin: BulletinPane()
                        case .routes: RoutesPane()
                        case .layers: LayersPane()
                        }
                    }
                    .padding(16)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .frame(height: state.detent == .peek ? nil : (state.detent == .half ? halfHeight : fullHeight), alignment: .top)
        .frame(maxWidth: .infinity)
        .glass(state.detent == .peek ? .panel : .strong, in: RoundedRectangle(cornerRadius: Brand.radiusL, style: .continuous))
        .clipShape(RoundedRectangle(cornerRadius: Brand.radiusL, style: .continuous))
    }

    private var head: some View {
        VStack(alignment: .leading, spacing: 4) {
            Capsule().fill(Brand.ink.opacity(0.22)).frame(width: 36, height: 4)
                .frame(maxWidth: .infinity)
                .padding(.top, 9)
                .padding(.bottom, 6)
            AvalancheRow()
                .padding(.bottom, 6)
            // Folded: only the level and the answer. What was said comes with the unfolded sheet.
            if !state.said.isEmpty && state.detent != .peek {
                Text("You said: “\(state.said)”").font(Brand.mono(11)).foregroundStyle(Brand.ink3).lineLimit(1)
            }
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                if state.speaking { SpeakingBars() }
                Text(state.answer)
                    .font(Brand.sans(17))
                    .foregroundStyle(state.isHint ? Brand.ink2 : Brand.ink)
                    .lineLimit(state.detent == .peek ? 3 : 6)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 18)
        .padding(.bottom, 14)
        .contentShape(Rectangle())
        .onTapGesture { state.detent = state.detent == .peek ? .half : .peek }
        .gesture(
            DragGesture(minimumDistance: 12).onEnded { drag in
                let order: [SheetDetent] = [.peek, .half, .full]
                guard let i = order.firstIndex(of: state.detent) else { return }
                if drag.translation.height < -30 { state.detent = order[min(i + 1, 2)] }
                if drag.translation.height > 30 { state.detent = order[max(i - 1, 0)] }
            }
        )
        .accessibilityAddTraits(.isButton)
    }

    private var tabs: some View {
        HStack(spacing: 0) {
            ForEach(SheetTab.allCases, id: \.self) { tab in
                Button {
                    state.tab = tab
                } label: {
                    VStack(spacing: 0) {
                        Spacer(minLength: 0)
                        Cap(tab.rawValue, color: state.tab == tab ? Brand.ink : Brand.ink3)
                        Spacer(minLength: 0)
                        Rectangle().fill(state.tab == tab ? Brand.orange : Color.clear).frame(width: 44, height: 1.5)
                    }
                    .frame(maxWidth: .infinity)
                    .frame(height: Brand.tap)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
        .overlay(Rectangle().fill(Brand.hairline).frame(height: 1), alignment: .top)
        .overlay(Rectangle().fill(Brand.hairline).frame(height: 1), alignment: .bottom)
    }
}

/// Three small bars that move while the answer is read aloud.
struct SpeakingBars: View {
    var body: some View {
        TimelineView(.animation(minimumInterval: 0.12)) { context in
            let t = context.date.timeIntervalSinceReferenceDate
            HStack(alignment: .bottom, spacing: 2) {
                ForEach(0..<3, id: \.self) { i in
                    RoundedRectangle(cornerRadius: 1)
                        .fill(Brand.orange)
                        .frame(width: 3, height: 4 + 8 * abs(sin(t * 5 + Double(i) * 0.9)))
                }
            }
            .frame(height: 12, alignment: .bottom)
        }
        .accessibilityHidden(true)
    }
}

// MARK: - bulletin

struct BulletinPane: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            official
            // Online extras: live web conditions (Tavily) and a check-in text (Vonage). Both stay quiet without signal.
            LiveConditionsCard(online: state.online)
            CheckInCard(online: state.online)
        }
    }

    @ViewBuilder
    private var official: some View {
        if let b = state.bulletin, let level = b.level {
            VStack(alignment: .leading, spacing: 16) {
                HStack(spacing: 16) {
                    DangerSquare(level: level, size: 76, radius: 16, font: Brand.sans(44, .medium))
                    VStack(alignment: .leading, spacing: 3) {
                        Text("\(level.word.prefix(1).uppercased())\(level.word.dropFirst())").font(Brand.sans(24, .light)).foregroundStyle(Brand.ink)
                        Text("SLF bulletin · \(b.region)").font(Brand.sans(13)).foregroundStyle(Brand.ink2)
                        // The issue time is always shown with bulletin text.
                        Text("Issued \(swissTime(b.issued))").font(Brand.mono(12)).foregroundStyle(Brand.ink)
                        if let end = b.validUntil {
                            Text("Valid to \(swissTime(end))").font(Brand.mono(12)).foregroundStyle(b.stale ? Brand.warnInk : Brand.ink)
                        }
                    }
                }
                if b.stale {
                    NoteLine(text: "This bulletin is out of date. Get a new one before you rely on it.")
                }
                HStack(alignment: .top, spacing: 18) {
                    AspectRose(aspects: b.aspects, color: Color(css: level.color))
                        .frame(width: 128, height: 128)
                    VStack(alignment: .leading, spacing: 12) {
                        fact("Problem", b.problems.joined(separator: ", ").capitalizedFirst)
                        fact("Slopes facing", b.arc.capitalizedFirst)
                        fact("Elevation", "Above \(thin(b.lower)) m")
                    }
                }
                if let here = state.here {
                    VStack(alignment: .leading, spacing: 4) {
                        Cap(here.place ?? "This point")
                        Text("About \(thin((here.elev / 10).rounded() * 10)) m, the ground faces \(here.aspect): \(here.inZone ? "inside" : "outside") the aspects and elevations the bulletin names.")
                            .font(Brand.sans(15)).foregroundStyle(Brand.ink)
                    }
                }
                if !b.comment.isEmpty {
                    Text(plainText(b.comment)).font(Brand.sans(15)).foregroundStyle(Brand.ink2)
                }
                Text("Official SLF bulletin stored on this phone. The map marks the slopes the bulletin names; it is not our own assessment. Summit is an aid, not a replacement for training, a guide or your own judgement.")
                    .font(Brand.sans(12)).foregroundStyle(Brand.ink3)
            }
        } else {
            Text("No avalanche bulletin is stored on this phone.").font(Brand.sans(15)).foregroundStyle(Brand.ink2)
        }
    }

    private func fact(_ name: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Cap(name)
            Text(value).font(Brand.sans(15)).foregroundStyle(Brand.ink)
        }
    }
}

struct NoteLine: View {
    let text: String
    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: "exclamationmark.triangle").font(.system(size: 14, weight: .light))
            Text(text).font(Brand.sans(13))
        }
        .foregroundStyle(Color(hex: 0x6B4300))
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).fill(Brand.warn.opacity(0.16)))
        .overlay(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).stroke(Brand.warn.opacity(0.5), lineWidth: 1))
    }
}

/// The eight compass sectors. The ones the bulletin names are filled in the danger colour and also hatched,
/// so the colour is never the only signal.
struct AspectRose: View {
    let aspects: [String]
    let color: Color
    private let names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

    var body: some View {
        Canvas { ctx, size in
            let c = CGPoint(x: size.width / 2, y: size.height / 2)
            let r = min(size.width, size.height) / 2 - 12
            for (i, name) in names.enumerated() {
                let mid = Double(i) * 45 - 90
                var sector = Path()
                sector.move(to: c)
                sector.addArc(center: c, radius: r, startAngle: .degrees(mid - 22.5), endAngle: .degrees(mid + 22.5), clockwise: false)
                sector.closeSubpath()
                let on = aspects.contains(name)
                ctx.fill(sector, with: .color(on ? color : Brand.ink.opacity(0.08)))
                if on {
                    var hatch = ctx
                    hatch.clip(to: sector)
                    var lines = Path()
                    var x = -size.height
                    while x < size.width {
                        lines.move(to: CGPoint(x: x, y: size.height))
                        lines.addLine(to: CGPoint(x: x + size.height, y: 0))
                        x += 6
                    }
                    hatch.stroke(lines, with: .color(.black.opacity(0.4)), lineWidth: 1.5)
                }
                ctx.stroke(sector, with: .color(.white), lineWidth: 2)
            }
            ctx.fill(Path(ellipseIn: CGRect(x: c.x - 11, y: c.y - 11, width: 22, height: 22)), with: .color(.white))
            for (label, angle) in [("N", -90.0), ("E", 0.0), ("S", 90.0), ("W", 180.0)] {
                let a = angle * .pi / 180
                let p = CGPoint(x: c.x + cos(a) * (r + 8), y: c.y + sin(a) * (r + 8))
                ctx.draw(Text(label).font(Brand.sans(10, .semibold)).foregroundColor(label == "N" ? Brand.ink : Brand.ink3), at: p)
            }
        }
        .accessibilityLabel("Slopes facing \(aspects.joined(separator: ", "))")
    }
}

extension String {
    var capitalizedFirst: String {
        guard let first = self.first else { return self }
        return String(first).uppercased() + String(self.dropFirst())
    }
}

// MARK: - routes

struct RoutesPane: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        if let route = state.route, !state.navEditing {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 8) {
                    if route.options == nil { RouteSwatch(color: route.color ?? "#ffffff") }
                    Text(route.title).font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink)
                }
                if let options = route.options {
                    ForEach(Array(options.enumerated()), id: \.offset) { index, option in
                        Button {
                            state.selectRoute(index)
                        } label: {
                            RouteCard(number: index + 1, option: option)
                        }
                        .buttonStyle(.plain)
                    }
                    Text("Possible lines, worked out from steepness only. They do not know about snow, ice, crevasses or closures. Check them yourself.")
                        .font(Brand.sans(12)).foregroundStyle(Brand.ink3)
                    if route.going != true {
                        let chosen = (options.firstIndex { $0.selected } ?? 0) + 1
                        WideButton(title: "Go with line \(chosen)", symbol: "arrow.triangle.turn.up.right.diamond", primary: true) { state.startRoute() }
                    }
                } else {
                    KnownRoute(route: route)
                }
                HStack(spacing: 8) {
                    WideButton(title: "Change") { state.navEditing = true }
                    WideButton(title: "End", symbol: "xmark") { state.endRoute() }
                }
            }
        } else {
            WhereTo()
        }
    }
}

/// Navigation: where to, through where, what to keep away from, how steep at most. Ends in one trace_route call,
/// the same one a spoken request ends in.
struct WhereTo: View {
    @EnvironmentObject var state: AppState
    private static let knownColors = ["#ffffff", "#4cc9ff", "#c86bff", "#3d7bff"] // as in terrain/src/summit.js

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Where to?").font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink)
                Spacer()
                // The orange navigator button: works out the possible lines to the chosen place.
                Button {
                    state.traceNav()
                } label: {
                    Image(systemName: "arrow.triangle.turn.up.right.diamond")
                        .font(.system(size: 24, weight: .medium)).foregroundStyle(Color.white)
                        .frame(width: Brand.tap, height: Brand.tap)
                        .background(Circle().fill(Brand.orange))
                        .contentShape(Circle())
                }
                .buttonStyle(.plain)
                .disabled(state.navTo.isEmpty)
                .opacity(state.navTo.isEmpty ? 0.45 : 1)
                .accessibilityLabel("Show possible lines")
            }
            place("To", $state.navTo, none: "Choose a place", skip: [])
            place("Through", $state.navVia, none: "No stop on the way", skip: [state.navTo])
            place("Keep away", $state.navAvoid, none: "From nothing", skip: [state.navTo, state.navVia])
            HStack(spacing: 6) {
                Cap("Steepest").frame(width: 84, alignment: .leading)
                ForEach([0, 25, 30, 35], id: \.self) { deg in
                    Button {
                        state.navMax = deg
                    } label: {
                        Text(deg == 0 ? "Any" : "\(deg)°")
                            .font(Brand.mono(14)).foregroundStyle(state.navMax == deg ? Color.white : Brand.ink2)
                            .frame(maxWidth: .infinity).frame(height: 44)
                            .background(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).fill(state.navMax == deg ? Brand.ink : Color.clear))
                            .frame(height: Brand.tap)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(deg == 0 ? "Any steepness" : "Nothing steeper than \(deg) degrees")
                }
            }
            .padding(.leading, 14).padding(.trailing, 6)
            .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Brand.hairline, lineWidth: 1))
            if state.route != nil {
                WideButton(title: "Back to the lines", symbol: "chevron.left") { state.navEditing = false }
            }
            Text("Or say it: “Find a route to the Gandegg hut through Trockener Steg, nothing steeper than 25 degrees.”")
                .font(Brand.sans(12)).foregroundStyle(Brand.ink3)
            if state.route == nil && !state.storedRoutes.isEmpty {
                Cap("Stored routes").padding(.top, 6)
                ForEach(Array(state.storedRoutes.enumerated()), id: \.offset) { index, name in
                    Button {
                        state.run(ToolCall(name: "show_route", arguments: ["route": name]))
                    } label: {
                        HStack(spacing: 10) {
                            RouteSwatch(color: Self.knownColors[index % Self.knownColors.count])
                            Text(name).font(Brand.sans(15)).foregroundStyle(Brand.ink)
                            Spacer()
                            Image(systemName: "chevron.right").font(.system(size: 13, weight: .light)).foregroundStyle(Brand.ink3)
                        }
                        .padding(.horizontal, 14).frame(height: Brand.tap)
                        .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Brand.hairline, lineWidth: 1))
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    private func place(_ name: String, _ selection: Binding<String>, none: String, skip: [String]) -> some View {
        let value = skip.contains(selection.wrappedValue) ? "" : selection.wrappedValue
        return Menu {
            Picker(name, selection: selection) {
                Text(none).tag("")
                ForEach(state.places.filter { !skip.contains($0) }, id: \.self) { Text($0).tag($0) }
            }
        } label: {
            HStack(spacing: 12) {
                Cap(name).frame(width: 84, alignment: .leading)
                Text(value.isEmpty ? none : value).font(Brand.sans(15)).foregroundStyle(value.isEmpty ? Brand.ink3 : Brand.ink)
                Spacer()
                Image(systemName: "chevron.down").font(.system(size: 13, weight: .light)).foregroundStyle(Brand.ink3)
            }
            .padding(.horizontal, 14).frame(height: Brand.tap)
            .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Brand.hairline, lineWidth: 1))
            .contentShape(Rectangle())
        }
        .accessibilityLabel("\(name): \(value.isEmpty ? none : value)")
    }
}

/// The traced lines as numbered round buttons on the map's left edge, so the map stays in view. A tap brings that
/// line's card up from the bottom (LineCard); the full list is still under Routes.
struct LineButtons: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        if let options = state.route?.options {
            VStack(spacing: 10) {
                ForEach(Array(options.enumerated()), id: \.offset) { index, option in
                    Button {
                        state.tapLine(index)
                    } label: {
                        Text(String(index + 1))
                            .font(Brand.mono(20)).foregroundStyle(Brand.ink)
                            .frame(width: Brand.tap, height: Brand.tap)
                            .background(Circle().fill(Color(css: option.color)))
                            .overlay(Circle().stroke(Brand.ink.opacity(0.8), lineWidth: 1.5))
                            .overlay(Circle().stroke(Brand.orange, lineWidth: 3).padding(-4).opacity(option.selected ? 1 : 0))
                            .shadow(color: .black.opacity(0.25), radius: 7, y: 4)
                            .contentShape(Circle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Line \(index + 1), \(option.label)\(option.selected ? ", selected" : "")")
                }
            }
            .padding(.leading, 2)
        }
    }
}

/// One traced line's card: what it is, its numbers, the warning line, and Go / Change / End.
struct LineCard: View {
    @EnvironmentObject var state: AppState
    let number: Int
    let option: RouteOption
    let going: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .center, spacing: 12) {
                Text(String(number))
                    .font(Brand.mono(18)).foregroundStyle(Brand.ink)
                    .frame(width: 40, height: 40)
                    .background(Circle().fill(Color(css: option.color)))
                    .overlay(Circle().stroke(Brand.ink.opacity(0.8), lineWidth: 1.5))
                VStack(alignment: .leading, spacing: 2) {
                    Text(option.label).font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink)
                    Text(option.why).font(Brand.sans(12.5)).foregroundStyle(Brand.ink3)
                }
                Spacer(minLength: 0)
                Button {
                    state.lineCard = false
                } label: {
                    Image(systemName: "xmark").font(.system(size: 17, weight: .light)).foregroundStyle(Brand.ink2)
                        .frame(width: Brand.tap, height: Brand.tap).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Close")
            }
            .padding(.top, -6).padding(.trailing, -8)
            HStack(spacing: 0) {
                stat(String(format: "%.1f km", option.length_m / 1000), "Distance")
                Spacer(minLength: 8)
                stat("\(thin(option.ascent_m)) m", "Climb")
                Spacer(minLength: 8)
                stat(String(format: "%.0f h", max(1, option.hours.rounded())), "Time")
                Spacer(minLength: 8)
                stat("\(Int(option.max_slope_deg))°", "Steepest")
            }
            // The warning line keeps its row when it has nothing to say, so the card is one height for every line.
            Text(warning ?? " ")
                .font(Brand.sans(11.5)).foregroundStyle(Brand.warnInk)
                .lineLimit(1)
                .accessibilityHidden(warning == nil)
            Text("Possible line, worked out from steepness only. It does not know about snow, ice, crevasses or closures. Check it yourself.")
                .font(Brand.sans(11.5)).foregroundStyle(Brand.ink3)
                .lineLimit(3, reservesSpace: true)
            HStack(spacing: 8) {
                if !going {
                    WideButton(title: "Go", symbol: "arrow.triangle.turn.up.right.diamond", primary: true) {
                        state.lineCard = false
                        state.startRoute()
                    }
                }
                WideButton(title: "Change") {
                    state.lineCard = false
                    state.navEditing = true
                    state.tab = .routes
                    state.detent = .full
                }
                WideButton(title: "End", symbol: "xmark") {
                    state.lineCard = false
                    state.endRoute()
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glass(.strong, in: RoundedRectangle(cornerRadius: Brand.radiusL, style: .continuous))
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Line \(number)")
    }

    private var warning: String? {
        guard let zone = option.bulletin_zone_m, zone >= 50 else { return nil }
        return "▲ \(thin((zone / 50).rounded() * 50)) m on slopes the bulletin names"
    }

    private func stat(_ value: String, _ name: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value).font(Brand.mono(15)).foregroundStyle(Brand.ink)
            Text(name.uppercased()).font(Brand.sans(9, .medium)).tracking(0.8).foregroundStyle(Brand.ink3)
        }
    }
}

/// A short piece of a route line in its colour.
struct RouteSwatch: View {
    let color: String
    var body: some View {
        Capsule().fill(Color(css: color)).frame(width: 22, height: 6)
            .overlay(Capsule().stroke(Brand.ink.opacity(0.55), lineWidth: 0.75))
    }
}

struct WideButton: View {
    let title: String
    var symbol: String?
    var primary = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 8) {
                if let symbol { Image(systemName: symbol).font(.system(size: 15, weight: .light)) }
                Text(title).font(Brand.sans(15, .medium))
            }
            .foregroundStyle(primary ? Brand.orangeInk : Brand.ink)
            .frame(maxWidth: .infinity).frame(height: Brand.tap)
            .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(primary ? Brand.orange : Brand.ink.opacity(0.22), lineWidth: 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

struct RouteCard: View {
    let number: Int
    let option: RouteOption

    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            Text(String(number))
                .font(Brand.sans(20, .semibold)).foregroundStyle(Brand.ink)
                .frame(width: 40, height: 40)
                .background(Circle().fill(Color(css: option.color)))
                .overlay(Circle().stroke(Brand.ink.opacity(0.8), lineWidth: 1.5))
            VStack(alignment: .leading, spacing: 6) {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text(option.label).font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink)
                    Text(option.why).font(Brand.sans(12)).foregroundStyle(Brand.ink3)
                }
                HStack(spacing: 14) {
                    stat(String(format: "%.1f km", option.length_m / 1000), "Distance")
                    stat("\(thin(option.ascent_m)) m", "Climb")
                    stat(String(format: "%.0f h", max(1, option.hours.rounded())), "Time")
                    stat("\(Int(option.max_slope_deg))°", "Steepest")
                }
                if let zone = option.bulletin_zone_m, zone >= 50 {
                    Text("▲ \(thin((zone / 50).rounded() * 50)) m on slopes the bulletin names")
                        .font(Brand.sans(11.5)).foregroundStyle(Brand.warnInk)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).fill(option.selected ? Brand.orangeSoft : Color.clear))
        .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(option.selected ? Brand.orange : Brand.hairline, lineWidth: 1))
        .contentShape(Rectangle())
        .accessibilityLabel("Line \(number), \(option.label)\(option.selected ? ", selected" : "")")
    }

    private func stat(_ value: String, _ name: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value).font(Brand.mono(15)).foregroundStyle(Brand.ink)
            Text(name.uppercased()).font(Brand.sans(9, .medium)).tracking(0.8).foregroundStyle(Brand.ink3)
        }
    }
}

struct KnownRoute: View {
    let route: RoutePayload

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            row("Difficulty", route.difficulty)
            row("Time", route.time)
            row("Length", route.length_km.map { String(format: "%.1f km", $0) })
            row("Climb", route.ascent_m.map { "\(thin($0)) m" })
            if let needs = route.requires, !needs.isEmpty { row("Needs", needs.joined(separator: ", ")) }
            if let dangers = route.dangers, !dangers.isEmpty {
                NoteLine(text: "Possible dangers: \(dangers.joined(separator: ", ")). Check conditions yourself.")
            }
        }
    }

    @ViewBuilder
    private func row(_ name: String, _ value: String?) -> some View {
        if let value {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Cap(name).frame(width: 84, alignment: .leading)
                Text(value).font(Brand.sans(15)).foregroundStyle(Brand.ink)
            }
        }
    }
}

// MARK: - layers

struct LayersPane: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        VStack(spacing: 10) {
            HStack(spacing: 8) {
                base("Aerial photo", on: !state.layers.topo) { state.setLayer("satellite", true) }
                base("Topo map", on: state.layers.topo) { state.setLayer("topo", true) }
            }
            layer("Slope angle", "30° · 35° · 40° · 45°+", "triangle", state.layers.slope) { state.setLayer("slope", !state.layers.slope) }
            layer("Avalanche bulletin", "Slopes the SLF bulletin names", "snowflake", state.layers.avalanche) { state.setLayer("avalanche", !state.layers.avalanche) }
            layer("Trails and ski tours", "Marked trails, mountain trails, ski routes", "figure.hiking", state.layers.routes) { state.setLayer("routes", !state.layers.routes) }
        }
    }

    private func base(_ name: String, on: Bool, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(name).font(Brand.sans(15, on ? .medium : .regular))
                .foregroundStyle(on ? Brand.orangeInk : Brand.ink2)
                .frame(maxWidth: .infinity).frame(height: Brand.tap)
                .background(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).fill(on ? Brand.orangeSoft : Color.clear))
                .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(on ? Brand.orange : Brand.hairline, lineWidth: 1))
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func layer(_ name: String, _ note: String, _ symbol: String, _ on: Bool, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 14) {
                Image(systemName: symbol).font(.system(size: 20, weight: .light)).foregroundStyle(on ? Brand.orange : Brand.ink).frame(width: 28)
                VStack(alignment: .leading, spacing: 2) {
                    Text(name).font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink)
                    Text(note).font(Brand.sans(12)).foregroundStyle(Brand.ink3)
                }
                Spacer(minLength: 0)
                Capsule()
                    .stroke(on ? Brand.orange : Brand.ink.opacity(0.22), lineWidth: 1)
                    .frame(width: 44, height: 24)
                    .overlay(Circle().fill(on ? Brand.orange : Brand.ink3).frame(width: 18, height: 18).offset(x: on ? 10 : -10))
            }
            .padding(.horizontal, 14)
            .frame(minHeight: 64)
            .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Brand.hairline, lineWidth: 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel("\(name), \(on ? "on" : "off")")
    }
}

/// The bulletin text arrives with a few HTML line breaks and tags; show it as plain paragraphs.
func plainText(_ html: String) -> String {
    html.replacingOccurrences(of: "<br\\s*/?>", with: "\n", options: [.regularExpression, .caseInsensitive])
        .replacingOccurrences(of: "<[^>]+>", with: "", options: .regularExpression)
        .replacingOccurrences(of: "[ \\t]*\n[ \\t]*", with: "\n", options: .regularExpression)
        .trimmingCharacters(in: .whitespacesAndNewlines)
}
