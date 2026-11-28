import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

// Renders the SUMMIT app icon: two peaks (the larger one with the Matterhorn's bent summit) in the brand cyan
// over the dark ink of the app, with a dashed route line. Usage: swift render-icon.swift <out.png>
let size = 1024
let s = CGFloat(size)
let space = CGColorSpace(name: CGColorSpace.sRGB)!
let context = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                        bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
// Draw with y pointing down, like the screen.
context.translateBy(x: 0, y: s)
context.scaleBy(x: 1, y: -1)

func color(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1) -> CGColor {
    CGColor(colorSpace: space, components: [r, g, b, a])!
}
func point(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x * s, y: y * s) }

// Background: the app's ink, a little lighter at the top like the map's sky.
let background = CGGradient(colorsSpace: space,
                            colors: [color(0.07, 0.13, 0.19), color(0.02, 0.05, 0.08)] as CFArray,
                            locations: [0, 1])!
context.drawLinearGradient(background, start: point(0.5, 0), end: point(0.5, 1), options: [])

let ice = color(0.50, 0.89, 1.0)

// Back peak (left, smaller).
let back = CGMutablePath()
back.move(to: point(0.10, 0.74))
back.addLine(to: point(0.33, 0.47))
back.addLine(to: point(0.434, 0.574))
// Main peak: east face, bent summit, steep north face.
let main = CGMutablePath()
main.move(to: point(0.36, 0.74))
main.addLine(to: point(0.555, 0.30))
main.addLine(to: point(0.60, 0.23))
main.addLine(to: point(0.635, 0.27))
main.addLine(to: point(0.90, 0.74))

// Soft fill under the main peak.
context.saveGState()
let fill = CGMutablePath()
fill.addPath(main)
fill.closeSubpath()
context.addPath(fill)
context.clip()
let glow = CGGradient(colorsSpace: space,
                      colors: [color(0.50, 0.89, 1.0, 0.30), color(0.50, 0.89, 1.0, 0.02)] as CFArray,
                      locations: [0, 1])!
context.drawLinearGradient(glow, start: point(0.6, 0.23), end: point(0.6, 0.74), options: [])
context.restoreGState()

context.setLineCap(.round)
context.setLineJoin(.round)
context.setStrokeColor(ice)
context.setLineWidth(0.038 * s)
context.addPath(back)
context.strokePath()
context.addPath(main)
context.strokePath()

// Snow line on the main peak.
context.setLineWidth(0.022 * s)
context.setStrokeColor(color(0.50, 0.89, 1.0, 0.75))
context.move(to: point(0.515, 0.39))
context.addLine(to: point(0.575, 0.355))
context.addLine(to: point(0.62, 0.40))
context.addLine(to: point(0.69, 0.375))
context.strokePath()

// Dashed route along the foot of the peaks.
context.setLineWidth(0.02 * s)
context.setStrokeColor(color(1, 1, 1, 0.85))
context.setLineDash(phase: 0, lengths: [0.035 * s, 0.03 * s])
context.move(to: point(0.16, 0.86))
context.addCurve(to: point(0.84, 0.82), control1: point(0.38, 0.80), control2: point(0.60, 0.90))
context.strokePath()

let image = context.makeImage()!
let url = URL(fileURLWithPath: CommandLine.arguments[1])
let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(destination, image, nil)
precondition(CGImageDestinationFinalize(destination))
print("wrote \(url.path)")
