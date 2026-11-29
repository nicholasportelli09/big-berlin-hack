// Screens for the two online extras (OnlineExtras.swift). Each carries a small "Powered by" label with the
// partner's name, and each says plainly what happens without signal.

import SwiftUI

/// "POWERED BY  Vonage": small, quiet, next to the feature it names. Text only, no logo artwork.
struct PoweredBy: View {
    let name: String
    var dark = false

    var body: some View {
        HStack(spacing: 4) {
            Text("POWERED BY").font(Brand.sans(8.5, .medium)).tracking(1.0)
                .foregroundStyle(dark ? Color.white.opacity(0.55) : Brand.ink3)
            Text(name).font(Brand.sans(11, .semibold))
                .foregroundStyle(dark ? Color.white.opacity(0.9) : Brand.ink)
        }
        .padding(.horizontal, 8).frame(height: 20)
        .overlay(Capsule().stroke(dark ? Color.white.opacity(0.28) : Brand.hairline, lineWidth: 1))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Powered by \(name)")
    }
}

/// A dot and one word: is there signal right now.
struct SignalDot: View {
    let online: Bool
    var dark = false

    var body: some View {
        HStack(spacing: 5) {
            Circle().fill(online ? Color(hex: 0x2FBF71) : (dark ? Color.white.opacity(0.4) : Brand.ink3)).frame(width: 6, height: 6)
            Text(online ? "Online" : "No signal").font(Brand.mono(10.5))
                .foregroundStyle(dark ? Color.white.opacity(0.75) : Brand.ink2)
        }
    }
}

// MARK: - emergency screen: text my contacts (Vonage)

struct EmergencySMSPanel: View {
    let payload: EmergencyPayload
    @ObservedObject var online: OnlineExtras
    @State private var editing = false
    private let pink = Color(hex: 0xFF9D95)
    private let soft = Color(hex: 0xF3D6D2)

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Cap("Text my contacts", color: pink)
                Spacer(minLength: 4)
                SignalDot(online: online.online, dark: true)
                PoweredBy(name: "Vonage", dark: true)
            }
            if online.contacts.isEmpty {
                Text("No contacts saved. Add a friend, family or your hut's mobile number to send your position by SMS.")
                    .font(Brand.sans(13)).foregroundStyle(soft)
            } else if online.verifiedContacts.isEmpty {
                Text("No verified number yet. Verify a contact's number with a code before the SMS goes to it.")
                    .font(Brand.sans(13)).foregroundStyle(soft)
            } else {
                Text(online.verifiedContacts.map(\.name).joined(separator: ", "))
                    .font(Brand.sans(15)).foregroundStyle(.white).lineLimit(2)
                let unchecked = online.contacts.count - online.verifiedContacts.count
                if unchecked > 0 {
                    Text(unchecked == 1 ? "1 contact is not verified and gets no SMS." : "\(unchecked) contacts are not verified and get no SMS.")
                        .font(Brand.sans(12)).foregroundStyle(soft.opacity(0.8))
                }
            }
            if let line = online.smsStatus[payload.id] {
                Text(line).font(Brand.sans(13)).foregroundStyle(soft)
            }
            HStack(spacing: 8) {
                if !online.contacts.isEmpty && online.verifiedContacts.isEmpty {
                    Button { editing = true } label: {
                        Label("Verify number", systemImage: "checkmark.shield")
                            .font(Brand.sans(15, .medium)).foregroundStyle(Color(hex: 0x1A0605))
                            .frame(maxWidth: .infinity).frame(height: 48)
                            .background(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).fill(Color.white))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Verify a contact's number before sending the SMS")
                } else if !online.contacts.isEmpty {
                    Button { online.sendEmergency(payload) } label: {
                        Label(sendTitle, systemImage: "paperplane")
                            .font(Brand.sans(15, .medium)).foregroundStyle(Color(hex: 0x1A0605))
                            .frame(maxWidth: .infinity).frame(height: 48)
                            .background(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).fill(Color.white))
                    }
                    .buttonStyle(.plain)
                    .disabled(!online.canText)
                    .opacity(online.canText ? 1 : 0.5)
                    .accessibilityLabel("Send position and report by SMS to \(online.verifiedContacts.count) verified contacts")
                }
                Button { editing = true } label: {
                    Text(online.contacts.isEmpty ? "Add contact" : "Edit")
                        .font(Brand.sans(15, .medium)).foregroundStyle(.white)
                        .padding(.horizontal, 16).frame(height: 48)
                        .frame(maxWidth: online.contacts.isEmpty ? .infinity : nil)
                        .overlay(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).stroke(Color(hex: 0xA8433B), lineWidth: 1))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
            if !online.canText {
                Text("SMS sending is off in this build. The text message draft below still works.")
                    .font(Brand.sans(12)).foregroundStyle(soft.opacity(0.8))
            } else {
                Text("Sends position, altitude and what happened. Without signal it waits on this phone and goes out by itself.")
                    .font(Brand.sans(12)).foregroundStyle(soft.opacity(0.8))
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(Brand.sosLine, lineWidth: 1))
        .sheet(isPresented: $editing) { ContactsSheet(online: online) }
    }

    private var sendTitle: String {
        guard let line = online.smsStatus[payload.id] else { return "Send by SMS" }
        return line.hasPrefix("Sent to") ? "Send again" : "Send by SMS"
    }
}

