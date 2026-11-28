import SwiftUI

struct BulletinSheet: View {
    @Environment(\.dismiss) private var dismiss
    let bulletin: AvalancheBulletin?
    let here: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    if let bulletin {
                        HStack(spacing: 12) {
                            Text(bulletin.level.map(String.init) ?? "–")
                                .font(.system(.largeTitle, design: .monospaced, weight: .semibold))
                                .foregroundStyle(bulletin.level == 5 ? .white : SummitStyle.ink)
                                .frame(width: 60, height: 60)
                                .background(Self.levelColor(bulletin.level), in: RoundedRectangle(cornerRadius: 16))
                            VStack(alignment: .leading, spacing: 3) {
                                Text(bulletin.levelName).font(.title2.weight(.semibold))
                                Text(bulletin.issueLine).font(.footnote.monospaced()).foregroundStyle(SummitStyle.muted)
                            }
                        }
                        if bulletin.expired {
                            Label("Bulletin expired", systemImage: "clock.badge.exclamationmark")
                                .font(.headline).foregroundStyle(SummitStyle.amber)
                        }
                        Text(bulletin.validityLine).font(.subheadline).foregroundStyle(SummitStyle.muted)
                        if let here = AppCopy.approved(here) {
                            Text(here)
                                .font(.body)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .padding(16)
                                .instrumentPanel(radius: 16)
                                .accessibilityIdentifier("bulletinHere")
                        }
                        ForEach(Array(bulletin.avalancheProblems.enumerated()), id: \.offset) { _, problem in
                            VStack(alignment: .leading, spacing: 8) {
                                Text(problem.problemType.replacingOccurrences(of: "_", with: " ").capitalized)
                                    .font(.headline)
                                if let elevation = problem.elevation?.lowerBound {
                                    Label("Above \(elevation) m", systemImage: "mountain.2")
                                }
                                if let aspects = problem.aspects, !aspects.isEmpty {
                                    Label(aspects.joined(separator: ", "), systemImage: "safari")
                                }
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(16)
                            .instrumentPanel(radius: 16)
                        }
                        Text("Source · WSL Institute for Snow and Avalanche Research SLF")
                            .font(.footnote)
                            .foregroundStyle(SummitStyle.muted)
                    } else {
                        Text("No Zermatt bulletin is available in this build.")
                            .foregroundStyle(SummitStyle.muted)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .background(SummitStyle.ink.ignoresSafeArea())
            .navigationTitle("Zermatt avalanche bulletin")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .topBarTrailing) { Button("Done") { dismiss() }.tint(SummitStyle.ice) } }
        }
    }

    static func levelColor(_ level: Int?) -> Color {
        switch level {
        case 1: Color(red: 0.80, green: 1, blue: 0.40)
        case 2: Color(red: 1, green: 1, blue: 0)
        case 3: Color(red: 1, green: 0.60, blue: 0)
        case 4: Color(red: 1, green: 0, blue: 0)
        case 5: Color(red: 0.63, green: 0, blue: 0)
        default: SummitStyle.muted
        }
    }
}

struct LayersSheet: View {
    @Environment(\.dismiss) private var dismiss
    let model: SummitModel

    var body: some View {
        NavigationStack {
            List {
                Section("Base map") {
                    row("Satellite", icon: "globe.europe.africa", id: "satellite")
                    row("Topographic", icon: "map", id: "topo")
                }
                Section("Overlays") {
                    toggle("Slope angle", icon: "triangle.lefthalf.filled", id: "slope")
                    toggle("Avalanche bulletin", icon: "exclamationmark.triangle", id: "avalanche")
                    toggle("Hiking and ski routes", icon: "point.topleft.down.to.point.bottomright.curvepath", id: "routes")
                }
                Section {
                    Toggle(isOn: Binding(get: { model.isDemo }, set: { model.setDemo($0) })) {
                        Label("Demo position", systemImage: "mappin.and.ellipse")
                    }
                    .accessibilityIdentifier("demoPosition")
                    Toggle(isOn: Binding(get: { model.usesSamplePhoto }, set: { model.setSamplePhoto($0) })) {
                        Label("Sample camera photo", systemImage: "photo")
                    }
                    .accessibilityIdentifier("samplePhoto")
                    LabeledContent("Engine", value: EngineSelection.current.summary)
                        .accessibilityIdentifier("engineSummary")
                } header: {
                    Text("Demo")
                } footer: {
                    Text("Demo position puts you at Schwarzsee on the Zermatt map instead of using GPS; rescue drafts are marked DEMO and calls are off. The sample photo is the bundled glacier picture.")
                }
            }
            .navigationTitle("Map layers")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .topBarTrailing) { Button("Done") { dismiss() }.tint(SummitStyle.ice) } }
        }
        .presentationDetents([.medium, .large])
    }

    private func row(_ name: String, icon: String, id: String) -> some View {
        Button {
            Task { await model.setLayer(id, visible: true) }
        } label: {
            HStack {
                Label(name, systemImage: icon).foregroundStyle(.primary)
                Spacer()
                if model.layers.contains(id) {
                    Image(systemName: "checkmark").foregroundStyle(SummitStyle.ice)
                }
            }
        }
    }

    private func toggle(_ name: String, icon: String, id: String) -> some View {
        Toggle(isOn: Binding(
            get: { model.layers.contains(id) },
            set: { visible in Task { await model.setLayer(id, visible: visible) } }
        )) {
            Label(name, systemImage: icon)
        }
    }
}
