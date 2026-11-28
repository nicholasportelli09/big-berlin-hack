import Foundation
import SummitContract
import SummitInference

/// Where the repo, the config and the model files are for real-model tests.
enum Paths {
    /// ios/SummitCore/Tests/<target>/Paths.swift -> repo root.
    static let repo = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
    static let package = repo.appending(path: "ios/SummitCore")
    static let resources = SummitResources(root: repo)
    static let models = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SUMMIT_MODELS_DIR"]
        ?? NSHomeDirectory() + "/summit-assets/models/summit")
    static let config = try! ModelConfig.load(from: package.appending(path: "Config/summit-models.json"))
    static let store = ModelStore(directory: models, config: config)

    static func present(_ artifact: String) -> Bool { (try? store.status(of: artifact)) == .present }
    static func exists(_ relative: String) -> Bool {
        FileManager.default.fileExists(atPath: models.appending(path: relative).path)
    }
    static func fixture(_ name: String) -> URL {
        package.appending(path: "Tests/SummitCoreTests/Fixtures/\(name)")
    }

    /// Keeps each engine's latest report next to the build (`.build/engine-reports/<engine>.txt`).
    static func save(_ text: String, as engine: String) throws {
        let dir = package.appending(path: ".build/engine-reports")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try text.write(to: dir.appending(path: "\(engine).txt"), atomically: true, encoding: .utf8)
    }
}

import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

/// A full-size iPhone-style photo: 4032x3024 HEIC with EXIF orientation 6.
enum PhotoFixture {
    static func heic() throws -> Data {
        let jpeg = try Data(contentsOf: Paths.fixture("crevasse.jpg"))
        guard let source = CGImageSourceCreateWithData(jpeg as CFData, nil),
              let small = CGImageSourceCreateImageAtIndex(source, 0, nil),
              let context = CGContext(data: nil, width: 4032, height: 3024, bitsPerComponent: 8, bytesPerRow: 0,
                                      space: CGColorSpaceCreateDeviceRGB(),
                                      bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        context.draw(small, in: CGRect(x: 0, y: 0, width: 4032, height: 3024))
        let out = NSMutableData()
        guard let big = context.makeImage(),
              let destination = CGImageDestinationCreateWithData(out, UTType.heic.identifier as CFString, 1, nil)
        else { throw CocoaError(.fileWriteUnknown) }
        CGImageDestinationAddImage(destination, big, [kCGImagePropertyOrientation: 6] as CFDictionary)
        guard CGImageDestinationFinalize(destination) else { throw CocoaError(.fileWriteUnknown) }
        return out as Data
    }
}
