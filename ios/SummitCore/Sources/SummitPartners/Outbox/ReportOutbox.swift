import Foundation
import SummitContract

/// Reports wait here until there is signal, then go out. Nothing is lost if sending fails or the app restarts.
///
/// - Persisted: every change is written atomically to the caller's JSON file, so a new outbox on the same file
///   (after a restart) still has the pending entries.
/// - Deduped: enqueueing the same report again only adds contacts it did not have yet.
/// - Per number: a flush sends only to still-pending numbers, marks each delivered one (and saves) right away,
///   keeps failed ones with `last_error`, and never sends to a delivered number again.
/// - One flush at a time: a `flush()` while another runs joins it (same summary), and the running flush makes
///   one more pass so anything enqueued meanwhile goes out too.
///
/// Call `flush()` on start, after `enqueue`, and whenever signal returns (`NetworkConnectivity.flushOnReconnect`).
public actor ReportOutbox {
    public private(set) var entries: [OutboxEntry]
    public let fileURL: URL
    private let sender: TextMessageSender
    private let connectivity: Connectivity
    private let defaultCountryCode: String
    private var running: Task<OutboxFlushSummary, Never>?
    /// Set when `flush()` is called while one runs: the running flush then makes one more pass.
    private(set) var rerunRequested = false

    /// Loads the entries already in `fileURL` (a missing file is an empty outbox; an unreadable one throws).
    public init(fileURL: URL, sender: TextMessageSender, connectivity: Connectivity,
                defaultCountryCode: String = PhoneNumber.swissCountryCode) throws {
        self.fileURL = fileURL; self.sender = sender; self.connectivity = connectivity
        self.defaultCountryCode = defaultCountryCode
        self.entries = try OutboxFile.load(from: fileURL)
    }

    /// Entries that still have numbers to send to.
    public var pending: [OutboxEntry] { entries.filter { !$0.isComplete } }

    public func entry(id: String) -> OutboxEntry? { entries.first { $0.id == id } }

    /// Queues `report` for `contacts` (any accepted number format). The same report twice keeps one entry and
    /// only adds new numbers. Throws on an invalid number or no contacts (nothing queued), or when the file
    /// could not be written (then the entry is still queued in memory and goes out on the next flush).
    @discardableResult
    public func enqueue(_ report: EmergencyReport, contacts: [String]) throws -> OutboxEntry {
        let numbers = try contacts.map { try PhoneNumber.normalize($0, defaultCountryCode: defaultCountryCode) }
        guard !numbers.isEmpty else { throw PartnerError.failed("There are no trusted contacts to send the report to.") }
        let id = OutboxEntry.id(for: report)
        let updated = (entry(id: id) ?? OutboxEntry(id: id, createdAt: report.createdAt, sms: report.sms, pending: []))
            .adding(numbers: numbers)
        entries = entries.contains { $0.id == id }
            ? entries.map { $0.id == id ? updated : $0 }
            : entries + [updated]
        if let error = save() {
            throw PartnerError.failed("The report is queued but not saved: \(error)")
        }
        return updated
    }

    @discardableResult
    public func enqueue(_ report: EmergencyReport, contacts: TrustedContacts) throws -> OutboxEntry {
        try enqueue(report, contacts: contacts.numbers)
    }

    /// Removes entries that every contact has received. Returns how many were removed.
    @discardableResult
    public func removeCompleted() -> Int {
        let before = entries.count
        entries = entries.filter { !$0.isComplete }
        _ = save()
        return before - entries.count
    }

    /// Sends what it can when online. Safe to call any number of times, also at once: a call during a running
    /// flush joins it, and that flush then makes one more pass for anything queued in the meantime (a report
    /// enqueued while another flush is sending still goes out now, not on the next reconnect).
    @discardableResult
    public func flush() async -> OutboxFlushSummary {
        if let running {
            rerunRequested = true
            return await running.value
        }
        let task = Task { await self.flushUntilSettled() }
        running = task
        return await task.value
    }

    // MARK: Flushing

    /// What one flush has done so far, over all its passes.
    private struct FlushRun {
        var online = false
        var lostSignal = false
        var delivered: [OutboxFlushSummary.Attempt] = []
        var failed: [OutboxFlushSummary.Attempt] = []
        var saveError: String?
        /// "entry id|number" pairs tried in this flush: a later pass never tries them again.
        var tried: Set<String> = []
        /// The last error per entry in this flush (absent = every number tried in it went out).
        var lastErrors: [String: String] = [:]
        /// Entries with at least one number tried in this flush.
        var touched: Set<String> = []

        static func key(_ id: String, _ number: String) -> String { id + "|" + number }
    }

    /// Passes until no `flush()` arrived during the last one. `running` is cleared here, with no suspension
    /// after the last check, so no caller can join a flush that has already finished sending.
    private func flushUntilSettled() async -> OutboxFlushSummary {
        var run = FlushRun()
        repeat {
            rerunRequested = false
            guard await connectivity.isOnline() else { break }
            run.online = true
            await sendPass(&run)
        } while rerunRequested && !run.lostSignal
        for id in run.touched {
            update(id) { $0.afterAttempt(error: run.lastErrors[id]) }
        }
        if !run.touched.isEmpty { run.saveError = save() ?? run.saveError }
        running = nil
        return OutboxFlushSummary(online: run.online, delivered: run.delivered, failed: run.failed,
                                  stillPending: entries.reduce(0) { $0 + $1.pending.count },
                                  saveError: run.saveError)
    }

    /// One pass over the pending numbers not yet tried in this flush. Stops when the signal drops.
    private func sendPass(_ run: inout FlushRun) async {
        for id in pending.map(\.id) {
            guard let snapshot = entry(id: id) else { continue }
            for number in snapshot.pending where !run.tried.contains(FlushRun.key(id, number)) {
                if run.lostSignal { return }
                // Re-check after every await: never send to a number that has it.
                guard let current = entry(id: id), current.pending.contains(number) else { continue }
                run.tried.insert(FlushRun.key(id, number))
                run.touched.insert(id)
                do {
                    _ = try await sender.sendText(current.sms, to: number)
                    update(id) { $0.markingDelivered(number) }
                    run.delivered.append(.init(entryID: id, number: number, error: nil))
                } catch {
                    let message = Self.message(for: error)
                    run.lastErrors[id] = message
                    run.lostSignal = (error as? PartnerError) == .offline
                    run.failed.append(.init(entryID: id, number: number, error: message))
                }
                run.saveError = save() ?? run.saveError
            }
        }
    }

    private func update(_ id: String, _ change: (OutboxEntry) -> OutboxEntry) {
        entries = entries.map { $0.id == id ? change($0) : $0 }
    }

    /// Writes the file; returns the error text instead of throwing so a flush keeps going.
    private func save() -> String? {
        do {
            try OutboxFile.save(entries, to: fileURL)
            return nil
        } catch {
            return Self.message(for: error)
        }
    }

    private static func message(for error: Error) -> String {
        guard let partner = error as? PartnerError else { return "Sending failed." }
        return VonageSMSSender.plainText(partner)
    }
}
