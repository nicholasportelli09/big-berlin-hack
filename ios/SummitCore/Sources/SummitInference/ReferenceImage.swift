import Accelerate
import Foundation

/// Pixel-exact stand-ins for what the yes/no calibration's reference did to every photo after decoding it
/// (`reference.py`: Pillow `thumbnail(LANCZOS)`, Pillow `save(JPEG, quality=90)`, then llama.cpp read the JPEG
/// with stb_image). The 0.8B's yes/no answers move by up to 0.3 when only the JPEG encoder changes (measured on
/// the 25 test photos), so the app reproduces these steps exactly instead of using vImage and ImageIO's JPEG.
/// Checked on the 25 test photos: fed Pillow's decoded pixels, these steps give the pack's P(yes) within 0.002
/// through llama-server b12359 (the reference's own rerun spread).
///
/// All pixels are packed 8-bit RGB, row by row. The loops are written for speed in debug builds too.
enum ReferenceImage {
    // MARK: Pillow's Lanczos resize (Resample.c, 8 bits per channel)

    private static let precisionBits = 32 - 8 - 2

    /// `Image.resize((w, h), LANCZOS)`: horizontal pass, then vertical, each rounded to 8 bits.
    static func pillowLanczos(_ pixels: [UInt8], width: Int, height: Int, to outWidth: Int, _ outHeight: Int)
        -> [UInt8] {
        var data = pixels, w = width
        if outWidth != width {
            data = pass(data, lines: height, inSize: width, outSize: outWidth, horizontal: true)
            w = outWidth
        }
        if outHeight != height {
            data = pass(data, lines: w, inSize: height, outSize: outHeight, horizontal: false)
        }
        return data
    }

    /// One resampling pass. Horizontal: `lines` rows of `inSize` pixels -> `outSize`. Vertical: `lines` columns.
    /// Pillow's integer sums, done with vDSP in Double: every term is an integer below 2^33, so the sums are exact
    /// (and fast in debug builds).
    private static func pass(_ data: [UInt8], lines: Int, inSize: Int, outSize: Int, horizontal: Bool) -> [UInt8] {
        let c = coefficients(inSize: inSize, outSize: outSize)
        var input = [Double](repeating: 0, count: data.count)
        vDSP_vfltu8D(data, 1, &input, 1, vDSP_Length(data.count))
        let total = lines * outSize * 3
        var sums = [Double](repeating: Double(1 << (precisionBits - 1)), count: total)
        input.withUnsafeBufferPointer { src in
            sums.withUnsafeMutableBufferPointer { acc in
                let s = src.baseAddress!, d = acc.baseAddress!
                for o in 0..<outSize {
                    let start = c.bounds[2 * o], count = c.bounds[2 * o + 1]
                    for i in 0..<count {
                        var weight = Double(c.weights[o * c.size + i])
                        if horizontal {   // column `start + i` of every row, per channel
                            for ch in 0..<3 {
                                vDSP_vsmaD(s + (start + i) * 3 + ch, inSize * 3, &weight, d + o * 3 + ch, outSize * 3,
                                           d + o * 3 + ch, outSize * 3, vDSP_Length(lines))
                            }
                        } else {          // row `start + i`, all columns and channels
                            vDSP_vsmaD(s + (start + i) * lines * 3, 1, &weight, d + o * lines * 3, 1,
                                       d + o * lines * 3, 1, vDSP_Length(lines * 3))
                        }
                    }
                }
            }
        }
        // clip8: floor(sum / 2^PRECISION_BITS), clamped to 0...255.
        var scale = 1 / Double(1 << precisionBits), low = 0.0, high = 255.0
        vDSP_vsmulD(sums, 1, &scale, &sums, 1, vDSP_Length(total))
        vDSP_vclipD(sums, 1, &low, &high, &sums, 1, vDSP_Length(total))
        var out = [UInt8](repeating: 0, count: total)
        vDSP_vfixu8D(sums, 1, &out, 1, vDSP_Length(total))   // truncation = floor for values >= 0
        return out
    }

    @inline(__always) private static func clip8(_ v: Int) -> UInt8 {
        let s = v >> precisionBits
        return s < 0 ? 0 : s > 255 ? 255 : UInt8(truncatingIfNeeded: s)
    }

