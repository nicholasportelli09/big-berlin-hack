import CoreGraphics
import Foundation
import ImageIO

/// Turns camera bytes into the picture both engines see, so they see the same one:
/// - decodes anything ImageIO reads, including HEIC (the iPhone camera's default) and JPEG/PNG;
/// - applies the EXIF orientation (a portrait photo reaches the model upright);
/// - scales the long side down to `maxPixelSize` (a 12-48 MP photo would otherwise be ~4,000 image tokens,
///   more than the whole context). 1024 px (~770 tokens at Qwen3.5's 32 px per token) is the size of the team's
///   hazard test photos, which the describer was measured on; at 768 px the base describer started repeating
///   itself on the team's crevasse photo, which it described cleanly at 1024 px.
public enum ImagePreparation {
    public static let defaultMaxPixelSize = 1024

    public static func cgImage(from data: Data, maxPixelSize: Int = defaultMaxPixelSize) throws -> CGImage {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil), CGImageSourceGetCount(source) > 0 else {
            throw EngineError.generationFailed("could not read the image")
        }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: maxPixelSize,
            kCGImageSourceShouldCacheImmediately: true,
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else {
            throw EngineError.generationFailed("could not decode the image")
        }
        return image
    }

    /// Packed 8-bit RGB pixels, row by row (what llama.cpp's `mtmd_bitmap_init` takes).
    public static func rgb(_ image: CGImage) throws -> (width: Int, height: Int, pixels: [UInt8]) {
        let width = image.width, height = image.height
        var rgba = [UInt8](repeating: 0, count: width * height * 4)
        let drawn = rgba.withUnsafeMutableBytes { buffer -> Bool in
            guard let context = CGContext(data: buffer.baseAddress, width: width, height: height, bitsPerComponent: 8,
                                          bytesPerRow: width * 4, space: CGColorSpaceCreateDeviceRGB(),
                                          bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return false }
            context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
            return true
        }
        guard drawn else { throw EngineError.generationFailed("could not draw the image") }
        var rgb = [UInt8](repeating: 0, count: width * height * 3)
        for i in 0..<(width * height) {
            rgb[i * 3] = rgba[i * 4]; rgb[i * 3 + 1] = rgba[i * 4 + 1]; rgb[i * 3 + 2] = rgba[i * 4 + 2]
        }
        return (width, height, rgb)
    }
}
