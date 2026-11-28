import SwiftUI

@main
struct SummitApp: App {
    @State private var model = SummitModel(
        engine: EngineSelection.engine,
        demo: Self.demo,
        simulatedEngine: EngineSelection.simulated
    )

    private static var demo: Bool {
        #if targetEnvironment(simulator)
        true
        #else
        ProcessInfo.processInfo.arguments.contains("-summit-demo")
        #endif
    }

    var body: some Scene {
        WindowGroup {
            SummitHome(model: model)
                .preferredColorScheme(.dark)
        }
    }
}
