import XCTest

/// Walks the demo in the Simulator (demo position, bundled camera photo, scripted engine) and saves a
/// screenshot per step. Run: `Scripts/simulator-walkthrough.sh` (screenshots land in `out/simulator/`).
final class SummitFlowTests: XCTestCase {
    override func setUp() {
        continueAfterFailure = false
    }

    /// The launch film's hero flow: camera -> offline check -> possible crevasse -> Go around -> detour on the map.
    @MainActor
    func testCameraHazardDrawsDetour() {
        let app = launch()
        snap(app, "01-home")

        app.buttons["openCamera"].tap()
        let shutter = app.buttons["takePhoto"]
        XCTAssertTrue(shutter.waitForExistence(timeout: 10))
        waitUntil("the shutter is enabled") { shutter.isEnabled }
        snap(app, "02-camera")

        shutter.tap()
        XCTAssertTrue(app.staticTexts["Checking photo offline…"].waitForExistence(timeout: 5))
        snap(app, "03-checking")

        let title = app.staticTexts["hazardTitle"]
        XCTAssertTrue(title.waitForExistence(timeout: 20))
        XCTAssertEqual(title.label, "Possible crevasse")
        XCTAssertTrue(app.staticTexts["Possible hidden crevasse · snow bridge"].exists)
        XCTAssertTrue(app.staticTexts["Check conditions before proceeding."].exists)
        settle(2)
        snap(app, "04-result")

        app.buttons["goAround"].tap()
        XCTAssertTrue(app.staticTexts["suggestedRoute"].waitForExistence(timeout: 30))
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label BEGINSWITH 'Hörnli hut · '")).firstMatch.exists)
        settle(4)
        snap(app, "05-detour")
    }

    /// Typed commands through the engine: a layer, a flight, the bulletin, then an emergency report and its SMS draft.
    @MainActor
    func testCommandsAndRescueReport() {
        let app = launch()

        send(app, "Show me the slopes steeper than thirty degrees")
        XCTAssertTrue(app.buttons["Dismiss answer"].waitForExistence(timeout: 15))
        settle(3)
        snap(app, "06-slope-layer")

        send(app, "Fly to the Hornli hut")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Hörnli hut'")).firstMatch
            .waitForExistence(timeout: 15))
        settle(4)
        snap(app, "07-fly-to")

        send(app, "What's the avalanche danger here?")
        XCTAssertTrue(app.navigationBars["Zermatt avalanche bulletin"].waitForExistence(timeout: 10))
        settle(1)
        snap(app, "08-bulletin")
        app.navigationBars["Zermatt avalanche bulletin"].buttons["Done"].tap()

        send(app, "Emergency. My friend fell, he's conscious but his leg is broken, we're two people")
        XCTAssertTrue(app.staticTexts["Rescue report"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["swissGrid"].exists)
        XCTAssertTrue(app.staticTexts["Fall"].exists)
        XCTAssertTrue(app.staticTexts["Leg"].exists)
        settle(1)
        snap(app, "09-rescue-report")

        app.buttons["Prepare SMS to 112"].tap()
        XCTAssertTrue(app.navigationBars["SMS draft"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'LV95: E 2'")).firstMatch.exists)
        snap(app, "10-sms-draft")
    }

    // MARK: - Helpers

    @MainActor
    private func launch() -> XCUIApplication {
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.buttons["North up"].waitForExistence(timeout: 45), "The terrain page never became ready")
        settle(4)
        return app
    }

    @MainActor
    private func send(_ app: XCUIApplication, _ command: String) {
        let field = app.textFields["commandInput"]
        XCTAssertTrue(field.waitForExistence(timeout: 10))
        field.tap()
        waitUntil("the command field has keyboard focus") {
            (field.value(forKey: "hasKeyboardFocus") as? Bool) == true
        }
        field.typeText(command)
        waitUntil("the command is typed (field shows '\(field.value as? String ?? "nil")')") {
            (field.value as? String) == command
        }
        app.buttons["Send command"].tap()
    }

    @MainActor
    private func waitUntil(_ what: String, timeout: TimeInterval = 10, _ condition: @escaping () -> Bool) {
        let deadline = Date.now.addingTimeInterval(timeout)
        while !condition() {
            XCTAssertLessThan(Date.now, deadline, "Timed out waiting until \(what)")
            settle(0.2)
        }
    }

    private func settle(_ seconds: TimeInterval) {
        _ = XCTWaiter.wait(for: [XCTestExpectation(description: "settle")], timeout: seconds)
    }

    /// Attaches a screenshot to the test result. With SUMMIT_SCREENSHOT_DIR set (xcodebuild:
    /// TEST_RUNNER_SUMMIT_SCREENSHOT_DIR) it also asks Scripts/simulator-walkthrough.sh for a `simctl io screenshot`
    /// by writing `<name>.request` and waiting until the script removes it. XCUIScreen captures come out dimmed,
    /// so they are only the fallback when no script is watching.
    @MainActor
    private func snap(_ app: XCUIApplication, _ name: String) {
        let shot = XCUIScreen.main.screenshot()
        let attachment = XCTAttachment(screenshot: shot)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
        guard let directory = ProcessInfo.processInfo.environment["SUMMIT_SCREENSHOT_DIR"], !directory.isEmpty else { return }
        let folder = URL(fileURLWithPath: directory, isDirectory: true)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let request = folder.appendingPathComponent("\(name).request")
        try? Data().write(to: request)
        let deadline = Date.now.addingTimeInterval(8)
        while FileManager.default.fileExists(atPath: request.path), Date.now < deadline { settle(0.05) }
        if FileManager.default.fileExists(atPath: request.path) {
            try? FileManager.default.removeItem(at: request)
            try? shot.pngRepresentation.write(to: folder.appendingPathComponent("\(name).png"))
        }
    }
}
