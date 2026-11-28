import Foundation
import SummitContract

/// Keeps the trip briefing current by itself: at start and whenever signal returns, when the stored one is older
/// than `maxAge`. Offline, or while it is current, nothing is sent. A failed try waits `retryAfter`.
public actor BriefingAutoRefresh {
    public enum Outcome: Sendable, Equatable { case current, tooSoon, offline, updated, failed }

    public static let maxAge: TimeInterval = 12 * 3600
    /// A briefing with topics or pages that could not be read is tried again sooner.
    public static let incompleteMaxAge: TimeInterval = 2 * 3600
    public static let retryAfter: TimeInterval = 30 * 60

    private let stored: @Sendable () -> TripBriefing?
    private let refresh: @Sendable () async throws -> TripBriefing
    private let now: @Sendable () -> Date
    private var lastAttempt: Date?
    private var watcher: Task<Void, Never>?

    public init(stored: @escaping @Sendable () -> TripBriefing?,
                refresh: @escaping @Sendable () async throws -> TripBriefing,
                now: @escaping @Sendable () -> Date = { Date() }) {
        self.stored = stored; self.refresh = refresh; self.now = now
    }

    public func refreshIfDue(connectivity: any Connectivity) async -> Outcome {
        let moment = now()
        if let briefing = stored() {
            let age = moment.timeIntervalSince(briefing.createdAt)
            let limit = briefing.errors.isEmpty ? Self.maxAge : Self.incompleteMaxAge
            if age >= 0, age < limit { return .current }
        }
        if let lastAttempt, moment.timeIntervalSince(lastAttempt) < Self.retryAfter { return .tooSoon }
        let before = lastAttempt
        lastAttempt = moment  // before the first await: two callers at once must not both send
        guard await connectivity.isOnline() else {
            lastAttempt = before  // nothing was tried: the moment signal returns must not wait half an hour
            return .offline
        }
        do {
            _ = try await refresh()
            return .updated
        } catch {
            return .failed
        }
    }

    /// Checks now, every time signal (re)appears and every `every` in between (on steady signal no change ever comes to
    /// trigger the next try), until `stop()` or `network.stop()`.
    public func start(network: NetworkConnectivity, every: Duration = .seconds(15 * 60),
                      onUpdate: (@Sendable () -> Void)? = nil) {
        guard watcher == nil else { return }
        let changes = network.changes()
        watcher = Task { [weak self] in
            await withTaskGroup(of: Void.self) { group in
                group.addTask { [weak self] in
                    for await online in changes where online { await self?.check(network, onUpdate) }
                }
                group.addTask { [weak self] in
                    while !Task.isCancelled {
                        try? await Task.sleep(for: every)
                        if Task.isCancelled { return }
                        await self?.check(network, onUpdate)
                    }
                }
                _ = await group.next()  // the stream ended (network.stop()) or the task was cancelled
                group.cancelAll()
            }
            await self?.ended()
        }
    }

    private func check(_ network: NetworkConnectivity, _ onUpdate: (@Sendable () -> Void)?) async {
        if await refreshIfDue(connectivity: network) == .updated { onUpdate?() }
    }

    /// The network was stopped: a later `start` watches again.
    private func ended() { if watcher?.isCancelled == false { watcher = nil } }

    public func stop() {
        watcher?.cancel()
        watcher = nil
    }
}
