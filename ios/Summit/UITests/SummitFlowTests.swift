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
        XCTAssertEqual(app.staticTexts["heardTranscript"].label, "You said: Show me the slopes steeper than thirty degrees")
        settle(3)
        snap(app, "06-slope-layer")

        send(app, "Fly to the Hornli hut")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Hörnli hut, '")).firstMatch
            .waitForExistence(timeout: 15))
        settle(4)
        snap(app, "07-fly-to")

        send(app, "Where am I?")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label BEGINSWITH 'Demo position '")).firstMatch
            .waitForExistence(timeout: 10))

        send(app, "Which direction are we facing?")
        XCTAssertTrue(app.staticTexts["245° · south-west"].waitForExistence(timeout: 10))

        send(app, "What's the avalanche danger here?")
        XCTAssertTrue(app.navigationBars["Zermatt avalanche bulletin"].waitForExistence(timeout: 10))
        let here = app.staticTexts["bulletinHere"]
        XCTAssertTrue(here.waitForExistence(timeout: 5))
        XCTAssertTrue(here.label.hasPrefix("Avalanche danger 3, considerable. SLF bulletin from"), here.label)
        settle(1)
        snap(app, "08-bulletin")
        app.navigationBars["Zermatt avalanche bulletin"].buttons["Done"].tap()

        send(app, "Emergency. My friend fell, he's conscious but his leg is broken, we're two people")
        XCTAssertTrue(app.staticTexts["Rescue report"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["swissGrid"].exists)
        XCTAssertEqual(app.buttons["incidentField"].value as? String, "Fall")
        XCTAssertEqual(app.buttons["injuryField"].value as? String, "Leg")
        XCTAssertEqual(app.buttons["casualtiesField"].value as? String, "1")
        XCTAssertEqual(app.buttons["groupField"].value as? String, "2")
        XCTAssertEqual(app.buttons["consciousField"].value as? String, "Yes")
        XCTAssertEqual(app.buttons["breathingField"].value as? String, "Not stated")
        XCTAssertTrue(app.staticTexts["reportSaved"].waitForExistence(timeout: 5))
        settle(1)
        snap(app, "09-rescue-report")

        // Correct a field the model left out: breathing.
        app.buttons["breathingField"].tap()
        app.buttons["Yes"].firstMatch.tap()
        waitUntil("breathing shows Yes") { (app.buttons["breathingField"].value as? String) == "Yes" }

        let script = app.staticTexts["callScript"]
        app.swipeUp()
        XCTAssertTrue(script.waitForExistence(timeout: 5))
        XCTAssertTrue(script.label.contains("Swiss grid east 2 620 781, north 1 093 284."), script.label)
        XCTAssertTrue(script.label.contains("Breathing: yes."), script.label)
        XCTAssertFalse(script.label.contains("{"), script.label)
        settle(1)
        snap(app, "10-what-to-say")
        app.swipeDown()
        app.swipeDown()

        app.buttons["Prepare SMS to 112"].tap()
        XCTAssertTrue(app.navigationBars["SMS draft"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'LV95: E 2 620 781, N 1 093 284'")).firstMatch.exists)
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Breathing: Yes'")).firstMatch.exists)
        snap(app, "11-sms-draft")
    }

    /// Plates and a recording for the launch film: Scripts/film-plates.sh runs this with SUMMIT_FILM_PHOTO set.
    /// Same hero flow at a natural pace, launched with -summit-film (no demo-only labels).
    @MainActor
    func testFilmPlates() throws {
        let environment = ProcessInfo.processInfo.environment
        guard let photo = environment["SUMMIT_FILM_PHOTO"], !photo.isEmpty else {
            throw XCTSkip("Film plates are made by Scripts/film-plates.sh")
        }
        let app = XCUIApplication()
        app.launchArguments = ["-summit-film", "-summit-camera-photo", photo]
            + (environment["SUMMIT_FILM_TAPS"] == "1" ? ["-summit-show-taps"] : [])
        app.launch()
        XCTAssertTrue(app.buttons["North up"].waitForExistence(timeout: 45), "The terrain page never became ready")
        settle(6)
        ask("record-start")
        settle(2)
        snap(app, "a-home")
        settle(1.5)

        app.buttons["openCamera"].tap()
        let shutter = app.buttons["takePhoto"]
        XCTAssertTrue(shutter.waitForExistence(timeout: 10))
        waitUntil("the shutter is enabled") { shutter.isEnabled }
        XCTAssertTrue(app.staticTexts["Frame the terrain ahead"].exists)
        settle(1.5)
        snap(app, "b-camera")
        settle(1)

        shutter.tap()
        XCTAssertTrue(app.staticTexts["Checking photo offline…"].waitForExistence(timeout: 5))
        settle(0.8)
        XCTAssertTrue(app.staticTexts["Checking photo offline…"].exists, "The check ended before the plate")
        snap(app, "c-checking")

        let title = app.staticTexts["hazardTitle"]
        XCTAssertTrue(title.waitForExistence(timeout: 20))
        XCTAssertFalse(app.staticTexts["Demo assessment"].exists)
        settle(2)
        snap(app, "d-result")
        settle(1.5)

        app.buttons["goAround"].tap()
        XCTAssertTrue(app.staticTexts["suggestedRoute"].waitForExistence(timeout: 30))
        settle(4.5)
        snap(app, "e-detour")
        settle(2)
        ask("record-stop")
    }

    // MARK: - Helpers

    /// Asks the script watching SUMMIT_SCREENSHOT_DIR for something (`record-start`, `record-stop`) and waits
    /// until it is done.
    private func ask(_ request: String) {
        guard let directory = ProcessInfo.processInfo.environment["SUMMIT_SCREENSHOT_DIR"], !directory.isEmpty else { return }
        let file = URL(fileURLWithPath: directory, isDirectory: true).appendingPathComponent("\(request).request")
        try? Data().write(to: file)
        let deadline = Date.now.addingTimeInterval(8)
        while FileManager.default.fileExists(atPath: file.path), Date.now < deadline { settle(0.05) }
        try? FileManager.default.removeItem(at: file)
    }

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
