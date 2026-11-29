import Foundation
import SummitContract
@testable import SummitPartners
import Synchronization
import Testing

/// A fake text sender: records every send, fails the numbers it is told to, can be slow.
final class OutboxSpySender: TextMessageSender {
    private let state = Mutex<(sent: [String], failing: Set<String>, started: Int)>(([], [], 0))
    private let delay: Duration
    /// While closed, a begun send waits, so a test decides when it ends instead of racing a clock.
    private let open: Mutex<Bool>

    init(failing: Set<String> = [], delay: Duration = .zero, closed: Bool = false) {
        self.delay = delay
        open = Mutex(!closed)
        state.withLock { $0.failing = failing }
    }

    var sent: [String] { state.withLock { $0.sent } }
    /// Sends begun (counted before the delay), so a test can tell a flush is under way.
    var started: Int { state.withLock { $0.started } }
    func release() { open.withLock { $0 = true } }
    func setFailing(_ numbers: Set<String>) { state.withLock { $0.failing = numbers } }

    func sendText(_ text: String, to number: String) async throws -> String {
        state.withLock { $0.started += 1 }
        if delay > .zero { try await Task.sleep(for: delay) }
        while !open.withLock({ $0 }) { try await Task.sleep(for: .milliseconds(2)) }
        let fails = state.withLock { state -> Bool in
            state.sent.append(number)
            return state.failing.contains(number)
        }
        if fails { throw PartnerError.failed("Vonage cannot send to this number.") }
        return "id-\(number)"
    }
}

/// Connectivity the test can flip.
final class OutboxSwitch: Connectivity {
    private let online: Mutex<Bool>
    init(_ online: Bool) { self.online = Mutex(online) }
    func set(_ value: Bool) { online.withLock { $0 = value } }
    func isOnline() async -> Bool { online.withLock { $0 } }
}

enum OutboxFixture {
    static let anna = "41791234567"
    static let ben = "41780000000"
    static let cleo = "4915123456789"

    static func fileURL() -> URL {
        FileManager.default.temporaryDirectory
            .appendingPathComponent("summit-outbox-\(UUID().uuidString)/outbox.json")
    }

    static func cleanUp(_ url: URL) { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }
}

@Suite struct OutboxTests {
    @Test func partialFailureRetriesOnlyFailedNumbersOverVonage() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let recorder = VonageRecorder()
        let whitelisted = Mutex<Set<String>>([OutboxFixture.anna])
        let sender = try VonageFixture.sender { request in
            recorder.record(request)
            let to = request.form["to"] ?? ""
            return whitelisted.withLock { $0.contains(to) }
                ? (200, VonageFixture.reply(status: "0", to: to))
                : (200, VonageFixture.reply(status: "29", errorText: "Non White-listed Destination", to: to))
        }
        let outbox = try ReportOutbox(fileURL: url, sender: sender, connectivity: FixedConnectivity(online: true))
        let entry = try await outbox.enqueue(VonageFixture.report(), contacts: ["079 123 45 67", "078 000 00 00"])

        let first = await outbox.flush()
        #expect(first.delivered.map(\.number) == [OutboxFixture.anna])
        #expect(first.failed.map(\.number) == [OutboxFixture.ben])
        #expect(first.stillPending == 1)
        let afterFirst = try #require(await outbox.entry(id: entry.id))
        #expect(afterFirst.pending == [OutboxFixture.ben])
        #expect(afterFirst.delivered == [OutboxFixture.anna])
        #expect(afterFirst.attempts == 1)
        #expect(afterFirst.lastError?.contains("trial account") == true)