// MARK: - contacts

struct ContactsSheet: View {
    @ObservedObject var online: OnlineExtras
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var number = ""
    @State private var problem: String?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    if online.contacts.isEmpty {
                        Text("No contacts yet.").font(Brand.sans(15)).foregroundStyle(.secondary)
                    }
                    ForEach(online.contacts) { c in ContactRow(contact: c, online: online) }
                    .onDelete { rows in rows.map { online.contacts[$0] }.forEach(online.removeContact) }
                } header: {
                    Text("Who gets your SMS").font(Brand.sans(12, .medium))
                } footer: {
                    VStack(alignment: .leading, spacing: 4) {
                        if let e = online.contactsError { Text(e) }
                        if !online.contacts.isEmpty {
                            Text("Only verified numbers get the emergency SMS. Verifying sends a code by SMS and needs signal.")
                        }
                    }
                }
                Section {
                    TextField("Name", text: $name).font(Brand.sans(16)).textContentType(.name)
                    TextField("Mobile number, e.g. +41 79 123 45 67", text: $number).font(Brand.mono(15))
                        .keyboardType(.phonePad).textContentType(.telephoneNumber)
                    Button("Add") {
                        problem = online.addContact(name: name, number: number)
                        if problem == nil { name = ""; number = "" }
                    }
                    .font(Brand.sans(16, .medium)).foregroundStyle(Brand.orangeInk)
                    .disabled(name.trimmingCharacters(in: .whitespaces).isEmpty || number.isEmpty)
                } header: {
                    Text("Add a contact").font(Brand.sans(12, .medium))
                } footer: {
                    VStack(alignment: .leading, spacing: 6) {
                        if let problem { Text(problem).foregroundStyle(Brand.sos) }
                        Text("Use a full mobile number. 144, 1414 and 112 cannot take an SMS: call them from the emergency screen.")
                        HStack { Spacer(); PoweredBy(name: "Vonage") }
                    }
                }
            }
            .navigationTitle("Contacts")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
        }
    }
}

/// One contact: name and number, then "Verified" or the Vonage Verify steps (send a code, type it, check).
struct ContactRow: View {
    let contact: OnlineContact
    @ObservedObject var online: OnlineExtras
    @State private var code = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .center) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(contact.name).font(Brand.sans(16))
                    Text(contact.shown).font(Brand.mono(13)).foregroundStyle(.secondary)
                }
                Spacer(minLength: 8)
                if online.isVerified(contact) {
                    Label("Verified", systemImage: "checkmark.seal.fill")
                        .font(Brand.sans(13, .medium)).foregroundStyle(Color(hex: 0x2FBF71))
                        .accessibilityLabel("\(contact.name)'s number is verified")
                } else if !online.awaitingCode.contains(contact.number) {
                    Button(busy ? "Sending…" : "Verify number") { online.startVerify(contact) }
                        .font(Brand.sans(14, .medium)).foregroundStyle(Brand.orangeInk)
                        .buttonStyle(.borderless)
                        .disabled(online.verifyBusy != nil)
                }
            }
            if !online.isVerified(contact) && online.awaitingCode.contains(contact.number) {
                HStack(spacing: 10) {
                    TextField("Code", text: $code).font(Brand.mono(17))
                        .keyboardType(.numberPad).textContentType(.oneTimeCode)
                        .padding(.horizontal, 10).frame(height: 40)
                        .glass(.button, in: RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous))
                        .accessibilityLabel("Code sent to \(contact.name)")
                    Button(busy ? "Checking…" : "Check") { online.checkCode(contact, code: code) }
                        .font(Brand.sans(15, .medium)).foregroundStyle(Brand.orangeInk)
                        .buttonStyle(.borderless)
                        .disabled(code.isEmpty || online.verifyBusy != nil)
                    Button("New code") { code = ""; online.startVerify(contact) }
                        .font(Brand.sans(13)).foregroundStyle(.secondary)
                        .buttonStyle(.borderless)
                        .disabled(online.verifyBusy != nil)
                }
            }
            if let note = online.verifyNote[contact.number], !online.isVerified(contact) {
                Text(note).font(Brand.sans(12)).foregroundStyle(.secondary)
            }
        }
        .padding(.vertical, 2)
    }

    private var busy: Bool { online.verifyBusy == contact.number }
}

