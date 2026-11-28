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
    /// A phone number that cannot be normalised to E.164 (the text says why, in plain words).
    case invalidNumber(String)
}

// ReportOutbox (the persisted, per-number outbox) lives in Outbox/ReportOutbox.swift; the Vonage sender in
// Vonage/VonageSMSSender.swift; NWPathMonitor-backed Connectivity in Network/NetworkConnectivity.swift.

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
