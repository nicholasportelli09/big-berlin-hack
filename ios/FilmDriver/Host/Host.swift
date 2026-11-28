import SwiftUI

/// Only here because a UI-test bundle needs a host app; the tests drive app.summit.alpine by bundle id.
@main
struct FilmDriverHost: App {
    var body: some Scene { WindowGroup { Text("SUMMIT film driver") } }
}
