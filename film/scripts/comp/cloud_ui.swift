// SUMMIT film: crisp screen frames for the fictional, unbranded "Cloud Assistant" (shots 03 and 04), drawn at the
// phone's native 1206 x 2622 px (iPhone 16 Pro class, 3x) so the 3D phone can show them sharp.
// Timing matches the animatic (film/HANDOFF.md section 3):
//   03 (36 f): last letters typed 0-12, sent at 14 (bubble rises), spinner from 18
//   04 (48 f): error lands 0-3, "Try again" pressed 17-18, spinner 19-28, the same error 29-47
// Also writes cloud_error.png (the final error state, used for the app switch in 06).
// Run: swift film/scripts/comp/cloud_ui.swift ~/summit-assets/film/ui-cloud
import AppKit
import CoreGraphics

let W = 1206, H = 2622
let S: CGFloat = 3.0   // px per pt
let outDir = CommandLine.arguments.count > 1 ? CommandLine.arguments[1]
    : (NSHomeDirectory() + "/summit-assets/film/ui-cloud")

func rgb(_ hex: UInt32, _ a: CGFloat = 1) -> NSColor {
    NSColor(srgbRed: CGFloat((hex >> 16) & 255) / 255, green: CGFloat((hex >> 8) & 255) / 255,
            blue: CGFloat(hex & 255) / 255, alpha: a)
}

let bgTop = rgb(0x2C2733), bgBottom = rgb(0x26222D)
let ink = rgb(0xECE7F1), inkDim = rgb(0xA79FB0)
let bubble = rgb(0x7B6390), bubbleText = rgb(0xFFFFFF)
let line = rgb(0xFFFFFF, 0.13)
let panelFill = rgb(0xFFFFFF, 0.035), panelStroke = rgb(0xFFFFFF, 0.16)
let button = rgb(0xCBBDE0), buttonText = rgb(0x2A2531)
let lavender = rgb(0xA58CD2)

func font(_ pt: CGFloat, _ w: NSFont.Weight) -> NSFont { NSFont.systemFont(ofSize: pt * S, weight: w) }

func render(_ path: String, _ body: (CGContext) -> Void) {
    let cs = CGColorSpace(name: CGColorSpace.sRGB)!
    let cg = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0, space: cs,
                       bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    cg.translateBy(x: 0, y: CGFloat(H))
    cg.scaleBy(x: 1, y: -1)
    let ns = NSGraphicsContext(cgContext: cg, flipped: true)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ns
    body(cg)
    NSGraphicsContext.restoreGraphicsState()
    let img = cg.makeImage()!
    let rep = NSBitmapImageRep(cgImage: img)
    try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: path))
}

func fill(_ cg: CGContext, _ r: CGRect, _ c: NSColor, radius: CGFloat = 0) {
    cg.setFillColor(c.cgColor)
    cg.addPath(CGPath(roundedRect: r, cornerWidth: radius, cornerHeight: radius, transform: nil))
    cg.fillPath()
}

func stroke(_ cg: CGContext, _ r: CGRect, _ c: NSColor, radius: CGFloat, width: CGFloat) {
    cg.setStrokeColor(c.cgColor)
    cg.setLineWidth(width)
    cg.addPath(CGPath(roundedRect: r.insetBy(dx: width / 2, dy: width / 2), cornerWidth: radius, cornerHeight: radius, transform: nil))
    cg.strokePath()
}

/// Draw text with its baseline at y (px), left x or centred on cx.
@discardableResult
func text(_ s: String, _ f: NSFont, _ c: NSColor, x: CGFloat? = nil, cx: CGFloat? = nil, baseline: CGFloat,
          alpha: CGFloat = 1) -> CGFloat {
    let a = NSAttributedString(string: s, attributes: [.font: f, .foregroundColor: c.withAlphaComponent(c.alphaComponent * alpha)])
    let w = a.size().width
    let left = x ?? ((cx ?? 0) - w / 2)
    a.draw(at: CGPoint(x: left, y: baseline - f.ascender))
    return w
}

func background(_ cg: CGContext) {
    let g = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB)!,
                       colors: [bgTop.cgColor, bgBottom.cgColor] as CFArray, locations: [0, 1])!
    cg.drawLinearGradient(g, start: .zero, end: CGPoint(x: 0, y: CGFloat(H)), options: [])
}