// MARK: - bulletin sheet: live conditions (Tavily) and check-in (Vonage)

struct LiveConditionsCard: View {
    @ObservedObject var online: OnlineExtras
    @State private var open: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Cap("Live conditions")
                Spacer(minLength: 4)
                SignalDot(online: online.online)
                PoweredBy(name: "Tavily")
            }
            Text(online.briefingLine).font(Brand.sans(12)).foregroundStyle(Brand.ink2)
            if let note = online.refreshNote {
                Text(note).font(Brand.sans(12)).foregroundStyle(Brand.warnInk)
            }
            Text("Avalanche danger: only the SLF bulletin above, which updates itself when there is signal.")
                .font(Brand.sans(12)).foregroundStyle(Brand.ink3)

            ForEach(online.cards) { card in
                VStack(alignment: .leading, spacing: 6) {
                    Button { open = open == card.id ? nil : card.id } label: {
                        HStack(alignment: .firstTextBaseline) {
                            Text(card.title).font(Brand.sans(15, .medium)).foregroundStyle(Brand.ink)
                            Spacer(minLength: 6)
                            Image(systemName: open == card.id ? "chevron.up" : "chevron.down")
                                .font(.system(size: 12, weight: .light)).foregroundStyle(Brand.ink3)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    Text(card.summary).font(Brand.sans(14)).foregroundStyle(Brand.ink2)
                        .lineLimit(open == card.id ? nil : 3)
                    if open == card.id {
                        Text(card.label).font(Brand.sans(11)).foregroundStyle(Brand.ink3)
                        ForEach(card.more, id: \.self) { Text($0).font(Brand.sans(14)).foregroundStyle(Brand.ink2) }
                        ForEach(card.sources, id: \.self) { url in
                            Link(url.host() ?? url.absoluteString, destination: url)
                                .font(Brand.mono(11)).foregroundStyle(Brand.orangeInk)
                        }
                    }
                }
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .overlay(RoundedRectangle(cornerRadius: Brand.radiusS, style: .continuous).stroke(Brand.hairline, lineWidth: 1))
            }

            if online.canResearch {
                WideButton(title: online.refreshing ? "Updating…" : "Update now", symbol: "arrow.clockwise") {
                    online.refreshConditions()
                }
                .disabled(!online.online || online.refreshing)
                .opacity(online.online ? 1 : 0.45)
            }
        }
    }
}

struct CheckInCard: View {
    @ObservedObject var online: OnlineExtras
    @State private var editing = false

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Cap("Check in")
                Spacer(minLength: 4)
                PoweredBy(name: "Vonage")
            }
            Text(online.contacts.isEmpty
                 ? "Save a contact to text them where you are."
                 : online.verifiedContacts.isEmpty
                 ? "Verify a contact's number to text them where you are."
                 : "Text \(online.verifiedContacts.map(\.name).joined(separator: ", ")) where you are, with the time.")
                .font(Brand.sans(14)).foregroundStyle(Brand.ink2)
            if let key = online.lastCheckIn, let line = online.smsStatus[key] {
                Text(line).font(Brand.sans(12)).foregroundStyle(Brand.ink2)
            }
            HStack(spacing: 8) {
                if !online.verifiedContacts.isEmpty && online.canText {
                    WideButton(title: "Send check-in", symbol: "location", primary: true) { online.sendCheckIn() }
                }
                WideButton(title: online.contacts.isEmpty ? "Add contact" : "Contacts", symbol: "person.2") { editing = true }
            }
        }
        .sheet(isPresented: $editing) { ContactsSheet(online: online) }
    }
}
