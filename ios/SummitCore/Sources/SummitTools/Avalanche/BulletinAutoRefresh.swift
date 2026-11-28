import Foundation
import Network
import SummitContract

/// Runs `BulletinRefresher` by itself while the app is open: once at start, each time the phone gets a network
/// connection back (out of a valley with no signal, into a hut with Wi-Fi), and every `checkEvery` in between.
/// Each run is cheap when nothing is due (no network request), so the timer costs nothing.
///
///     let slf = summit.makeBulletinAutoRefresh()     // SummitApp
///     slf?.start { outcome in ... }                  // e.g. reload the map page after `.updated`
///     slf?.stop()                                    // app going to the background
public final class BulletinAutoRefresh: @unchecked Sendable {
    public let refresher: BulletinRefresher
    public let checkEvery: Duration
    /// A new monitor per start: a cancelled NWPathMonitor cannot be started again.
    private var monitor: NWPathMonitor?
    private let queue = DispatchQueue(label: "summit.slf-refresh")
    private let lock = NSLock()
    private var timer: Task<Void, Never>?
    private var running = false

    public init(refresher: BulletinRefresher, checkEvery: Duration = .seconds(15 * 60)) {
        self.refresher = refresher
        self.checkEvery = checkEvery
    }

    /// Starts watching. `onOutcome` gets every result (on a background task), `.updated` included.
    public func start(onOutcome: (@Sendable (BulletinRefresher.Outcome) -> Void)? = nil) {
        lock.lock(); defer { lock.unlock() }
        guard !running else { return }
        running = true
        let refresher = refresher
        let monitor = NWPathMonitor()
        monitor.pathUpdateHandler = { path in
            guard path.status == .satisfied else { return }
            Task { onOutcome?(await refresher.refreshIfDue()) }
        }
        monitor.start(queue: queue)
        self.monitor = monitor
        let every = checkEvery
        timer = Task {
            while !Task.isCancelled {
                onOutcome?(await refresher.refreshIfDue())
                try? await Task.sleep(for: every)
            }
        }
    }

    public func stop() {
        lock.lock(); defer { lock.unlock() }
        guard running else { return }
        running = false
        monitor?.cancel()
        monitor = nil
        timer?.cancel()
        timer = nil
    }
}

/// `Connectivity` from the system's current network path (any interface: Wi-Fi, cellular, wired).
public final class NetworkPathConnectivity: Connectivity, @unchecked Sendable {
    private let monitor = NWPathMonitor()

    public init() { monitor.start(queue: DispatchQueue(label: "summit.connectivity")) }
    deinit { monitor.cancel() }

    public func isOnline() async -> Bool { monitor.currentPath.status == .satisfied }
}