/// Dark-mode status bar in the same places as the real app's plates: time, no-signal dots, dimmed Wi-Fi, battery,
/// and the Dynamic Island.
func statusBar(_ cg: CGContext) {
    fill(cg, CGRect(x: 415, y: 42, width: 376, height: 110), .black, radius: 55)
    text("16:47", font(17, .semibold), .white, x: 156, baseline: 116)
    for i in 0..<4 {   // no service
        fill(cg, CGRect(x: 872 + CGFloat(i) * 17, y: 96, width: 10, height: 10), rgb(0xFFFFFF, 0.38), radius: 5)
    }
    cg.setStrokeColor(rgb(0xFFFFFF, 0.36).cgColor)   // dimmed Wi-Fi
    cg.setLineWidth(6.5)
    cg.setLineCap(.round)
    let wc = CGPoint(x: 978, y: 113)
    for r: CGFloat in [14, 25, 36] {
        cg.addArc(center: wc, radius: r, startAngle: .pi * 1.25, endAngle: .pi * 1.75, clockwise: false)
        cg.strokePath()
    }
    fill(cg, CGRect(x: wc.x - 4.5, y: wc.y - 6, width: 9, height: 9), rgb(0xFFFFFF, 0.36), radius: 4.5)
    stroke(cg, CGRect(x: 1020, y: 85, width: 72, height: 34), rgb(0xFFFFFF, 0.5), radius: 10, width: 3.2)
    fill(cg, CGRect(x: 1026, y: 91, width: 54, height: 22), .white, radius: 5.5)
    fill(cg, CGRect(x: 1095, y: 96, width: 6, height: 12), rgb(0xFFFFFF, 0.5), radius: 3)
}

func header(_ cg: CGContext) {
    text("Cloud Assistant", font(20, .semibold), ink, cx: CGFloat(W) / 2, baseline: 318)
    fill(cg, CGRect(x: 48, y: 384, width: CGFloat(W) - 96, height: 3), line)
}

func homeIndicator(_ cg: CGContext) {
    fill(cg, CGRect(x: CGFloat(W) / 2 - 201, y: CGFloat(H) - 40, width: 402, height: 15), rgb(0xFFFFFF, 0.62), radius: 7.5)
}

let question = "Can I cross here?"
let bubbleFont = font(17, .regular)

func bubbleRect() -> CGRect {
    let w = NSAttributedString(string: question, attributes: [.font: bubbleFont]).size().width
    let bw = w + 2 * 16 * S, bh: CGFloat = 44 * S
    return CGRect(x: CGFloat(W) - 16 * S - bw, y: 160 * S, width: bw, height: bh)
}

func drawBubble(_ cg: CGContext, alpha: CGFloat = 1, dy: CGFloat = 0, scale: CGFloat = 1) {
    var r = bubbleRect()
    r = r.offsetBy(dx: 0, dy: dy)
    cg.saveGState()
    cg.setAlpha(alpha)
    cg.translateBy(x: r.maxX, y: r.maxY)
    cg.scaleBy(x: scale, y: scale)
    cg.translateBy(x: -r.maxX, y: -r.maxY)
    fill(cg, r, bubble, radius: 20 * S)
    // tail
    cg.setFillColor(bubble.cgColor)
    cg.move(to: CGPoint(x: r.maxX - 14 * S, y: r.maxY - 12 * S))
    cg.addQuadCurve(to: CGPoint(x: r.maxX + 5 * S, y: r.maxY + 1 * S), control: CGPoint(x: r.maxX - 2 * S, y: r.maxY - 2 * S))
    cg.addQuadCurve(to: CGPoint(x: r.maxX - 22 * S, y: r.maxY - 2 * S), control: CGPoint(x: r.maxX - 10 * S, y: r.maxY + 2 * S))
    cg.fillPath()
    text(question, bubbleFont, bubbleText, x: r.minX + 16 * S, baseline: r.minY + 29 * S)
    cg.restoreGState()
}

func spinner(_ cg: CGContext, center: CGPoint, rot: CGFloat, alpha: CGFloat) {
    let n = 8, r: CGFloat = 15 * S
    cg.setLineCap(.round)
    cg.setLineWidth(2.6 * S)
    for k in 0..<n {
        let a0 = rot + CGFloat(k) * 2 * .pi / CGFloat(n)
        let op = 0.25 + 0.75 * CGFloat(k) / CGFloat(n - 1)
        cg.setStrokeColor(rgb(0xD8D2DE, op * alpha).cgColor)
        cg.addArc(center: center, radius: r, startAngle: a0, endAngle: a0 + 0.42, clockwise: false)
        cg.strokePath()
    }
}

let spinnerCenter = CGPoint(x: CGFloat(W) / 2, y: 160 * S + 44 * S + 48 * S)

