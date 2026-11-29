// The two online extras. Both act only with signal and stay quiet without it; nothing in the offline core waits
// on them.
//  - Vonage: the emergency report (position, altitude, a short injury summary) and a check-in go by SMS to the
//    user's saved contacts. Without signal the text waits on the phone (SummitCore `ReportOutbox`) and goes out by
//    itself when signal returns.
//  - Tavily: live web conditions (weather, huts, lifts, trails) from the pre-trip research, refreshed with signal.
//    Avalanche danger stays with the official SLF bulletin, which refreshes itself (`BulletinAutoRefresh`).
// Keys: `.env.local` at the repo root -> `summit-models secrets` -> `SummitAssets/secrets.json` (gitignored).

import Foundation
import SwiftUI
#if canImport(SummitCore)
import SummitCore
#endif

/// One saved contact, as the screens show it.
struct OnlineContact: Identifiable, Equatable {
    let name: String
    /// E.164 digits without "+".
    let number: String
    var id: String { number }
    var shown: String { "+" + number }
}

/// One web card, as the screens show it: the label (date + "not checked by the team") is always the first line.
struct LiveCard: Identifiable, Equatable {
    let title: String
    let summary: String
    let label: String
    let more: [String]
    let sources: [URL]
    var id: String { title }
}

@MainActor
final class OnlineExtras: ObservableObject {
    @Published private(set) var online = false
    @Published private(set) var contacts: [OnlineContact] = []
    @Published private(set) var contactsError: String?
    /// The SMS state per emergency report (its payload id) or per check-in, in words.
    @Published private(set) var smsStatus: [String: String] = [:]
    @Published private(set) var cards: [LiveCard] = []
    @Published private(set) var briefingLine = "No web research stored on this phone."
    @Published private(set) var refreshing = false
    @Published private(set) var refreshNote: String?
    @Published private(set) var lastCheckIn: String?
    @Published private(set) var canText = false
    @Published private(set) var canResearch = false
    /// Contact numbers confirmed with a Vonage code (2FA). Only these get the emergency SMS and the check-in.
    @Published private(set) var verified: Set<String> = []
    /// number -> the line under that contact while verifying ("Code sent…", "Wrong code…").
    @Published private(set) var verifyNote: [String: String] = [:]
    /// Numbers with a code sent and not yet checked.
    @Published private(set) var awaitingCode: Set<String> = []
    @Published private(set) var verifyBusy: String?
    @Published private(set) var canVerify = false

    #if canImport(SummitCore)
    private var summit: SummitCore.SummitApp?
    private var location: DemoAwareLocation?
    private let network = NetworkConnectivity()
    private var outbox: ReportOutbox?
    /// payload / check-in id -> outbox entry id
    private var entryFor: [String: String] = [:]
    private var verifier: VonageVerifyClient?
    /// number -> Vonage Verify request id
    private var verifyRequest: [String: String] = [:]
    private var watchers: [Task<Void, Never>] = []
    #endif

