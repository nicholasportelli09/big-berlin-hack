import Foundation
import SummitInference
import SummitPartners

/// The online extras, built from the shipped keys. Both work only with signal; nothing in the offline core calls
/// or waits on them.
extension SummitApp {
    /// Where the app keeps its own files (contacts, outbox, a refreshed briefing).
    public var appFiles: URL { writableModels.deletingLastPathComponent().appending(path: "Summit", directoryHint: .isDirectory) }
    public var contactsFile: URL { appFiles.appending(path: "trusted-contacts.json") }
    public var outboxFile: URL { appFiles.appending(path: "report-outbox.json") }
    /// A briefing refreshed on the phone (with signal); else the one shipped in the app.
    public var refreshedBriefingFile: URL { appFiles.appending(path: "trip-briefing.json") }
    public var bundledBriefingFile: URL { assets.appending(path: AppAssets.briefingPath) }

    /// The briefing to show: a refreshed one if present, else the one shipped in the app, else nil. Each card is
    /// labelled with its date and "not checked by the team"; a stale one says it is out of date.
    public func tripBriefing() -> TripBriefing? {
        for url in [refreshedBriefingFile, bundledBriefingFile] {
            if let briefing = try? TripBriefing.load(from: url) { return briefing }
        }
        return nil
    }

    /// Re-runs the pre-trip research with the shipped Tavily key (only when online) and saves it in the app's
    /// files. Throws `PartnerError.missingKey` without a key, `.offline` without signal.
    public func refreshTripBriefing(connectivity: Connectivity, session: URLSession = .shared) async throws
        -> TripBriefing {
        guard let key = secrets.tavilyAPIKey, !key.isEmpty else { throw PartnerError.missingKey("TAVILY_API_KEY") }
        let config = try TripResearchConfig.load(from: assets.appending(path: "Config/trip-research.json"))
        try FileManager.default.createDirectory(at: appFiles, withIntermediateDirectories: true)
        return try await TripBriefingBuilder(searcher: TavilyClient(apiKey: key, session: session), config: config)
            .refresh(saveTo: refreshedBriefingFile, connectivity: connectivity)
    }

    /// The emergency report outbox: reports wait on disk and go out by SMS (Vonage, shipped keys) to the trusted
    /// contacts when there is signal. The app enqueues a report only after the user confirms sharing it, and calls
    /// `connectivity.flushOnReconnect(outbox)` once at start.
    public func makeOutbox(connectivity: Connectivity, session: URLSession = .shared) throws -> ReportOutbox {
        try FileManager.default.createDirectory(at: appFiles, withIntermediateDirectories: true)
        let sender = try VonageSMSSender(apiKey: secrets.vonageAPIKey, apiSecret: secrets.vonageAPISecret,
                                          session: session)
        return try ReportOutbox(fileURL: outboxFile, sender: sender, connectivity: connectivity)
    }

    /// The user's trusted contacts (empty until they add some). Throws when the saved file cannot be read, so the
    /// app can say so instead of showing an empty list that the next save would write over it.
    public func trustedContacts() throws -> TrustedContacts {
        try TrustedContacts.load(from: contactsFile)
    }

    public func saveTrustedContacts(_ contacts: TrustedContacts) throws {
        try contacts.save(to: contactsFile)
    }
}
