import MessageUI
import SwiftUI

struct RescueReport: Identifiable {
    let id = UUID()
    let created_at = ISO8601DateFormatter().string(from: .now)
    let incident_type: String
    let casualties: Int?
    let group_size: Int?
    let injury: String?
    let conscious: Bool?
    let breathing: Bool?
    let transcript: String

    init(arguments: [String: JSONValue], transcript: String) {
        incident_type = arguments["incident_type"]?.string ?? "other"
        casualties = arguments["casualties"]?.int
        group_size = arguments["group_size"]?.int
        injury = arguments["injury"]?.string
        conscious = arguments["conscious"]?.bool
        breathing = arguments["breathing"]?.bool
        self.transcript = transcript
    }

    var incidentLabel: String {
        switch incident_type {
        case "other": "Not specified"
        case "fall": "Fall"
        default: (AppCopy.approved(incident_type.replacingOccurrences(of: "_", with: " ")) ?? "Not specified").capitalized
        }
    }

    var facts: [(String, String?)] {
        [
            ("Incident", incidentLabel),
            ("People hurt", casualties.map(String.init)),
            ("Group size", group_size.map(String.init)),
            ("Injury", AppCopy.approved(injury?.replacingOccurrences(of: "_", with: " ").capitalized)),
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
            lines.append(String(format: "GPS: %.5f, %.5f", position.lat, position.lon))
            if let grid = position.lv95 { lines.append("LV95: E \(grid[0]), N \(grid[1])") }
            if let elevation = position.elevation { lines.append("Elevation: \(Int(elevation.rounded())) m") }
            if let accuracy = position.accuracy { lines.append("GPS accuracy: ±\(Int(accuracy.rounded())) m") }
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
    @State private var draft: SMSDraft?
    @State private var preview: SMSDraft?
    @State private var copied = false
    let report: RescueReport
    let model: SummitModel

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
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
                        HStack(spacing: 8) {
                            Button { model.readAloud(report.draft(position: model.position)) } label: {
                                Label("Read aloud", systemImage: "speaker.wave.2")
                                    .frame(maxWidth: .infinity, minHeight: 48)
                            }
                            .buttonStyle(.plain)
                            .instrumentPanel(radius: 16)
                            if !model.isDemo {
                                Button {
                                    if let url = URL(string: "tel:112") { openURL(url) }
                                } label: {
                                    Label("Call 112", systemImage: "phone")
                                        .frame(maxWidth: .infinity, minHeight: 48)
                                }
                                .buttonStyle(.plain)
                                .instrumentPanel(radius: 16)
                            }
                        }
                        Text(model.isDemo ? "Demo draft · outgoing messages are disabled." : "Draft for review. Sending requires service and local SMS support.")
                            .font(.footnote).foregroundStyle(SummitStyle.muted)
                    }
                }
                .padding(16)
                .padding(.bottom, 12)
            }
            .background(Color(red: 0.09, green: 0.035, blue: 0.04).ignoresSafeArea())
            .foregroundStyle(.white)
            .navigationTitle("Emergency")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) { Button("Done") { dismiss() }.tint(.white) }
            }
        }
        .preferredColorScheme(.dark)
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
                let measurements = [position.elevation.map { "\(Int($0.rounded())) m elevation" },
                                    position.accuracy.map { "±\(Int($0.rounded())) m GPS" }].compactMap { $0 }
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
        .instrumentPanel()
    }

    private var facts: some View {
        VStack(alignment: .leading, spacing: 11) {
            ForEach(report.facts, id: \.0) { label, value in
                HStack(alignment: .firstTextBaseline) {
                    Text(label).foregroundStyle(SummitStyle.muted)
                    Spacer()
                    Text(value ?? "Not stated").multilineTextAlignment(.trailing)
                }
                .font(.subheadline)
            }
        }
        .padding(16)
        .instrumentPanel()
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
