import Foundation
import SummitContract

// Agent 6 builds the real ones. Both run only with signal; the app works fully without them.
// Keys come from the app's configuration (never committed): TAVILY_API_KEY, VONAGE_API_KEY / VONAGE_API_SECRET.

/// Tavily: research expedition conditions before departure and keep the answers on the phone.
public protocol ResearchClient: Sendable {
    func research(_ query: String) async throws -> [ResearchNote]
}

public struct ResearchNote: Sendable, Equatable, Codable {
    public let title: String
    public let summary: String
    public let url: String
    public let fetchedAt: Date

    public init(title: String, summary: String, url: String, fetchedAt: Date) {
        self.title = title; self.summary = summary; self.url = url; self.fetchedAt = fetchedAt
    }
}

/// Vonage: send an emergency report to the user's chosen contacts by SMS.
public protocol ReportSender: Sendable {
    func send(_ report: EmergencyReport, to contacts: [String]) async throws
}

public enum PartnerError: Error, Equatable {
    case notImplemented(String)
    case offline
    case missingKey(String)
    case failed(String)
}

/// Reports wait here until there is signal, then go out in order. Nothing is lost if sending fails.
public actor ReportOutbox {
    public private(set) var pending: [EmergencyReport] = []
    private let sender: ReportSender
    private let connectivity: Connectivity
    private let contacts: [String]

    public init(sender: ReportSender, connectivity: Connectivity, contacts: [String]) {
        self.sender = sender; self.connectivity = connectivity; self.contacts = contacts
    }

    public func enqueue(_ report: EmergencyReport) { pending.append(report) }

    /// Sends what it can; returns how many went out. Call on start, on every network change, and after enqueue.
    @discardableResult
    public func flush() async -> Int {
        guard !contacts.isEmpty, await connectivity.isOnline() else { return 0 }
        var sent = 0
        while let next = pending.first {
            do { try await sender.send(next, to: contacts) } catch { break }
            pending.removeFirst()
            sent += 1
        }
        return sent
    }
}

public struct UnavailableResearch: ResearchClient {
    public init() {}
    public func research(_ query: String) async throws -> [ResearchNote] { throw PartnerError.notImplemented("Tavily") }
}

public struct UnavailableSender: ReportSender {
    public init() {}
    public func send(_ report: EmergencyReport, to contacts: [String]) async throws {
        throw PartnerError.notImplemented("Vonage")
    }
}
