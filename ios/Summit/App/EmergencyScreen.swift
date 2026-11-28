import MessageUI
import SwiftUI

/// CONTRACT section 4. The model fills only what the user said; every field can be corrected on screen.
struct RescueReport: Identifiable, Equatable {
    let id = UUID()
    let created_at = ISO8601DateFormatter().string(from: .now)
    var incident_type: String
    var casualties: Int?
    var group_size: Int?
    var injury: String?
    var conscious: Bool?
    var breathing: Bool?
    let transcript: String

    static let incidents = ["fall", "avalanche", "injury", "illness", "lost", "stuck", "weather", "other"]
    static let injuries = ["head", "back_or_neck", "arm", "leg", "chest", "bleeding", "hypothermia", "buried",
                           "altitude_sickness", "other"]

    init(arguments: [String: JSONValue], transcript: String) {
        let incident = arguments["incident_type"]?.string ?? "other"
        incident_type = Self.incidents.contains(incident) ? incident : "other"
        casualties = arguments["casualties"]?.int
        group_size = arguments["group_size"]?.int
        injury = arguments["injury"]?.string.flatMap { Self.injuries.contains($0) ? $0 : nil }
        conscious = arguments["conscious"]?.bool
        breathing = arguments["breathing"]?.bool
        self.transcript = transcript
    }

    static func incidentName(_ id: String) -> String {
        switch id {
        case "other": "Not specified"
        case "weather": "Caught by weather"
        default: id.capitalized
        }
    }

    static func injuryName(_ id: String) -> String {
        switch id {
        case "back_or_neck": "Back or neck"
        case "altitude_sickness": "Altitude sickness"
        default: id.capitalized
        }
    }

    var incidentLabel: String { Self.incidentName(incident_type) }
    var injuryLabel: String? { injury.map(Self.injuryName) }
    var peopleLine: String? {
        switch (group_size, casualties) {
        case let (group?, hurt?): "\(group), \(hurt) hurt"
        case let (nil, hurt?): "\(hurt) hurt"
        case let (group?, nil): "\(group)"
        default: nil
        }
    }

    var facts: [(String, String?)] {
        [
            ("Incident", incidentLabel),
            ("People hurt", casualties.map(String.init)),
            ("Group size", group_size.map(String.init)),
            ("Injury", injuryLabel),
            ("Conscious", conscious.map { $0 ? "Yes" : "No" }),
            ("Breathing", breathing.map { $0 ? "Yes" : "No" })
        ]
    }

    func draft(position: PositionFix?) -> String {
        var lines = [position?.isDemo == true ? "DEMO · SUMMIT rescue draft" : "Emergency · SUMMIT rescue report"]
        for (key, value) in facts {
            if let value { lines.append("\(key): \(value)") }
        }
        if let position {
            lines.append(String(format: "GPS: %.5f N, %.5f E", position.lat, position.lon))
            if let grid = position.lv95 { lines.append("LV95: E \(Spoken.grid(grid[0])), N \(Spoken.grid(grid[1]))") }
            if let elevation = position.elevation { lines.append("Elevation: \(Int(elevation.rounded())) m") }
            if let accuracy = position.accuracy { lines.append("GPS accuracy: ±\(Int(accuracy.rounded())) m") }
            if let near = Place.nearest(to: position) { lines.append("Near: \(near.place.name)") }
        } else {
            lines.append("GPS fix unavailable")
        }
        lines.append("Created: \(created_at)")
        if let original = AppCopy.approved(transcript) { lines.append("Reported: \(original)") }
        return lines.joined(separator: "\n")
    }
}