    /// `precompute_coeffs` + `normalize_coeffs_8bpc` for the Lanczos filter (support 3). `bounds` holds
    /// (first input pixel, count) per output pixel.
    static func coefficients(inSize: Int, outSize: Int) -> (size: Int, bounds: [Int], weights: [Int32]) {
        let scale = Double(inSize) / Double(outSize)
        let filterScale = max(scale, 1)
        let support = 3 * filterScale
        let size = Int(support.rounded(.up)) * 2 + 1
        var bounds = [Int](repeating: 0, count: 2 * outSize)
        var weights = [Int32](repeating: 0, count: outSize * size)
        var k = [Double](repeating: 0, count: size)
        for out in 0..<outSize {
            let center = (Double(out) + 0.5) * scale
            let ss = 1 / filterScale
            let first = max(Int(center - support + 0.5), 0)
            let count = max(min(Int(center + support + 0.5), inSize) - first, 0)
            var total = 0.0
            for i in 0..<count {
                let w = lanczos((Double(i + first) - center + 0.5) * ss)
                k[i] = w
                total += w
            }
            for i in 0..<count {
                let v = total != 0 ? k[i] / total : k[i]
                let fixed = v * Double(1 << precisionBits)
                weights[out * size + i] = Int32(v < 0 ? -0.5 + fixed : 0.5 + fixed)
            }
            bounds[2 * out] = first
            bounds[2 * out + 1] = count
        }
        return (size, bounds, weights)
    }

    private static func lanczos(_ x: Double) -> Double {
        guard -3 <= x, x < 3 else { return 0 }
        return sinc(x) * sinc(x / 3)
    }

    private static func sinc(_ x: Double) -> Double {
        guard x != 0 else { return 1 }
        let px = x * Double.pi
        return sin(px) / px
    }

    // MARK: JPEG as libjpeg-turbo writes it (Pillow defaults) and stb_image reads it

