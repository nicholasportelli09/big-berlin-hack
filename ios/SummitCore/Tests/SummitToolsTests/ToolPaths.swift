import Foundation
import SummitContract
import SummitTools

/// The repo's region data, and the knowledge packs: `data/content` when merged into main, else the snapshot of
/// `lane/content` in `SUMMIT_CONTENT_DIR` (default ~/summit-assets/content-snapshot/data/content).
enum ToolPaths {
    static let repo = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
    static let content: URL = {
        let inRepo = repo.appending(path: "data/content")
        if FileManager.default.fileExists(atPath: inRepo.appending(path: "hazards/hazards.json").path) { return inRepo }
        return URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_CONTENT_DIR"]
            ?? NSHomeDirectory() + "/summit-assets/content-snapshot/data/content")
    }()
    static let resources = SummitResources(root: repo, contentDirectory: content)
    static let hasContent = FileManager.default.fileExists(atPath: content.appending(path: "hazards/hazards.json").path)
    static let data = RegionData(resources: resources)
    /// A fixed moment inside the stored bulletin's validity, so tests do not depend on today's date.
    static func context(at position: Position = FixedLocation.hornliHut.position, now: Date = Date()) -> ToolContext {
        ToolContext(resources: resources, location: FixedLocation(position), now: { now }, data: data)
    }
}
