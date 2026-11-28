import CryptoKit
import Foundation
import SummitContract

/// Sends one text to one number. `VonageSMSSender` is the real one; the outbox only needs this, so it can
/// retry single numbers after an app restart (the stored entry keeps the SMS text, not the whole report).
public protocol TextMessageSender: Sendable {
    /// `number` is E.164 digits without "+". Returns the provider's message id.
    func sendText(_ text: String, to number: String) async throws -> String
}

/// One report waiting in the outbox, as stored in its JSON file.
public struct OutboxEntry: Codable, Sendable, Equatable, Identifiable {
    /// The report's created_at + a short hash of its content: the same report always gets the same id.
    public let id: String
    public let createdAt: Date
    public let sms: String
    /// Numbers still to send to (normalised E.164 digits).
    public let pending: [String]
    /// Numbers that already have it. Never sent again.
    public let delivered: [String]
    /// Flushes that tried this entry.
    public let attempts: Int
    public let lastError: String?

    enum CodingKeys: String, CodingKey {
        case id, createdAt = "created_at", sms, pending, delivered, attempts, lastError = "last_error"
    }

    /// Writes `"last_error": null` instead of leaving the key out, so every entry has the same fields.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(id, forKey: .id)
        try container.encode(createdAt, forKey: .createdAt)
        try container.encode(sms, forKey: .sms)
        try container.encode(pending, forKey: .pending)
        try container.encode(delivered, forKey: .delivered)
        try container.encode(attempts, forKey: .attempts)
        try container.encode(lastError, forKey: .lastError)
    }

    public init(id: String, createdAt: Date, sms: String, pending: [String], delivered: [String] = [],
                attempts: Int = 0, lastError: String? = nil) {
        self.id = id; self.createdAt = createdAt; self.sms = sms; self.pending = pending
        self.delivered = delivered; self.attempts = attempts; self.lastError = lastError
    }

    public var isComplete: Bool { pending.isEmpty }

    /// The stable id for a report: "2026-11-28T10:15:00Z-1a2b3c4d".
    public static func id(for report: EmergencyReport) -> String {
        let stamp = ISO8601DateFormatter().string(from: report.createdAt)
        let content = "\(report.createdAt.timeIntervalSince1970)|\(report.sms)|\(report.transcript)"
        let digest = SHA256.hash(data: Data(content.utf8))
        return stamp + "-" + digest.prefix(4).map { String(format: "%02x", $0) }.joined()
    }

    /// Adds numbers that are neither pending nor delivered yet.
    func adding(numbers: [String]) -> OutboxEntry {
        var known = Set(pending + delivered)
        let fresh = numbers.filter { known.insert($0).inserted }
        return with(pending: pending + fresh)
    }

    func markingDelivered(_ number: String) -> OutboxEntry {
        with(pending: pending.filter { $0 != number },
             delivered: delivered.contains(number) ? delivered : delivered + [number])
    }

    func afterAttempt(error: String?) -> OutboxEntry {
        with(attempts: attempts + 1, lastError: .some(error))
    }

    private func with(pending: [String]? = nil, delivered: [String]? = nil, attempts: Int? = nil,
                      lastError: String?? = nil) -> OutboxEntry {
        OutboxEntry(id: id, createdAt: createdAt, sms: sms, pending: pending ?? self.pending,
                    delivered: delivered ?? self.delivered, attempts: attempts ?? self.attempts,
                    lastError: lastError ?? self.lastError)
    }
}

/// What one `flush()` did.
public struct OutboxFlushSummary: Sendable, Equatable {
    public struct Attempt: Sendable, Equatable {
        public let entryID: String
        public let number: String
        /// nil when it was delivered.
        public let error: String?
    }

    /// False when there was no signal: nothing was tried.
    public let online: Bool
    public let delivered: [Attempt]
    public let failed: [Attempt]
    /// Numbers still waiting, over all entries, after this flush.
    public let stillPending: Int
    /// Set when the outbox file could not be written (the entries are still kept in memory).
    public let saveError: String?

    public var sentCount: Int { delivered.count }
}

/// The outbox file: `{"version": 1, "entries": [...]}`.
struct OutboxFile: Codable {
    static let currentVersion = 1
    let version: Int
    let entries: [OutboxEntry]

    static func load(from url: URL) throws -> [OutboxEntry] {
        guard FileManager.default.fileExists(atPath: url.path) else { return [] }
        do {
            return try decoder.decode(OutboxFile.self, from: Data(contentsOf: url)).entries
        } catch {
            throw PartnerError.failed("The report outbox file could not be read (\(url.lastPathComponent)).")
        }
    }

    static func save(_ entries: [OutboxEntry], to url: URL) throws {
        do {
            try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
            try encoder.encode(OutboxFile(version: currentVersion, entries: entries)).write(to: url, options: .atomic)
        } catch {
            throw PartnerError.failed("The report outbox could not be saved (\(url.lastPathComponent)).")
        }
    }

    private static var encoder: JSONEncoder {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return encoder
    }

    private static var decoder: JSONDecoder {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }
}

/// Without Vonage keys the outbox still queues and persists; flushing records "Vonage is not available".
extension UnavailableSender: TextMessageSender {
    public func sendText(_ text: String, to number: String) async throws -> String {
        throw PartnerError.notImplemented("Vonage")
    }
}
