import Foundation
import Network
import SummitContract
import Synchronization

/// `Connectivity` backed by `NWPathMonitor`: online when the system has a usable path (Wi-Fi or cellular).
///
/// ```swift
/// let network = NetworkConnectivity()
/// network.start()
/// let watcher = network.flushOnReconnect(outbox)   // flushes now if online, and every time signal returns
/// ...
/// watcher.cancel(); network.stop()
/// ```
/// `start()` and `stop()` are idempotent; `stop()` finishes every `changes()` stream. Start again for new ones.
public final class NetworkConnectivity: Connectivity, Sendable {
    private struct State {
        var monitor: NWPathMonitor?
        var online: Bool?
        var listeners: [UUID: AsyncStream<Bool>.Continuation] = [:]
    }

    private let state = Mutex(State())
    private let queue = DispatchQueue(label: "summit.network-connectivity")

    public init() {}

    deinit { stop() }

    public var isRunning: Bool { state.withLock { $0.monitor != nil } }

    public func start() {
        state.withLock { state in
            guard state.monitor == nil else { return }
            let monitor = NWPathMonitor()
            monitor.pathUpdateHandler = { [weak self] path in self?.receive(online: path.status == .satisfied) }
            state.monitor = monitor
            monitor.start(queue: queue)
        }
    }

    public func stop() {
        let (monitor, listeners) = state.withLock { state in
            let taken = (state.monitor, Array(state.listeners.values))
            state.monitor = nil
            state.online = nil
            state.listeners = [:]
            return taken
        }
        monitor?.cancel()
        listeners.forEach { $0.finish() }
    }

    public func isOnline() async -> Bool {
        state.withLock { state in
            state.online ?? (state.monitor?.currentPath.status == .satisfied)
        }
    }

    /// Online (true) / offline (false) changes. A new stream starts with the current state when it is known,
    /// then yields only real changes. It ends on `stop()` or when the consumer cancels.
    public func changes() -> AsyncStream<Bool> {
        let (stream, continuation) = AsyncStream<Bool>.makeStream(bufferingPolicy: .bufferingNewest(1))
        let id = UUID()
        continuation.onTermination = { [weak self] _ in
            self?.state.withLock { state in _ = state.listeners.removeValue(forKey: id) }
        }
        // Register and yield under the lock, so an update cannot slip in between and arrive out of order.
        state.withLock { state in
            state.listeners[id] = continuation
            if let online = state.online { continuation.yield(online) }
        }
        return stream
    }

    /// A path update. Internal so tests can drive it without a real network change.
    func receive(online: Bool) {
        state.withLock { state in
            guard state.online != online else { return }
            state.online = online
            state.listeners.values.forEach { $0.yield(online) }
        }
    }
}

extension NetworkConnectivity {
    /// How often `flushOnReconnect` retries pending reports while the path stays up.
    public static let defaultRetryInterval: Duration = .seconds(60)

    /// Calls `outbox.flush()` whenever signal is (back) on, including right away if it already is, and, while
    /// reports are still pending, every `retryEvery` as well: on weak mountain signal the path can stay
    /// "satisfied" while requests time out, and then no change would ever come to trigger the next try.
    /// `flush()` itself does nothing offline. Cancel the returned task, or call `stop()`, to end it.
    @discardableResult
    public func flushOnReconnect(_ outbox: ReportOutbox,
                                 retryEvery interval: Duration? = NetworkConnectivity.defaultRetryInterval)
        -> Task<Void, Never> {
        let stream = changes()
        return Task {
            await withTaskGroup(of: Void.self) { group in
                group.addTask {
                    for await online in stream where online {
                        await outbox.flush()
                    }
                }
                if let interval {
                    group.addTask {
                        while !Task.isCancelled {
                            try? await Task.sleep(for: interval)
                            guard !Task.isCancelled else { return }
                            if await !outbox.pending.isEmpty { await outbox.flush() }
                        }
                    }
                }
                // The stream ends on stop() or cancellation; then the retry loop ends too.
                _ = await group.next()
                group.cancelAll()
            }
        }
    }
}