    /// Called once the pipeline is known. Without the on-device backend (scripted demo) both extras stay off.
    func attach(_ pipeline: CommandPipeline) {
        #if canImport(SummitCore)
        guard summit == nil, let core = pipeline as? CorePipeline else { return }
        summit = core.summit
        location = core.location
        network.start()
        canResearch = core.summit.secrets.tavilyAPIKey?.isEmpty == false
        do {
            let box = try core.summit.makeOutbox(connectivity: network)
            outbox = box
            canText = true
            watchers.append(network.flushOnReconnect(box))
        } catch {
            // No Vonage key in this build: the SMS button says so; the phone's own SMS draft still works.
            print("[summit] Vonage SMS off: \(error)")
        }
        do {
            verifier = try core.summit.makeVerifier()
            canVerify = true
        } catch {
            print("[summit] Vonage Verify off: no Vonage key in this build")
        }
        loadContacts()
        loadBriefing()
        let changes = network.changes()
        watchers.append(Task { [weak self] in
            for await up in changes {
                guard let self else { return }
                self.online = up
                // The outbox flushes itself on reconnect; give it a moment, then show what it did.
                try? await Task.sleep(for: .seconds(up ? 4 : 0))
                await self.updateStatus()
                if up { self.loadBriefing() }
            }
        })
        // Re-read the outbox while something waits in it, so "sent" shows up without a tap.
        watchers.append(Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(20))
                await self?.updateStatus()
            }
        })
        #endif
    }

    // MARK: contacts

    func addContact(name: String, number: String) -> String? {
        #if canImport(SummitCore)
        guard let summit else { return "Contacts need the on-device backend." }
        do {
            let updated = try summit.trustedContacts().adding(name: name, number: number)
            try summit.saveTrustedContacts(updated)
            loadContacts()
            return nil
        } catch let error as PartnerError {
            return Self.words(error)
        } catch {
            return "The contact could not be saved."
        }
        #else
        return "Contacts need the on-device backend."
        #endif
    }

    func removeContact(_ contact: OnlineContact) {
        #if canImport(SummitCore)
        guard let summit, let current = try? summit.trustedContacts() else { return }
        try? summit.saveTrustedContacts(current.removing(number: contact.number))
        try? summit.saveVerifiedNumbers(summit.verifiedNumbers().removing(contact.number))
        loadContacts()
        #endif
    }

    private func loadContacts() {
        #if canImport(SummitCore)
        guard let summit else { return }
        do {
            contacts = try summit.trustedContacts().contacts.map { OnlineContact(name: $0.name, number: $0.number) }
            contactsError = nil
            verified = Set(summit.verifiedNumbers().numbers)
        } catch {
            contactsError = "The saved contacts could not be read."
        }
        #endif
    }

    // MARK: number check (Vonage Verify, 2FA)

    var verifiedContacts: [OnlineContact] { contacts.filter { verified.contains($0.number) } }
    func isVerified(_ contact: OnlineContact) -> Bool { verified.contains(contact.number) }

    /// Sends a one-time code by SMS to the contact's number. Online only; offline or without a key it says so and
    /// changes nothing.
    func startVerify(_ contact: OnlineContact) {
        #if canImport(SummitCore)
        let number = contact.number
        guard let verifier else { verifyNote[number] = Self.verifyOffLine; return }
        guard online else { verifyNote[number] = Self.verifyNoSignalLine; return }
        guard verifyBusy == nil else { return }
        verifyBusy = number
        verifyNote[number] = "Sending a code…"
        Task {
            defer { verifyBusy = nil }
            do {
                verifyRequest[number] = try await verifier.start(number: number)
                awaitingCode.insert(number)
                verifyNote[number] = "Code sent by SMS to \(contact.shown). Ask \(contact.name) for it and type it here."
            } catch let error as PartnerError {
                verifyNote[number] = error == .offline ? Self.verifyNoSignalLine : Self.words(error)
            } catch {
                verifyNote[number] = "The code could not be sent."
            }
        }
        #endif
    }

    /// Checks the code the contact read out. The right one marks the number verified (saved on this phone).
    func checkCode(_ contact: OnlineContact, code: String) {
        #if canImport(SummitCore)
        let number = contact.number
        guard let verifier, let summit else { verifyNote[number] = Self.verifyOffLine; return }
        guard let request = verifyRequest[number] else { verifyNote[number] = "Send a code first."; return }
        guard online else { verifyNote[number] = Self.verifyNoSignalLine; return }
        guard verifyBusy == nil else { return }
        verifyBusy = number
        verifyNote[number] = "Checking…"
        Task {
            defer { verifyBusy = nil }
            do {
                switch try await verifier.check(requestID: request, code: code) {
                case .verified:
                    try summit.saveVerifiedNumbers(summit.verifiedNumbers().adding(number))
                    verified.insert(number)
                    awaitingCode.remove(number)
                    verifyRequest[number] = nil
                    verifyNote[number] = nil
                case .wrongCode:
                    verifyNote[number] = "That is not the code. Check it and try again."
                case .expired:
                    awaitingCode.remove(number)
                    verifyRequest[number] = nil
                    verifyNote[number] = "That code has expired. Send a new one."
                }
            } catch let error as PartnerError {
                verifyNote[number] = error == .offline ? Self.verifyNoSignalLine : Self.words(error)
            } catch {
                verifyNote[number] = "The code could not be checked."
            }
        }
        #endif
    }

    static let verifyNoSignalLine = "No signal. Checking a number needs signal; nothing was changed."
    static let verifyOffLine = "Number check is off in this build (no Vonage key)."

    // MARK: SMS (Vonage)

    /// The emergency text: position, altitude, LV95, what happened. Fits in two SMS parts.
    static func emergencyText(_ payload: EmergencyPayload) -> String {
        let r = payload.report
        var parts = ["SUMMIT EMERGENCY: \(payload.incident)" + (payload.injury.map { ", \($0.lowercased())" } ?? "") + "."]
        // No fix: no coordinates and no map link, never 0,0 (review F16).
        let known = payload.positionSource != "none"
        if known {
            var where_ = String(format: "Position %.5f N, %.5f E", r.lat, r.lon)
            if let m = r.elevation_m { where_ += ", \(Int(m.rounded())) m" }
            if r.lv95.count == 2 { where_ += " (LV95 \(Int(r.lv95[0].rounded())) / \(Int(r.lv95[1].rounded())))" }
            if payload.positionSource != "gps" { where_ += ", DEMO POSITION, not a GPS fix" }
            parts.append(where_ + ".")
        } else {
            parts.append("Position unknown: the phone has no GPS fix.")
        }
        if let near = payload.near { parts.append("Near \(near).") }
        var facts: [String] = []
        if let n = r.casualties { facts.append("\(n) hurt") }
        if let g = r.group_size { facts.append("group of \(g)") }
        if let c = r.conscious { facts.append(c ? "conscious" : "NOT conscious") }
        if let b = r.breathing { facts.append(b ? "breathing" : "NOT breathing") }
        if !facts.isEmpty { parts.append(facts.joined(separator: ", ").capitalizedFirst + ".") }
        if known { parts.append("Map: https://maps.google.com/?q=\(String(format: "%.5f,%.5f", r.lat, r.lon))") }
        parts.append("Sent from Summit. Rescue: 144 / 1414 / 112.")
        return parts.joined(separator: " ")
    }

    func sendEmergency(_ payload: EmergencyPayload) {
        queue(Self.emergencyText(payload), key: payload.id, transcript: payload.report.transcript ?? "")
    }

    /// "I'm at ... at 10:14": a short check-in to the same contacts, queued like the report.
    func sendCheckIn() {
        #if canImport(SummitCore)
        Task {
            var text = "Summit check-in: I'm on my way"
            if let p = try? await location?.current() {
                let demo = DemoAwareLocation.isDemo(p)
                text += String(format: ", at %.5f N, %.5f E", p.latitude, p.longitude)
                if let m = p.elevationM { text += ", \(Int(m.rounded())) m" }
                if demo { text += " (demo position)" }
                text += String(format: ". Map: https://maps.google.com/?q=%.5f,%.5f", p.latitude, p.longitude)
            } else {
                text += ", no GPS fix right now."
            }
            let time = Date().formatted(.dateTime.hour().minute())
            text += " \(time). Sent from Summit."
            let key = "checkin-\(Date().timeIntervalSince1970)"
            lastCheckIn = key
            queue(text, key: key, transcript: "check-in")
        }
        #endif
    }

    private func queue(_ text: String, key: String, transcript: String) {
        #if canImport(SummitCore)
        guard let outbox else {
            smsStatus[key] = "SMS sending is off in this build (no Vonage key). Use the text message draft."
            return
        }
        guard !contacts.isEmpty else {
            smsStatus[key] = "Add a contact first."
            return
        }
        // Only numbers confirmed with a Vonage code (2FA): a mistyped number must not get the rescue text.
        let numbers = verifiedContacts.map(\.number)
        guard !numbers.isEmpty else {
            smsStatus[key] = "Verify a contact's number first."
            return
        }
        // The outbox keys an entry on created_at + text, so the same report twice is one entry (new numbers added).
        let report = SummitContract.EmergencyReport(
            call: SummitContract.ToolCall(name: "create_emergency_report"), createdAt: Date(), position: nil,
            lv95: nil, nearestPlace: nil, transcript: transcript, readout: text, sms: text, cards: [])
        smsStatus[key] = online ? "Sending…" : Self.queuedLine
        Task {
            do {
                let entry = try await outbox.enqueue(report, contacts: numbers)
                entryFor[key] = entry.id
                await outbox.flush()  // does nothing offline
                await updateStatus()
            } catch let error as PartnerError {
                smsStatus[key] = Self.words(error)
            } catch {
                smsStatus[key] = "The text could not be queued."
            }
        }
        #endif
    }

    static let queuedLine = "No signal. Saved on this phone: it goes out by itself when signal returns."

    private func updateStatus() async {
        #if canImport(SummitCore)
        guard let outbox, !entryFor.isEmpty else { return }
        let up = await network.isOnline()
        online = up
        for (key, id) in entryFor {
            guard let entry = await outbox.entry(id: id) else { continue }
            let total = entry.pending.count + entry.delivered.count
            if entry.pending.isEmpty {
                smsStatus[key] = "Sent to \(total == 1 ? "1 contact" : "\(total) contacts")."
            } else if !up {
                smsStatus[key] = entry.delivered.isEmpty ? Self.queuedLine
                    : "Sent to \(entry.delivered.count) of \(total). The rest goes out when signal returns."
            } else if entry.lastError != nil {
                smsStatus[key] = "Not through yet (weak signal?). Trying again every minute."
            } else {
                smsStatus[key] = "Sending…"
            }
        }
        #endif
    }

    // MARK: live conditions (Tavily)

    func refreshConditions() {
        #if canImport(SummitCore)
        guard let summit, !refreshing else { return }
        refreshing = true
        refreshNote = nil
        Task {
            defer { refreshing = false }
            do {
                _ = try await summit.refreshTripBriefing(connectivity: network)
                loadBriefing()
            } catch PartnerError.offline {
                refreshNote = "No signal. Showing what is stored on this phone."
            } catch PartnerError.missingKey {
                refreshNote = "Live updates are off in this build (no Tavily key)."
            } catch {
                refreshNote = "Could not refresh now. Showing what is stored on this phone."
            }
        }
        #endif
    }

    private func loadBriefing() {
        #if canImport(SummitCore)
        guard let summit, let briefing = summit.tripBriefing() else { return }
        let now = Date()
        briefingLine = briefing.label(now: now)
        cards = briefing.cards(now: now).map { card in
            LiveCard(title: card.title, summary: card.summary, label: card.steps.first ?? briefing.label(now: now),
                     more: Array(card.steps.dropFirst()), sources: card.sources.compactMap(URL.init(string:)))
        }
        #endif
    }

    #if canImport(SummitCore)
    private static func words(_ error: PartnerError) -> String {
        switch error {
        case .invalidNumber(let why), .failed(let why): return why
        case .offline: return queuedLine
        case .missingKey: return "SMS sending is off in this build (no Vonage key)."
        case .notImplemented: return "Not available in this build."
        }
    }
    #endif
}
