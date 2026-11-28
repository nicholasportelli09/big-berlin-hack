import Dispatch

enum SummitClock {
    static var now: UInt64 { DispatchTime.now().uptimeNanoseconds }

    static func ms(since start: UInt64, until end: UInt64 = now) -> Double {
        Double(end - start) / 1_000_000
    }
}
