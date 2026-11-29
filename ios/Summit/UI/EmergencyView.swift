// Emergency report: its own full-screen, high-contrast red state. Everything on it is stored on the phone and
// nothing is sent by itself. Facts nobody said are shown as "Not stated", never guessed.

import SwiftUI
import UIKit

struct EmergencyView: View {
    let payload: EmergencyPayload
    @EnvironmentObject var state: AppState
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL

    init(payload: EmergencyPayload) {
        self.payload = payload
    }

    // 144 is the main rescue number in canton Valais (Zermatt); 1414 is Rega; 112 works on any network.
    private let numbers = [("144", "Rescue, Valais"), ("1414", "Rega air rescue"), ("112", "Any network")]

    var body: some View {
        let r = payload.report
        VStack(spacing: 0) {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Cap("Emergency report · ready", color: .white)
                    Spacer()
                    Button { state.speaker.stop(); dismiss() } label: {
                        Text("Close").font(Brand.sans(14, .medium)).foregroundStyle(.white)
                            .padding(.horizontal, 18).frame(height: Brand.tap)
                            .background(Capsule().fill(Color.black.opacity(0.28)))
                    }
                    .buttonStyle(.plain)
                }
                Text(title).font(Brand.sans(32, .light)).foregroundStyle(.white)
                Text("Call and read this out. Nothing is sent by itself.").font(Brand.sans(14)).foregroundStyle(.white)
            }
            .padding(16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Brand.sos.ignoresSafeArea(edges: .top))

            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    VStack(alignment: .leading, spacing: 5) {
                        Cap("Your position · Swiss grid LV95", color: Color(hex: 0xFF9D95))
                        Text(payload.positionSource == "none" ? "Position unknown" : grid)
                            .font(Brand.mono(24)).foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.7)
                        if payload.positionSource != "none" {
                            Text(String(format: "%.5f° N  %.5f° E", r.lat, r.lon) + (r.elevation_m.map { " · \(thin($0)) m" } ?? ""))
                                .font(Brand.mono(13)).foregroundStyle(Color(hex: 0xF3D6D2))
                        }
                        Text((payload.near.map { "Near \($0) · " } ?? "") + source).font(Brand.sans(13)).foregroundStyle(Color(hex: 0xF3D6D2))
                    }
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Brand.sosLine, lineWidth: 1))

                    HStack(spacing: 8) {
                        fact("People hurt", r.casualties.map { String($0) } ?? "Not stated")
                        fact("Group size", r.group_size.map { String($0) } ?? "Not stated")
                    }
                    HStack(spacing: 8) {
                        fact("Conscious", yesNo(r.conscious))
                        fact("Breathing", yesNo(r.breathing))
                    }
                    EmergencySMSPanel(payload: payload, online: state.online)
                        .padding(.top, 4)
                    if let said = r.transcript, !said.isEmpty {
                        Text("You said: “\(said)”").font(Brand.sans(13)).foregroundStyle(Color(hex: 0xF3D6D2)).padding(.top, 4)
                    }
                }
                .padding(16)
            }

            ScreenTalkButton(hint: "Tap and say “call rescue”, “read the report” or “close”.")
                .padding(.horizontal, 16)
                .padding(.bottom, 4)
                .frame(maxWidth: .infinity, alignment: .leading)

            VStack(spacing: 8) {
                HStack(spacing: 8) {
                    ForEach(numbers.indices, id: \.self) { i in
                        Button {
                            if let url = URL(string: "tel:\(numbers[i].0)") { openURL(url) }
                        } label: {
                            VStack(spacing: 2) {
                                Text(numbers[i].0).font(Brand.mono(23))
                                Text(numbers[i].1).font(Brand.sans(11))
                            }
                            .foregroundStyle(.white)
                            .frame(maxWidth: .infinity).frame(height: 68)
                            .background(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).fill(Brand.sos))
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("Call \(numbers[i].0), \(numbers[i].1)")
                    }
                }
                Button { state.speaking = true; state.speaker.say(payload.readout) } label: {
                    Label("Read the report aloud", systemImage: "speaker.wave.2")
                        .font(Brand.sans(16, .medium)).foregroundStyle(Color(hex: 0x1A0605))
                        .frame(maxWidth: .infinity).frame(height: Brand.tap)
                        .background(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).fill(Color.white))
                }
                .buttonStyle(.plain)
                Button {
                    let body = payload.readout.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? ""
                    if let url = URL(string: "sms:?&body=\(body)") { openURL(url) }
                } label: {
                    Label("Text message draft", systemImage: "message")
                        .font(Brand.sans(16, .medium)).foregroundStyle(.white)
                        .frame(maxWidth: .infinity).frame(height: Brand.tap)
                        .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Color(hex: 0xA8433B), lineWidth: 1))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
            .padding(16)
        }
        .background(Brand.sosBackground.ignoresSafeArea())
        .preferredColorScheme(.dark)
        // The scripted stand-in says so here too (review F2).
        .overlay(alignment: .bottom) {
            if state.isScripted {
                Text("Scripted demo · no on-device models")
                    .font(Brand.sans(12, .medium)).foregroundStyle(.white)
                    .padding(.horizontal, 12).padding(.vertical, 6)
                    .background(Capsule().fill(Color.black.opacity(0.65)))
                    .padding(.bottom, 4)
                    .allowsHitTesting(false)
            }
        }
    }

    private var title: String {
        guard let injury = payload.injury else { return payload.incident }
        let word = ["bleeding", "hypothermia", "buried", "altitude sickness"].contains(injury) ? injury : (injury == "other" ? "injury" : "\(injury) injury")
        return "\(payload.incident) · \(word)"
    }

    private var grid: String {
        let g = payload.report.lv95
        return g.count == 2 ? "\(thin(g[0])) / \(thin(g[1]))" : "–"
    }

    private var source: String {
        if payload.positionSource == "none" { return "No GPS fix: tell the rescuers where you are" }
        if payload.positionSource == "gps" {
            return "GPS" + (payload.report.accuracy_m.map { " ±\(Int($0.rounded())) m" } ?? "")
        }
        return "Demo position, no GPS fix yet"
    }

    private func yesNo(_ value: Bool?) -> String {
        guard let value else { return "Not stated" }
        return value ? "Yes" : "No"
    }

    private func fact(_ name: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Cap(name, color: Color(hex: 0xFF9D95))
            Text(value).font(Brand.sans(17)).foregroundStyle(.white)
        }
        .padding(.horizontal, 12).padding(.vertical, 9)
        .frame(maxWidth: .infinity, alignment: .leading)
        .overlay(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).stroke(Brand.sosLine, lineWidth: 1))
    }
}
