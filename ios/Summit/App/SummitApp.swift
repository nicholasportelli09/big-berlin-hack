// Summit: an offline voice assistant for alpine terrain. The 3D map is the bundled terrain page in a web view;
// every control and screen on top of it is SwiftUI (context/DECISIONS.md, 28 Nov).

import SwiftUI

@main
struct SummitApp: App {
    @StateObject private var state = AppState()

    init() {
        Brand.registerFonts()
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .overlay { IntroCover() } // the opening animation, on every launch
                .environmentObject(state)
                .preferredColorScheme(.light)
        }
    }
}