        whitelisted.withLock { _ = $0.insert(OutboxFixture.ben) }
        let second = await outbox.flush()
        #expect(second.delivered.map(\.number) == [OutboxFixture.ben])
        #expect(recorder.numbers == [OutboxFixture.anna, OutboxFixture.ben, OutboxFixture.ben])
        let done = try #require(await outbox.entry(id: entry.id))
        #expect(done.isComplete && done.lastError == nil && done.attempts == 2)
    }

    @Test func offlineFlushSendsNothing() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender()
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: false))
        try await outbox.enqueue(VonageFixture.report(), contacts: [OutboxFixture.anna])
        let summary = await outbox.flush()
        #expect(!summary.online && summary.sentCount == 0 && summary.stillPending == 1)
        #expect(spy.sent.isEmpty)
        #expect(await outbox.pending.first?.attempts == 0)
    }

    @Test func pendingEntrySurvivesARestart() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let report = VonageFixture.report(sms: "SUMMIT: fall at Hörnli, LV95 2617000 1092000")
        let first = try ReportOutbox(fileURL: url, sender: OutboxSpySender(failing: [OutboxFixture.ben]),
                                     connectivity: FixedConnectivity(online: true))
        let entry = try await first.enqueue(report, contacts: [OutboxFixture.anna, OutboxFixture.ben])
        await first.flush()

        // A new outbox on the same file (the app restarted).
        let spy = OutboxSpySender()
        let second = try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: true))
        let restored = try #require(await second.entry(id: entry.id))
        #expect(restored.sms == report.sms)
        #expect(restored.pending == [OutboxFixture.ben])
        #expect(restored.delivered == [OutboxFixture.anna])
        #expect(restored.attempts == 1 && restored.lastError != nil)
        await second.flush()
        #expect(spy.sent == [OutboxFixture.ben])

        let json = try String(contentsOf: url, encoding: .utf8)
        for key in ["\"created_at\"", "\"last_error\"", "\"pending\"", "\"delivered\"", "\"attempts\"", "\"sms\""] {
            #expect(json.contains(key))
        }
        try Data("{broken".utf8).write(to: url)
        #expect(throws: PartnerError.self) {
            try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: true))
        }
    }

    @Test func sameReportTwiceIsOneEntry() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender()
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: true))
        let report = VonageFixture.report()
        let a = try await outbox.enqueue(report, contacts: ["079 123 45 67"])
        let b = try await outbox.enqueue(report, contacts: ["+41 79 123 45 67", OutboxFixture.cleo])
        #expect(a.id == b.id)
        #expect(a.id.hasPrefix("2026-") && a.id.count == "2026-11-17T09:46:40Z-".count + 8)
        #expect(await outbox.entries.count == 1)
        #expect(b.pending == [OutboxFixture.anna, OutboxFixture.cleo])
        await outbox.flush()
        #expect(spy.sent == [OutboxFixture.anna, OutboxFixture.cleo])

        let other = try await outbox.enqueue(VonageFixture.report(sms: "another report"), contacts: [OutboxFixture.anna])
        #expect(other.id != a.id)
        await #expect(throws: PartnerError.self) { try await outbox.enqueue(report, contacts: ["not a number"]) }
        await #expect(throws: PartnerError.self) { try await outbox.enqueue(report, contacts: []) }
    }

    @Test func concurrentFlushesSendOnce() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender(delay: .milliseconds(50))
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: true))
        try await outbox.enqueue(VonageFixture.report(), contacts: [OutboxFixture.anna, OutboxFixture.ben])
        async let one = outbox.flush()
        async let two = outbox.flush()
        async let three = outbox.flush()
        let summaries = await [one, two, three]
        #expect(spy.sent.sorted() == [OutboxFixture.anna, OutboxFixture.ben].sorted())
        #expect(summaries.allSatisfy { $0.stillPending == 0 })
        #expect(await outbox.pending.isEmpty)
    }

    /// Review fix: a flush that joined a running one used to return that run's summary, and a report enqueued
    /// meanwhile waited for the next reconnect. Now the running flush makes one more pass for it.
    @Test(.timeLimit(.minutes(2))) func reportQueuedDuringAFlushGoesOutInThatFlush() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender(failing: [OutboxFixture.anna], closed: true)
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: true))
        let firstEntry = try await outbox.enqueue(VonageFixture.report(), contacts: [OutboxFixture.anna])
        async let first = outbox.flush()
        while spy.started == 0 { try await Task.sleep(for: .milliseconds(2)) }
        #expect(spy.started == 1)

        let secondEntry = try await outbox.enqueue(VonageFixture.report(sms: "second report"),
                                                   contacts: [OutboxFixture.ben])
        async let second = outbox.flush()
        while await !outbox.rerunRequested { try await Task.sleep(for: .milliseconds(2)) }  // it has joined the first
        spy.release()
        let joined = await second
        let firstSummary = await first
        // Ben went out in the same flush; Anna (failing) was tried once, not again in the extra pass.
        #expect(spy.sent == [OutboxFixture.anna, OutboxFixture.ben])
        #expect(joined == firstSummary)
        #expect(joined.delivered.map(\.number) == [OutboxFixture.ben])
        #expect(joined.failed.map(\.number) == [OutboxFixture.anna])
        #expect(joined.stillPending == 1)
        let sent = try #require(await outbox.entry(id: secondEntry.id))
        #expect(sent.isComplete && sent.attempts == 1 && sent.lastError == nil)
        let failed = try #require(await outbox.entry(id: firstEntry.id))
        #expect(failed.attempts == 1 && failed.lastError != nil)

        // A flush after that one is a fresh run, not the finished one's summary.
        spy.setFailing([])
        let next = await outbox.flush()
        #expect(next.delivered.map(\.number) == [OutboxFixture.anna] && next.stillPending == 0)
    }

    /// Review fix: with the path still up but a send failing (weak signal, timeout, Vonage hiccup), no network
    /// change comes, so pending reports must be retried on a timer too. stop() ends the watcher, timer included.
    @Test(.timeLimit(.minutes(1)))
    func pendingReportsAreRetriedWhileOnline() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender(failing: [OutboxFixture.anna])
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: OutboxSwitch(true))
        try await outbox.enqueue(VonageFixture.report(), contacts: [OutboxFixture.anna])

        let network = NetworkConnectivity()          // driven by hand: no NWPathMonitor started
        let watcher = network.flushOnReconnect(outbox, retryEvery: .milliseconds(20))
        network.receive(online: true)
        var waited = 0
        while spy.sent.isEmpty, waited < 500 { try await Task.sleep(for: .milliseconds(5)); waited += 1 }
        #expect(await outbox.pending.count == 1)
        spy.setFailing([])                           // no network change from here on
        waited = 0
        while await !outbox.pending.isEmpty, waited < 500 { try await Task.sleep(for: .milliseconds(5)); waited += 1 }
        #expect(await outbox.pending.isEmpty)
        #expect(spy.sent.count >= 2 && spy.sent.allSatisfy { $0 == OutboxFixture.anna })

        network.stop()
        await watcher.value                          // returns: stop() ended the stream and the retry loop
        let sentBefore = spy.sent.count
        try await Task.sleep(for: .milliseconds(60))
        #expect(spy.sent.count == sentBefore)
    }

    @Test func deliveredNumbersAreNeverResent() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender()
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: FixedConnectivity(online: true))
        let report = VonageFixture.report()
        try await outbox.enqueue(report, contacts: [OutboxFixture.anna])
        await outbox.flush()
        await outbox.flush()
        // Enqueued again, with the delivered number and a new one: only the new one goes out.
        try await outbox.enqueue(report, contacts: [OutboxFixture.anna, OutboxFixture.ben])
        await outbox.flush()
        await outbox.flush()
        #expect(spy.sent == [OutboxFixture.anna, OutboxFixture.ben])
        #expect(await outbox.removeCompleted() == 1)
        #expect(await outbox.entries.isEmpty)
    }

    @Test func lostSignalMidFlushKeepsTheRest() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let recorder = VonageRecorder()
        let sender = try VonageFixture.sender { request in
            recorder.record(request)
            throw URLError(.notConnectedToInternet)
        }
        let outbox = try ReportOutbox(fileURL: url, sender: sender, connectivity: FixedConnectivity(online: true))
        try await outbox.enqueue(VonageFixture.report(), contacts: [OutboxFixture.anna, OutboxFixture.ben])
        let summary = await outbox.flush()
        #expect(recorder.requests.count == 1)          // stopped after the first offline answer
        #expect(summary.stillPending == 2)
        #expect(await outbox.pending.first?.lastError == "no signal.")
    }

    @Test func networkChangesTriggerAFlush() async throws {
        let url = OutboxFixture.fileURL()
        defer { OutboxFixture.cleanUp(url) }
        let spy = OutboxSpySender()
        let signal = OutboxSwitch(false)
        let outbox = try ReportOutbox(fileURL: url, sender: spy, connectivity: signal)
        try await outbox.enqueue(VonageFixture.report(), contacts: [OutboxFixture.anna])

        let network = NetworkConnectivity()          // driven by hand: no NWPathMonitor started
        let watcher = network.flushOnReconnect(outbox)
        network.receive(online: false)
        signal.set(true)
        network.receive(online: true)
        for _ in 0..<100 where spy.sent.isEmpty { try await Task.sleep(for: .milliseconds(10)) }
        #expect(spy.sent == [OutboxFixture.anna])
        #expect(await network.isOnline())
        watcher.cancel()
    }

    @Test func networkChangesYieldOnlyRealChanges() async throws {
        let network = NetworkConnectivity()          // driven by hand: no NWPathMonitor started
        var changes = network.changes().makeAsyncIterator()
        network.receive(online: true)
        #expect(await changes.next() == true)
        network.receive(online: true)                // not a change: not yielded again
        network.receive(online: false)
        #expect(await changes.next() == false)
        var late = network.changes().makeAsyncIterator()
        #expect(await late.next() == false)          // a new stream starts with the current state
        network.stop()
        #expect(await changes.next() == nil)         // stop() ends every stream
        #expect(await late.next() == nil)
    }

    @Test func networkConnectivityStartsAndStopsCleanly() async throws {
        let network = NetworkConnectivity()
        network.start()
        network.start()                              // idempotent
        #expect(network.isRunning)
        let stream = network.changes()
        network.stop()
        network.stop()
        #expect(!network.isRunning)
        for await _ in stream {}                     // returns: stop() finished the stream
        network.start()                              // and it can start again
        #expect(network.isRunning)
        network.stop()
    }
}
