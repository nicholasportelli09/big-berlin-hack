import Foundation
import SummitCore
import Testing

/// The camera path as the app runs it, on labelled hazard photos: the app's shipped `ios/SummitAssets` (so the
/// `vision.photo_check` switch and `shared/vision_yesno/` as built), `SummitPipeline.assess` (photo check, then the
/// vision interpreter), one photo after another. Scored per photo against `manifest.csv`'s class: exact (the
/// interpreter's hazard is the photo's class), missed (a hazard photo answered with no hazard). Skipped unless
/// SUMMIT_PHOTO_SCORE=1; photos from SUMMIT_HAZARD_PHOTOS (default ~/summit-assets/hazard-photos).
@Suite(.serialized) struct PhotoPathScore {
    static let env = ProcessInfo.processInfo.environment
    static let photos = URL(fileURLWithPath: env["SUMMIT_HAZARD_PHOTOS"] ?? NSHomeDirectory() + "/summit-assets/hazard-photos")
    static let enabled = env["SUMMIT_PHOTO_SCORE"] == "1"
        && FileManager.default.fileExists(atPath: photos.appending(path: "manifest.csv").path)
        && FileManager.default.fileExists(atPath: G6Flow.assets.appending(path: "Config/summit-models.json").path)

    @Test(.enabled(if: enabled))
    func labelledPhotosThroughTheAppsCameraPath() async throws {
        let writable = FileManager.default.temporaryDirectory.appending(path: "summit-photos-\(UUID().uuidString)")
        defer { try? FileManager.default.removeItem(at: writable) }
        let summit = try SummitApp.fromFolder(G6Flow.assets, writableModels: writable, environment: [:])
        let models = try summit.makeModels(environment: [:])
        let demo = FixedLocation(Position(latitude: 45.99064, longitude: 7.70628, elevationM: 2559, headingDeg: 245,
                                          accuracyM: nil, timestamp: Date()))
        let pipeline = try summit.makePipeline(models: models, location: demo)
        let rows = try String(contentsOf: Self.photos.appending(path: "manifest.csv"), encoding: .utf8)
            .split(whereSeparator: \.isNewline).dropFirst()
            .map { $0.split(separator: ",", maxSplits: 2).map(String.init) }
            .filter { $0.count >= 2 }
        var exact = 0, hazardPhotos = 0, missed = 0, total = 0
        var lines: [String] = []
        for row in rows {
            let (file, truth) = (row[0], row[1])
            let start = ContinuousClock.now
            let plan = await pipeline.assess(photo: try Data(contentsOf: Self.photos.appending(path: file)),
                                             said: "check this", goal: nil, cameFrom: nil)
            let ms = G6Flow.ms(since: start)
            let call = plan.steps.first { $0.call.name == "assess_hazards" }?.call
            let hazard = call?["hazard"]?.stringValue ?? "none"
            let level = call?["level"]?.stringValue ?? "-"
            let none = hazard == "none" || level == "none_seen"
            let isHazard = truth != "none"
            // The tool's hazard ids for the photo classes (the yes/no pack's hazardIDs).
            let want = ["serac_icefall": "icefall_serac", "avalanche_debris": "avalanche"][truth] ?? truth
            total += 1
            hazardPhotos += isHazard ? 1 : 0
            exact += (none ? "none" : hazard) == want ? 1 : 0
            missed += isHazard && none ? 1 : 0
            let check = plan.trace.first { $0.stage == "vision_yesno" }?.output ?? "(no yes/no line)"
            lines.append("\((none ? "none" : hazard) == want ? "ok  " : "MISS") \(file): truth \(truth), "
                         + "said \(hazard) \(level) (\(ms) ms); check: \(check.prefix(160))")
        }
        await models.unloadAll()
        let summary = "photo path (\(models.photoCheck(environment: [:]))): exact \(exact)/\(total), "
            + "missed hazards \(missed)/\(hazardPhotos), one row per photo (said: \"check this\")"
        print(([summary] + lines).joined(separator: "\n"))
        let dir = PipelinePaths.repo.appending(path: "ios/SummitCore/.build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try ([summary] + lines).joined(separator: "\n").write(to: dir.appending(path: "photo-path.txt"),
                                                              atomically: true, encoding: .utf8)
        #expect(total > 0)
    }
}
