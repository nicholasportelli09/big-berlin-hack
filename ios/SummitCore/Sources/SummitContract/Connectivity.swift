import Foundation

/// Is there a network right now? Online-only features (Gradium API, Tavily, Vonage) ask this first and fall back
/// to the offline path when it says no. The app gives an `NWPathMonitor`-backed one; tests use `FixedConnectivity`.
public protocol Connectivity: Sendable {
    func isOnline() async -> Bool
}

public struct FixedConnectivity: Connectivity {
    public let online: Bool
    public init(online: Bool) { self.online = online }
    public func isOnline() async -> Bool { online }
}
