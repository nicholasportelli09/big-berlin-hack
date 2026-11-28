import Foundation
import SummitContract

/// Position, elevation and compass heading. Agent 3 builds the CoreLocation one (GPS works without signal;
/// heading from `CLHeading`); tests and the simulator use `FixedLocation`.
public protocol LocationProvider: Sendable {
    func current() async throws -> Position
}

public struct FixedLocation: LocationProvider {
    public let position: Position
    public init(_ position: Position) { self.position = position }
    public func current() async throws -> Position { position }

    /// Near the Hörnli hut, facing the Matterhorn (south-west): the demo spot.
    public static let hornliHut = FixedLocation(Position(latitude: 45.98214, longitude: 7.67695, elevationM: 3261,
                                                         headingDeg: 225, accuracyM: 5,
                                                         timestamp: Date(timeIntervalSince1970: 1_795_000_000)))
}
