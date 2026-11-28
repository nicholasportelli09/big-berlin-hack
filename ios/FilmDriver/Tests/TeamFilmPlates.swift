import XCTest

/// Drives the team's app (app.summit.alpine, Liquid Glass UI on main) through the camera hazard flow in one take.
/// The host script watches FILM_OUT: `<name>.request` -> `simctl io screenshot <name>.png`; `record-start` /
/// `record-stop` -> `simctl io recordVideo hero.mp4`.
final class TeamFilmPlates: XCTestCase {
    override func setUp() { continueAfterFailure = false }

    @MainActor
    func testCameraFlowPlates() throws {
        let environment = ProcessInfo.processInfo.environment
        let app = XCUIApplication(bundleIdentifier: "app.summit.alpine")
        app.launchArguments = ["-film-check-seconds", environment["FILM_CHECK_SECONDS"] ?? "4"]
        if let photo = environment["FILM_CAMERA_PHOTO"], !photo.isEmpty {
            app.launchArguments += ["-film-camera-photo", photo]
        }
        app.launch()

        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let allow = springboard.buttons["Allow While Using App"]
        if allow.waitForExistence(timeout: 6) { allow.tap() }

        let camera = app.buttons["Camera hazard check"]
        XCTAssertTrue(camera.waitForExistence(timeout: 60))
        // The bulletin line arrives with the map page's "ready": wait for it, then let the terrain finish drawing.
        let bulletin = app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'level'")).firstMatch
        XCTAssertTrue(bulletin.waitForExistence(timeout: 90), "The map page never sent its bulletin")
        settle(Double(environment["FILM_MAP_SECONDS"] ?? "9") ?? 9)

        ask("record-start")
        settle(2)
        ask("01-home")
        settle(1.5)

        camera.tap()
        let shutter = app.buttons["Take the photo"]
        XCTAssertTrue(shutter.waitForExistence(timeout: 10))
        settle(1.5)
        ask("02-viewfinder")
        settle(1.2)

        shutter.tap()
        let checking = app.staticTexts["Checking on this phone…"]
        XCTAssertTrue(checking.waitForExistence(timeout: 5))
        settle(0.6)
        XCTAssertTrue(checking.exists, "The check ended before the plate")
        ask("03-checking")

        let showOnMap = app.buttons["Show on map"]
        XCTAssertTrue(showOnMap.waitForExistence(timeout: 30))
        settle(2.5)
        ask("04-result")
        settle(2)

        showOnMap.tap()
        // Under load the tap can land before the card settles: tap again until the camera screen has closed.
        let again = app.buttons["Check again"]
        for _ in 0..<4 where !waitUntilGone(again, timeout: 8) { if showOnMap.exists { showOnMap.tap() } }
        XCTAssertFalse(again.exists, "The camera screen did not close")
        let card = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Possible crevasse ahead'")).firstMatch
        XCTAssertTrue(card.waitForExistence(timeout: 20))
        settle(4.5)
        ask("05-detour")
        settle(1.5)

        // The team app's "suggested route": the traced lines in the answer sheet's Routes pane.
        card.tap()
        XCTAssertTrue(app.staticTexts["You to Hörnli hut"].waitForExistence(timeout: 20), "The Routes pane did not open")
        settle(2.5)
        ask("06-route-options")
        save(app.debugDescription, as: "tree-route-options.txt")
        settle(2)
        ask("record-stop")
    }

    private func waitUntilGone(_ element: XCUIElement, timeout: TimeInterval) -> Bool {
        let deadline = Date.now.addingTimeInterval(timeout)
        while element.exists, Date.now < deadline { settle(0.25) }
        return !element.exists
    }

    private func settle(_ seconds: TimeInterval) {
        _ = XCTWaiter.wait(for: [XCTestExpectation(description: "settle")], timeout: seconds)
    }

    private func save(_ text: String, as name: String) {
        guard let folder = ProcessInfo.processInfo.environment["FILM_OUT"], !folder.isEmpty else { return }
        try? text.write(to: URL(fileURLWithPath: folder).appendingPathComponent(name), atomically: true, encoding: .utf8)
    }

    /// Writes `<request>.request` into FILM_OUT and waits until the host script has handled it.
    private func ask(_ request: String) {
        guard let folder = ProcessInfo.processInfo.environment["FILM_OUT"], !folder.isEmpty else { return }
        let file = URL(fileURLWithPath: folder).appendingPathComponent("\(request).request")
        try? Data().write(to: file)
        let deadline = Date.now.addingTimeInterval(10)
        while FileManager.default.fileExists(atPath: file.path), Date.now < deadline { settle(0.05) }
        try? FileManager.default.removeItem(at: file)
    }
}