struct EmergencyScreen: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL
    @State private var report: RescueReport
    @State private var draft: SMSDraft?
    @State private var preview: SMSDraft?
    @State private var copied = false
    @State private var savedAt: Date?
    @State private var saveFailed = false
    let model: SummitModel
    private let pack = EmergencyPack.bundled

    init(report: RescueReport, model: SummitModel) {
        _report = State(initialValue: report)
        self.model = model
    }

    private var callScript: CallScript? {
        pack.map { CallScript(template: $0.rescue_call_script.template, report: report, position: model.position,
                              nearest: model.position.flatMap(Place.nearest)?.place.name) }
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    HStack(alignment: .top, spacing: 12) {
                        Image(systemName: "cross.case")
                            .font(.system(size: 30, weight: .medium))
                            .foregroundStyle(SummitStyle.red)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 5) {
                            Text("Rescue report").font(.largeTitle.weight(.semibold))
                            Text("Read out your location and incident details.")
                                .font(.subheadline).foregroundStyle(SummitStyle.muted)
                        }
                    }
                    TimelineView(.periodic(from: .now, by: 5)) { _ in coordinates }
                    facts
                    actions
                    numbers
                    TimelineView(.periodic(from: .now, by: 5)) { _ in whatToSay }
                    guidance
                    footer
                }
                .padding(16)
                .padding(.bottom, 12)
            }
            .background(Color(red: 0.09, green: 0.035, blue: 0.04).ignoresSafeArea())
            .foregroundStyle(.white)
            .navigationTitle("Emergency")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("Done") {
                        model.stopSpeaking()
                        dismiss()
                    }
                    .tint(.white)
                }
            }
        }
        .preferredColorScheme(.dark)
        .onAppear(perform: save)
        .onChange(of: report) { _, _ in save() }
        .onChange(of: model.position) { _, _ in
            if savedAt.map({ Date.now.timeIntervalSince($0) > 30 }) ?? true { save() }
        }
        .sheet(item: $draft) { SMSComposer(draft: $0) { draft = nil } }
        .sheet(item: $preview, onDismiss: { copied = false }) { item in
            NavigationStack {
                ScrollView {
                    VStack(alignment: .leading, spacing: 16) {
                        Text("To 112").font(.headline)
                        Text(item.body).font(.body.monospaced()).textSelection(.enabled)
                        if !model.isDemo {
                            Button(copied ? "Copied" : "Copy draft") {
                                UIPasteboard.general.string = item.body
                                copied = true
                            }
                            .buttonStyle(.borderedProminent)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(20)
                }
                .navigationTitle("SMS draft")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .topBarTrailing) { Button("Done") { preview = nil } } }
            }
        }
    }

    private var coordinates: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Label("Location", systemImage: "location.viewfinder").font(.headline)
                Spacer()
                if model.isDemo {
                    Text("DEMO POSITION")
                        .font(.system(.caption2, design: .monospaced, weight: .semibold))
                        .foregroundStyle(SummitStyle.amber)
                }
            }
            if let position = model.position {
                if let grid = position.lv95 {
                    Text("Swiss grid · LV95").font(.caption).foregroundStyle(SummitStyle.muted)
                    Text("E \(Self.gridNumber(grid[0]))\nN \(Self.gridNumber(grid[1]))")
                        .font(.system(.title2, design: .monospaced, weight: .semibold))
                        .accessibilityIdentifier("swissGrid")
                }
                Text(String(format: "GPS  %.5f°, %.5f°", position.lat, position.lon))
                    .font(.system(.subheadline, design: .monospaced))
                let near = Place.nearest(to: position).map { "near \($0.place.name)" }
                let measurements = [position.elevation.map { "\(Int($0.rounded())) m elevation" },
                                    position.accuracy.map { "±\(Int($0.rounded())) m GPS" }, near].compactMap { $0 }
                if !measurements.isEmpty {
                    Text(measurements.joined(separator: " · ")).font(.footnote).foregroundStyle(SummitStyle.muted)
                }
            } else {
                Text(model.location.denied ? "Location access is off. You can still use the incident details." : "Waiting for a GPS fix…")
                    .font(.subheadline).foregroundStyle(SummitStyle.muted)
            }
        }
        .textSelection(.enabled)
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .instrumentPanel()
    }

    private var facts: some View {
        VStack(alignment: .leading, spacing: 2) {
            field("Incident", value: report.incidentLabel, id: "incidentField") {
                Picker("Incident", selection: $report.incident_type) {
                    ForEach(RescueReport.incidents, id: \.self) { Text(RescueReport.incidentName($0)).tag($0) }
                }
            }
            field("People hurt", value: report.casualties.map(String.init), id: "casualtiesField") {
                Picker("People hurt", selection: $report.casualties) {
                    Text("Not stated").tag(Int?.none)
                    ForEach(0...6, id: \.self) { Text("\($0)").tag(Int?.some($0)) }
                }
            }
            field("Group size", value: report.group_size.map(String.init), id: "groupField") {
                Picker("Group size", selection: $report.group_size) {
                    Text("Not stated").tag(Int?.none)
                    ForEach(1...12, id: \.self) { Text("\($0)").tag(Int?.some($0)) }
                }
            }
            field("Injury", value: report.injuryLabel, id: "injuryField") {
                Picker("Injury", selection: $report.injury) {
                    Text("Not stated").tag(String?.none)
                    ForEach(RescueReport.injuries, id: \.self) { Text(RescueReport.injuryName($0)).tag(String?.some($0)) }
                }
            }
            field("Conscious", value: report.conscious.map { $0 ? "Yes" : "No" }, id: "consciousField") {
                yesNo("Conscious", $report.conscious)
            }
            field("Breathing", value: report.breathing.map { $0 ? "Yes" : "No" }, id: "breathingField") {
                yesNo("Breathing", $report.breathing)
            }
            Text("Tap a line to correct it.")
                .font(.caption).foregroundStyle(SummitStyle.muted)
                .padding(.top, 6)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
        .instrumentPanel()
    }

    private var actions: some View {
        VStack(alignment: .leading, spacing: 10) {
            Button {
                let item = SMSDraft(body: report.draft(position: model.position))
                if !model.isDemo && MFMessageComposeViewController.canSendText() { draft = item }
                else { preview = item }
            } label: {
                Label("Prepare SMS to 112", systemImage: "message")
                    .font(.headline)
                    .frame(maxWidth: .infinity, minHeight: 54)
            }
            .buttonStyle(.plain)
            .foregroundStyle(.white)
            .background(Color(red: 0.64, green: 0.13, blue: 0.12), in: RoundedRectangle(cornerRadius: 16))
            Button {
                if let callScript { model.readAloud(callScript.spoken, slow: true) }
            } label: {
                Label("Read aloud", systemImage: "speaker.wave.2")
                    .frame(maxWidth: .infinity, minHeight: 48)
            }
            .buttonStyle(.plain)
            .instrumentPanel(radius: 16)
            .disabled(callScript == nil)
            Text(model.isDemo ? "Demo draft · outgoing messages and calls are disabled."
                 : "Draft for review. Rega says a call is better than an SMS, which can fail to arrive.")
                .font(.footnote).foregroundStyle(SummitStyle.muted)
        }
    }

    private var numbers: some View {
        HStack(spacing: 8) {
            number("1414", "Rega")
            number("112", "Emergency")
            number("144", "Ambulance")
        }
    }

    private func number(_ digits: String, _ name: String) -> some View {
        Button {
            if let url = URL(string: "tel:\(digits)") { openURL(url) }
        } label: {
            VStack(spacing: 2) {
                Text(digits).font(.system(.title3, design: .monospaced, weight: .semibold))
                Text(name).font(.caption2).foregroundStyle(SummitStyle.muted)
            }
            .frame(maxWidth: .infinity, minHeight: 58)
            .instrumentPanel(radius: 16)
        }
        .buttonStyle(.plain)
        .disabled(model.isDemo)
        .accessibilityLabel(model.isDemo ? "\(name) \(digits), calls are off in the demo" : "Call \(name), \(digits)")
    }

    @ViewBuilder private var whatToSay: some View {
        if let callScript, !callScript.shown.isEmpty {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Label("What to say", systemImage: "phone.bubble").font(.headline)
                    Spacer()
                    Button { model.readAloud(callScript.spoken, slow: true) } label: {
                        Image(systemName: "speaker.wave.2").frame(width: 44, height: 44)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Read the call script aloud")
                }
                Text(callScript.shown)
                    .font(.callout)
                    .textSelection(.enabled)
                    .accessibilityIdentifier("callScript")
                Text("Rega's call checklist, filled in on this phone. Numbers are read digit by digit.")
                    .font(.caption).foregroundStyle(SummitStyle.muted)
            }
            .padding(16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .instrumentPanel()
        }
    }

    @ViewBuilder private var guidance: some View {
        if let pack {
            VStack(alignment: .leading, spacing: 10) {
                Text("While you wait").font(.headline)
                ForEach(pack.cards(for: report.incident_type), id: \.id) { card($0) }
                Text("If the call does not go through").font(.headline).padding(.top, 6)
                ForEach(pack.cardsWhenCallFails, id: \.id) { card($0) }
            }
        }
    }

    private func card(_ entry: LocalContent.Entry) -> some View {
        DisclosureGroup {
            VStack(alignment: .leading, spacing: 6) {
                ForEach(Array((entry.steps ?? []).compactMap(AppCopy.approved).enumerated()), id: \.offset) { index, step in
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text("\(index + 1)").font(.caption.monospaced()).foregroundStyle(SummitStyle.muted)
                        Text(step).font(.footnote)
                    }
                }
                if let source = entry.sources?.first?.url?.host() {
                    Text(source).font(.caption2).foregroundStyle(SummitStyle.ice)
                }
            }
            .padding(.top, 6)
        } label: {
            VStack(alignment: .leading, spacing: 3) {
                Text(AppCopy.approved(entry.title) ?? "Guidance").font(.subheadline.weight(.semibold))
                if let summary = AppCopy.approved(entry.spoken_summary) {
                    Text(summary).font(.footnote).foregroundStyle(SummitStyle.muted)
                        .multilineTextAlignment(.leading)
                }
            }
        }
        .tint(.white)
        .padding(14)
        .instrumentPanel(radius: 16)
    }

    private var footer: some View {
        VStack(alignment: .leading, spacing: 6) {
            if let savedAt {
                Label("Saved on this iPhone at \(Spoken.clock(savedAt)). It stays here for when you have signal.",
                      systemImage: "internaldrive")
                    .font(.footnote).foregroundStyle(SummitStyle.muted)
                    .accessibilityIdentifier("reportSaved")
            } else if saveFailed {
                Label("The report could not be saved on this iPhone.", systemImage: "exclamationmark.triangle")
                    .font(.footnote).foregroundStyle(SummitStyle.amber)
            }
            if let disclaimer = pack.flatMap({ AppCopy.approved($0.disclaimer) }) {
                Text(disclaimer).font(.caption).foregroundStyle(SummitStyle.muted)
            }
        }
    }

    private func field<Choices: View>(_ label: String, value: String?, id: String,
                                      @ViewBuilder choices: () -> Choices) -> some View {
        Menu {
            choices()
        } label: {
            HStack(alignment: .firstTextBaseline) {
                Text(label).foregroundStyle(SummitStyle.muted)
                Spacer()
                Text(value ?? "Not stated")
                    .foregroundStyle(value == nil ? SummitStyle.muted : .white)
                    .multilineTextAlignment(.trailing)
                Image(systemName: "chevron.up.chevron.down")
                    .font(.caption2)
                    .foregroundStyle(SummitStyle.muted)
            }
            .font(.subheadline)
            .frame(minHeight: 40)
            .contentShape(Rectangle())
        }
        .accessibilityIdentifier(id)
        .accessibilityLabel(label)
        .accessibilityValue(value ?? "Not stated")
    }

    private func yesNo(_ title: String, _ selection: Binding<Bool?>) -> some View {
        Picker(title, selection: selection) {
            Text("Not stated").tag(Bool?.none)
            Text("Yes").tag(Bool?.some(true))
            Text("No").tag(Bool?.some(false))
        }
    }

    private func save() {
        do {
            savedAt = try RescueRecord(report, position: model.position).save()
            saveFailed = false
        } catch {
            saveFailed = true
        }
    }

    private static func gridNumber(_ value: Int) -> String {
        "\(value / 1_000_000)\u{202F}\(String(format: "%03d", value / 1_000 % 1_000))\u{202F}\(String(format: "%03d", value % 1_000))"
    }
}

private struct SMSDraft: Identifiable {
    let id = UUID()
    let body: String
}

private struct SMSComposer: UIViewControllerRepresentable {
    let draft: SMSDraft
    let finish: () -> Void

    func makeCoordinator() -> Coordinator { Coordinator(finish: finish) }

    func makeUIViewController(context: Context) -> MFMessageComposeViewController {
        let view = MFMessageComposeViewController()
        view.recipients = ["112"]
        view.body = draft.body
        view.messageComposeDelegate = context.coordinator
        return view
    }

    func updateUIViewController(_ uiViewController: MFMessageComposeViewController, context: Context) {}

    final class Coordinator: NSObject, MFMessageComposeViewControllerDelegate {
        let finish: () -> Void
        init(finish: @escaping () -> Void) { self.finish = finish }

        func messageComposeViewController(_ controller: MFMessageComposeViewController, didFinishWith result: MessageComposeResult) {
            finish()
        }
    }
}
