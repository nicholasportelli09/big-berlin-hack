import SwiftUI

@main
struct SummitApp: App {
    @State private var model = SummitModel(
        engine: EngineSelection.current.engine,
        demo: DemoSettings.position,
        samplePhoto: DemoSettings.photo,
        simulatedEngine: EngineSelection.current.simulated
    )

    var body: some Scene {
        WindowGroup {
            SummitHome(model: model)
                .preferredColorScheme(.dark)
        }
    }
}

/// Demo position (Schwarzsee on the Zermatt map instead of GPS) and the bundled camera photo.
/// Launch arguments win and are remembered, so a later launch from the Home Screen keeps the same mode:
/// `-summit-demo`, `-summit-demo-photo`, `-summit-live` (both off). The Simulator always uses both.
/// Switch them in the app under Map layers -> Demo.
enum DemoSettings {
    static let positionKey = "summit.demoPosition"
    static let photoKey = "summit.samplePhoto"

    static var position: Bool { resolve().position }
    static var photo: Bool { resolve().photo }

    private static func resolve() -> (position: Bool, photo: Bool) {
        let arguments = ProcessInfo.processInfo.arguments
        let defaults = UserDefaults.standard
        if arguments.contains("-summit-live") {
            defaults.set(false, forKey: positionKey)
            defaults.set(false, forKey: photoKey)
        }
        if arguments.contains("-summit-demo") { defaults.set(true, forKey: positionKey) }
        if arguments.contains("-summit-demo-photo") { defaults.set(true, forKey: photoKey) }
        #if targetEnvironment(simulator)
        return (true, true)
        #else
        return (defaults.bool(forKey: positionKey), defaults.bool(forKey: photoKey))
        #endif
    }
}