func inputField(_ cg: CGContext, typed: String, caret: Bool) {
    let r = CGRect(x: 16 * S, y: 794 * S, width: CGFloat(W) - 32 * S, height: 48 * S)
    fill(cg, r, rgb(0xFFFFFF, 0.07), radius: 24 * S)
    stroke(cg, r, rgb(0xFFFFFF, 0.16), radius: 24 * S, width: 3)
    let f = font(17, .regular)
    if typed.isEmpty {
        text("Message", f, inkDim, x: r.minX + 18 * S, baseline: r.minY + 31 * S)
    } else {
        let w = text(typed, f, .white, x: r.minX + 18 * S, baseline: r.minY + 31 * S)
        if caret { fill(cg, CGRect(x: r.minX + 18 * S + w + 4, y: r.minY + 12 * S, width: 6, height: 24 * S), lavender, radius: 3) }
        // send button
        fill(cg, CGRect(x: r.maxX - 42 * S, y: r.minY + 7 * S, width: 34 * S, height: 34 * S), lavender, radius: 17 * S)
        cg.setStrokeColor(rgb(0x2A2531).cgColor)
        cg.setLineWidth(3 * S)
        cg.setLineCap(.round)
        let c = CGPoint(x: r.maxX - 25 * S, y: r.minY + 24 * S)
        cg.move(to: CGPoint(x: c.x, y: c.y + 8 * S)); cg.addLine(to: CGPoint(x: c.x, y: c.y - 8 * S))
        cg.move(to: CGPoint(x: c.x - 7 * S, y: c.y - 1 * S)); cg.addLine(to: CGPoint(x: c.x, y: c.y - 8 * S))
        cg.addLine(to: CGPoint(x: c.x + 7 * S, y: c.y - 1 * S))
        cg.strokePath()
    }
}

func errorPanel(_ cg: CGContext, alpha: CGFloat, dy: CGFloat, pressed: Bool) {
    let top = 160 * S + 44 * S + 30 * S + dy
    cg.saveGState()
    cg.setAlpha(alpha)
    fill(cg, CGRect(x: 48, y: top - 30 * S / 2, width: CGFloat(W) - 96, height: 3), line)
    let r = CGRect(x: 16 * S, y: top, width: CGFloat(W) - 32 * S, height: 150 * S)
    fill(cg, r, panelFill, radius: 18 * S)
    stroke(cg, r, panelStroke, radius: 18 * S, width: 3)
    text("No internet connection", font(17, .regular), ink, cx: r.midX, baseline: r.minY + 52 * S)
    let b = CGRect(x: r.midX - 90 * S, y: r.minY + 78 * S, width: 180 * S, height: 46 * S)
    fill(cg, b, pressed ? rgb(0xA89CB9) : button, radius: 23 * S)
    text("Try again", font(17, .semibold), buttonText, cx: b.midX, baseline: b.minY + 30 * S)
    cg.restoreGState()
}

func smooth(_ t: CGFloat) -> CGFloat { let x = max(0, min(1, t)); return x * x * (3 - 2 * x) }

try? FileManager.default.createDirectory(atPath: outDir + "/03", withIntermediateDirectories: true)
try? FileManager.default.createDirectory(atPath: outDir + "/04", withIntermediateDirectories: true)

// Shot 03: typing, send, spinner
for i in 0..<36 {
    render(String(format: "%@/03/%04d.png", outDir, i + 1)) { cg in
        background(cg); statusBar(cg); header(cg); homeIndicator(cg)
        if i < 14 {
            let n = min(question.count, 11 + i / 2)
            inputField(cg, typed: String(question.prefix(n)), caret: (i % 12) < 7)
        } else {
            inputField(cg, typed: "", caret: false)
            let a = smooth(CGFloat(i - 14) / 3)
            drawBubble(cg, alpha: a, dy: 30 * (1 - a), scale: 0.94 + 0.06 * a)
            if i >= 18 {
                spinner(cg, center: spinnerCenter, rot: CGFloat(i - 18) * 0.30, alpha: smooth(CGFloat(i - 17) / 2))
            }
        }
    }
}

// Shot 04: error, Try again, spinner, same error
for i in 0..<48 {
    render(String(format: "%@/04/%04d.png", outDir, i + 1)) { cg in
        background(cg); statusBar(cg); header(cg); homeIndicator(cg)
        inputField(cg, typed: "", caret: false)
        drawBubble(cg)
        if i < 19 || i >= 29 {
            let a = i < 19 ? smooth(CGFloat(i) / 3) : smooth(CGFloat(i - 29) / 3)
            errorPanel(cg, alpha: a, dy: 18 * (1 - a), pressed: i == 17 || i == 18)
        } else {
            spinner(cg, center: CGPoint(x: CGFloat(W) / 2, y: 160 * S + 44 * S + 30 * S + 75 * S),
                    rot: CGFloat(i - 19) * 0.30, alpha: smooth(CGFloat(i - 18) / 2))
        }
    }
}

render(outDir + "/cloud_error.png") { cg in
    background(cg); statusBar(cg); header(cg); homeIndicator(cg)
    inputField(cg, typed: "", caret: false)
    drawBubble(cg)
    errorPanel(cg, alpha: 1, dy: 0, pressed: false)
}
print("wrote", outDir)