    /// The IJG tables (natural order) scaled for `quality`, as `jpeg_set_quality(quality, force_baseline: true)`.
    static func quantTables(quality: Int) -> (luma: [Int], chroma: [Int]) {
        let luma = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55,
                    14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62,
                    18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
                    49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99]
        let chroma = [17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99,
                      24, 26, 56, 99, 99, 99, 99, 99, 47, 66, 99, 99, 99, 99, 99, 99]
            + [Int](repeating: 99, count: 32)
        let q = min(max(quality, 1), 100)
        let scale = q < 50 ? 5000 / q : 200 - q * 2
        func scaled(_ t: [Int]) -> [Int] { t.map { min(max(($0 * scale + 50) / 100, 1), 255) } }
        return (scaled(luma), scaled(chroma))
    }

    /// Baseline JPEG, 4:2:0, IJG tables at `quality`, islow DCT (libjpeg-turbo with Pillow's defaults), decoded
    /// with stb_image's integer IDCT, its 2x2 "fancy" chroma upsampling and its YCbCr -> RGB.
    @_optimize(speed)
    static func jpegRoundTrip(_ rgb: [UInt8], width w: Int, height h: Int, quality: Int) -> [UInt8] {
        guard w > 0, h > 0 else { return rgb }
        let (qLuma, qChroma) = quantTables(quality: quality)
        let pw = (w + 15) / 16 * 16, ph = (h + 15) / 16 * 16          // 16 x 16 MCUs
        let cw = pw / 2, ch = ph / 2
        let chromaRows = (h + 1) / 2
        var yPlane = [Int](repeating: 0, count: pw * ph)
        var cb = [Int](repeating: 0, count: cw * ch), cr = [Int](repeating: 0, count: cw * ch)

        rgb.withUnsafeBufferPointer { src in
            yPlane.withUnsafeMutableBufferPointer { yp in
                // Colour conversion (jccolor.c) at full resolution, the last column repeated to the MCU grid.
                var cbFull = [Int](repeating: 0, count: pw * h), crFull = [Int](repeating: 0, count: pw * h)
                cbFull.withUnsafeMutableBufferPointer { cbf in
                    crFull.withUnsafeMutableBufferPointer { crf in
                        let one = 1 << 15, offset = 128 << 16
                        for y in 0..<h {
                            for x in 0..<pw {
                                let p = (y * w + min(x, w - 1)) * 3
                                let r = Int(src[p]), g = Int(src[p + 1]), b = Int(src[p + 2])
                                yp[y * pw + x] = (19595 * r + 38470 * g + 7471 * b + one) >> 16
                                cbf[y * pw + x] = (-11059 * r - 21709 * g + 32768 * b + offset + one - 1) >> 16
                                crf[y * pw + x] = (32768 * r - 27439 * g - 5329 * b + offset + one - 1) >> 16
                            }
                        }
                        // h2v2 downsampling (jcsample.c): an odd last row is doubled; bias 1, 2, 1, 2 along a row.
                        cb.withUnsafeMutableBufferPointer { cbp in
                            cr.withUnsafeMutableBufferPointer { crp in
                                for cy in 0..<chromaRows {
                                    let r0 = 2 * cy * pw, r1 = min(2 * cy + 1, h - 1) * pw
                                    var bias = 1
                                    for cx in 0..<cw {
                                        let a = r0 + 2 * cx, b = r1 + 2 * cx
                                        cbp[cy * cw + cx] = (cbf[a] + cbf[a + 1] + cbf[b] + cbf[b + 1] + bias) >> 2
                                        crp[cy * cw + cx] = (crf[a] + crf[a + 1] + crf[b] + crf[b + 1] + bias) >> 2
                                        bias ^= 3
                                    }
                                }
                                // The last chroma row repeated down to the MCU grid.
                                for cy in chromaRows..<ch {
                                    for cx in 0..<cw {
                                        cbp[cy * cw + cx] = cbp[(chromaRows - 1) * cw + cx]
                                        crp[cy * cw + cx] = crp[(chromaRows - 1) * cw + cx]
                                    }
                                }
                            }
                        }
                    }
                }
                // The last image row repeated down to the MCU grid.
                for y in h..<ph { for x in 0..<pw { yp[y * pw + x] = yp[(h - 1) * pw + x] } }
            }
        }
        codec(&yPlane, width: pw, height: ph, table: qLuma)
        codec(&cb, width: cw, height: ch, table: qChroma)
        codec(&cr, width: cw, height: ch, table: qChroma)
        return decodeColour(y: yPlane, cb: cb, cr: cr, width: w, height: h, lumaStride: pw, chromaStride: cw,
                            chromaRows: chromaRows)
    }

    /// Every 8 x 8 block of a plane: level shift, islow FDCT, quantize, dequantize, stb IDCT (in place).
    @_optimize(speed)
    private static func codec(_ plane: inout [Int], width: Int, height: Int, table: [Int]) {
        var block = [Int](repeating: 0, count: 64)
        plane.withUnsafeMutableBufferPointer { pp in
            table.withUnsafeBufferPointer { q in
                block.withUnsafeMutableBufferPointer { bp in
                    let b = bp.baseAddress!
                    for by in stride(from: 0, to: height, by: 8) {
                        for bx in stride(from: 0, to: width, by: 8) {
                            for i in 0..<8 { for j in 0..<8 { b[i * 8 + j] = pp[(by + i) * width + bx + j] - 128 } }
                            forwardDCT(b)
                            for i in 0..<64 {
                                let d = q[i] << 3, t = b[i]
                                b[i] = (t < 0 ? -((-t + d / 2) / d) : (t + d / 2) / d) * q[i]
                            }
                            inverseDCT(b)
                            for i in 0..<8 { for j in 0..<8 { pp[(by + i) * width + bx + j] = b[i * 8 + j] } }
                        }
                    }
                }
            }
        }
    }

    /// stb_image's 2x2 fancy upsampling (`stbi__resample_row_hv_2`) and YCbCr -> RGB (`stbi__YCbCr_to_RGB_row`).
    @_optimize(speed)
    private static func decodeColour(y yPlane: [Int], cb: [Int], cr: [Int], width w: Int, height h: Int,
                                     lumaStride: Int, chromaStride cw: Int, chromaRows: Int) -> [UInt8] {
        let lores = (w + 1) / 2
        var out = [UInt8](repeating: 0, count: w * h * 3)
        var cbRow = [Int](repeating: 0, count: 2 * lores), crRow = [Int](repeating: 0, count: 2 * lores)
        let crR = 5743 << 8, crG = 2925 << 8, cbG = 1410 << 8, cbB = 7258 << 8
        yPlane.withUnsafeBufferPointer { yp in
            cb.withUnsafeBufferPointer { cbp in
                cr.withUnsafeBufferPointer { crp in
                    out.withUnsafeMutableBufferPointer { o in
                        cbRow.withUnsafeMutableBufferPointer { cbr in
                            crRow.withUnsafeMutableBufferPointer { crr in
                                for y in 0..<h {
                                    let j = y / 2
                                    let far = y % 2 == 0 ? max(j - 1, 0) : min(j + 1, chromaRows - 1)
                                    upsample(cbp.baseAddress! + j * cw, cbp.baseAddress! + far * cw, lores, cbr.baseAddress!)
                                    upsample(crp.baseAddress! + j * cw, crp.baseAddress! + far * cw, lores, crr.baseAddress!)
                                    for x in 0..<w {
                                        let yFixed = (yp[y * lumaStride + x] << 20) + (1 << 19)
                                        let vr = crr[x] - 128, vb = cbr[x] - 128
                                        let r = (yFixed + vr * crR) >> 20
                                        let g = (yFixed + vr * -crG + ((vb * -cbG) & ~0xffff)) >> 20
                                        let b = (yFixed + vb * cbB) >> 20
                                        let q = (y * w + x) * 3
                                        o[q] = UInt8(truncatingIfNeeded: min(max(r, 0), 255))
                                        o[q + 1] = UInt8(truncatingIfNeeded: min(max(g, 0), 255))
                                        o[q + 2] = UInt8(truncatingIfNeeded: min(max(b, 0), 255))
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        return out
    }

    @_optimize(speed) @inline(__always)
    private static func upsample(_ near: UnsafePointer<Int>, _ far: UnsafePointer<Int>, _ lores: Int,
                                 _ row: UnsafeMutablePointer<Int>) {
        if lores == 1 {
            row[0] = (3 * near[0] + far[0] + 2) >> 2; row[1] = row[0]
            return
        }
        var t1 = 3 * near[0] + far[0]
        row[0] = (t1 + 2) >> 2
        for i in 1..<lores {
            let t0 = t1
            t1 = 3 * near[i] + far[i]
            row[2 * i - 1] = (3 * t0 + t1 + 8) >> 4
            row[2 * i] = (3 * t1 + t0 + 8) >> 4
        }
        row[2 * lores - 1] = (t1 + 2) >> 2
    }

    /// libjpeg-turbo `jpeg_fdct_islow` (jfdctint.c), in place on 64 values: output scaled up by 8.
    @_optimize(speed)
    static func forwardDCT(_ d: UnsafeMutablePointer<Int>) {
        // Pass 1 (rows, step 1) keeps PASS1_BITS = 2 extra bits; pass 2 (columns, step 8) removes them.
        for pass in 0..<2 {
            let step = pass == 0 ? 1 : 8
            let shift = pass == 0 ? 11 : 15   // CONST_BITS - PASS1_BITS, CONST_BITS + PASS1_BITS
            for line in 0..<8 {
                let p = d + (pass == 0 ? line * 8 : line)
                let tmp0 = p[0] + p[7 * step], tmp7 = p[0] - p[7 * step]
                let tmp1 = p[step] + p[6 * step], tmp6 = p[step] - p[6 * step]
                let tmp2 = p[2 * step] + p[5 * step], tmp5 = p[2 * step] - p[5 * step]
                let tmp3 = p[3 * step] + p[4 * step], tmp4 = p[3 * step] - p[4 * step]
                let tmp10 = tmp0 + tmp3, tmp13 = tmp0 - tmp3, tmp11 = tmp1 + tmp2, tmp12 = tmp1 - tmp2
                if pass == 0 {
                    p[0] = (tmp10 + tmp11) << 2
                    p[4 * step] = (tmp10 - tmp11) << 2
                } else {
                    p[0] = (tmp10 + tmp11 + 2) >> 2
                    p[4 * step] = (tmp10 - tmp11 + 2) >> 2
                }
                let round = 1 << (shift - 1)
                let e = (tmp12 + tmp13) * 4433
                p[2 * step] = (e + tmp13 * 6270 + round) >> shift
                p[6 * step] = (e + tmp12 * -15137 + round) >> shift
                let z5 = (tmp4 + tmp6 + tmp5 + tmp7) * 9633
                let z1 = (tmp4 + tmp7) * -7373, z2 = (tmp5 + tmp6) * -20995
                let z3 = (tmp4 + tmp6) * -16069 + z5, z4 = (tmp5 + tmp7) * -3196 + z5
                p[7 * step] = (tmp4 * 2446 + z1 + z3 + round) >> shift
                p[5 * step] = (tmp5 * 16819 + z2 + z4 + round) >> shift
                p[3 * step] = (tmp6 * 25172 + z2 + z3 + round) >> shift
                p[step] = (tmp7 * 12299 + z1 + z4 + round) >> shift
            }
        }
    }

    // stb_image's constants: stbi__f2f(x) = (int)(x * 4096 + 0.5).
    private static let c0541 = 2217, c1847 = -7567, c0765 = 3135, c1175 = 4816, c0298 = 1223, c2053 = 8410
    private static let c3072 = 12586, c1501 = 6149, c0899 = -3685, c2562 = -10497, c1961 = -8034, c0390 = -1597

    /// stb_image `STBI__IDCT_1D` on 8 values `s` (stride `step`): x0...x3, t0...t3.
    @_optimize(speed) @inline(__always)
    private static func idct1D(_ s: UnsafeMutablePointer<Int>, _ step: Int)
        -> (Int, Int, Int, Int, Int, Int, Int, Int) {
        var p2 = s[2 * step], p3 = s[6 * step]
        var p1 = (p2 + p3) * c0541
        var t2 = p1 + p3 * c1847
        var t3 = p1 + p2 * c0765
        p2 = s[0]; p3 = s[4 * step]
        var t0 = (p2 + p3) * 4096
        var t1 = (p2 - p3) * 4096
        let x0 = t0 + t3, x3 = t0 - t3, x1 = t1 + t2, x2 = t1 - t2
        t0 = s[7 * step]; t1 = s[5 * step]; t2 = s[3 * step]; t3 = s[step]
        p3 = t0 + t2
        var p4 = t1 + t3
        p1 = t0 + t3
        p2 = t1 + t2
        let p5 = (p3 + p4) * c1175
        t0 *= c0298; t1 *= c2053; t2 *= c3072; t3 *= c1501
        p1 = p5 + p1 * c0899
        p2 = p5 + p2 * c2562
        p3 *= c1961
        p4 *= c0390
        t3 += p1 + p4; t2 += p2 + p3; t1 += p2 + p4; t0 += p1 + p3
        return (x0, x1, x2, x3, t0, t1, t2, t3)
    }

    /// stb_image `stbi__idct_block` (from jidctint), in place: dequantized coefficients in, samples 0...255 out.
    @_optimize(speed)
    static func inverseDCT(_ d: UnsafeMutablePointer<Int>) {
        withUnsafeTemporaryAllocation(of: Int.self, capacity: 64) { buffer in
            let v = buffer.baseAddress!
            for i in 0..<8 {   // columns
                let r = idct1D(d + i, 8)
                let x0 = r.0 + 512, x1 = r.1 + 512, x2 = r.2 + 512, x3 = r.3 + 512
                let t0 = r.4, t1 = r.5, t2 = r.6, t3 = r.7
                v[i] = (x0 + t3) >> 10; v[i + 56] = (x0 - t3) >> 10
                v[i + 8] = (x1 + t2) >> 10; v[i + 48] = (x1 - t2) >> 10
                v[i + 16] = (x2 + t1) >> 10; v[i + 40] = (x2 - t1) >> 10
                v[i + 24] = (x3 + t0) >> 10; v[i + 32] = (x3 - t0) >> 10
            }
            let bias = 65536 + (128 << 17)
            for i in 0..<8 {   // rows
                let r = idct1D(v + i * 8, 1)
                let x0 = r.0 + bias, x1 = r.1 + bias, x2 = r.2 + bias, x3 = r.3 + bias
                let t0 = r.4, t1 = r.5, t2 = r.6, t3 = r.7
                let o = d + i * 8
                o[0] = clamp((x0 + t3) >> 17); o[7] = clamp((x0 - t3) >> 17)
                o[1] = clamp((x1 + t2) >> 17); o[6] = clamp((x1 - t2) >> 17)
                o[2] = clamp((x2 + t1) >> 17); o[5] = clamp((x2 - t1) >> 17)
                o[3] = clamp((x3 + t0) >> 17); o[4] = clamp((x3 - t0) >> 17)
            }
        }
    }

    @inline(__always) private static func clamp(_ x: Int) -> Int { x < 0 ? 0 : x > 255 ? 255 : x }
}
