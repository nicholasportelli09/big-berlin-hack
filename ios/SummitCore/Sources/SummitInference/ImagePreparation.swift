import Accelerate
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

    /// The picture the yes/no photo check sees, made exactly as its calibration's reference made it after decoding
    /// (Pillow `thumbnail((side, side), LANCZOS)`, Pillow `save(JPEG, quality)`, read back by llama.cpp's
    /// stb_image; see `ReferenceImage`):
    /// - decoded by ImageIO, upright (EXIF orientation applied; the reference's photos had none), no colour
    ///   conversion (Pillow keeps the stored values too);
    /// - a photo more than 4x the target is first shrunk by a whole factor (Pillow's `reducing_gap=2` box reduce;
    ///   ImageIO's downscale stands in for it, so a 12-48 MP camera photo is never decoded at full size);
    /// - Pillow's Lanczos to `longestSide`, the short side rounded as Pillow rounds it; never enlarged;
    /// - JPEG at `jpegQuality` as libjpeg-turbo writes it with Pillow's defaults, decoded as stb_image decodes it.
    public static func yesNoPicture(from data: Data, longestSide: Int, jpegQuality: Int) throws
        -> (width: Int, height: Int, pixels: [UInt8]) {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil), CGImageSourceGetCount(source) > 0,
              let properties = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let width0 = properties[kCGImagePropertyPixelWidth] as? Int,
              let height0 = properties[kCGImagePropertyPixelHeight] as? Int, width0 > 0, height0 > 0 else {
            throw EngineError.generationFailed("could not read the image")
        }
        let longest = max(width0, height0)
        let factor = max(1, longest / longestSide / 2)
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: (longest + factor - 1) / factor,
            kCGImageSourceShouldCacheImmediately: true,
        ]
        guard let upright = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else {
            throw EngineError.generationFailed("could not decode the image")
        }
        // Pillow sizes the thumbnail from the photo itself, before any reduce step (upright here).
        let rotated = ((properties[kCGImagePropertyOrientation] as? Int) ?? 1) >= 5
        let target = thumbnailSize(width: rotated ? height0 : width0, height: rotated ? width0 : height0,
                                   side: longestSide)
        let space = upright.colorSpace.flatMap { $0.model == .rgb ? $0 : nil }
            ?? CGColorSpace(name: CGColorSpace.sRGB) ?? CGColorSpaceCreateDeviceRGB()
        var rgbx = try rgbx(upright, space: space)
        var pixels = [UInt8](repeating: 0, count: upright.width * upright.height * 3)
        let converted = rgbx.withUnsafeMutableBytes { inBytes in
            pixels.withUnsafeMutableBytes { outBytes in
                var src = vImage_Buffer(data: inBytes.baseAddress, height: vImagePixelCount(upright.height),
                                        width: vImagePixelCount(upright.width), rowBytes: upright.width * 4)
                var dst = vImage_Buffer(data: outBytes.baseAddress, height: vImagePixelCount(upright.height),
                                        width: vImagePixelCount(upright.width), rowBytes: upright.width * 3)
                return vImageConvert_RGBA8888toRGB888(&src, &dst, vImage_Flags(kvImageNoFlags))
            }
        }
        guard converted == kvImageNoError else { throw EngineError.generationFailed("could not convert the image") }
        if target != (upright.width, upright.height) {
            pixels = ReferenceImage.pillowLanczos(pixels, width: upright.width, height: upright.height,
                                                  to: target.0, target.1)
        }
        pixels = ReferenceImage.jpegRoundTrip(pixels, width: target.0, height: target.1, quality: jpegQuality)
        return (target.0, target.1, pixels)
    }

    /// Pillow's `Image.thumbnail` size: the long side becomes `side`, the short side the floor or ceiling of its
    /// exact length, whichever keeps the aspect ratio closer (the floor on a tie); never larger than the photo.
    static func thumbnailSize(width: Int, height: Int, side: Int) -> (Int, Int) {
        guard width > side || height > side else { return (width, height) }
        let aspect = Double(width) / Double(height)
        func pick(_ exact: Double, error: (Double) -> Double) -> Int {
            let low = exact.rounded(.down), high = exact.rounded(.up)
            return max(Int(error(high) < error(low) ? high : low), 1)
        }
        if aspect <= 1 {   // portrait or square: the height becomes `side`
            let s = Double(side)
            return (pick(s * aspect) { abs(aspect - $0 / s) }, side)
        }
        let s = Double(side)
        return (side, pick(s / aspect) { $0 == 0 ? 0 : abs(aspect - s / $0) })
    }

    private static func rgbx(_ image: CGImage, space: CGColorSpace) throws -> [UInt8] {
        let width = image.width, height = image.height
        var rgba = [UInt8](repeating: 0, count: width * height * 4)
        let drawn = rgba.withUnsafeMutableBytes { buffer -> Bool in
            guard let context = CGContext(data: buffer.baseAddress, width: width, height: height, bitsPerComponent: 8,
                                          bytesPerRow: width * 4, space: space,
                                          bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return false }
            context.interpolationQuality = .none
            context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
            return true
        }
        guard drawn else { throw EngineError.generationFailed("could not draw the image") }
        return rgba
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
