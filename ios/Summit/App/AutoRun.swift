// Remote check on the phone (local branch app-summitcore): launched with `-summit-auto`, the app waits for the map
// and the model warm-up, then runs real turns through the on-device pipeline (typed sentences in place of the
// microphone) and the camera check on the sample photo, and writes timings and a snapshot of the screen after each
// step to Documents/SummitAppRun. Off unless the launch argument is given.

import UIKit

extension AppState {
    func autoRunIfRequested() {
        guard CommandLine.arguments.contains("-summit-auto") else { return }
        Task { await autoRun() }
    }

    private func autoRun() async {
        guard let core = pipeline as? CorePipeline else {
            print("[summit] auto: the on-device models are not loaded (scripted pipeline)")
            return
        }
        let folder = URL.documentsDirectory.appending(path: "SummitAppRun", directoryHint: .isDirectory)
        try? FileManager.default.removeItem(at: folder)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        var log: [[String: Any]] = []
        let launched = Date()
        func ms(_ since: Date) -> Int { Int(Date().timeIntervalSince(since) * 1000) }
        func pause(_ seconds: Double) async { try? await Task.sleep(for: .milliseconds(Int(seconds * 1000))) }
        func note(_ entry: [String: Any]) {
            log.append(entry)
            print("[summit] auto: \(entry)")
        }

        while !mapReady && ms(launched) < 60_000 { await pause(0.2) }
        note(["step": "map ready", "ms": ms(launched)])
        while CorePipeline.warmedAt == nil && ms(launched) < 240_000 { await pause(0.5) }
        note(["step": "models loaded, prefixes warm", "engine": CorePipeline.engine, "ms": ms(launched),
              "footprint_mb": Self.footprintMB()])
        await pause(1)
        snapshot("00-home", into: folder)

        func say(_ id: String, _ text: String, settle: Double = 2.5) async {
            let start = Date()
            let turn = await core.turn(for: text)
            let modelMs = ms(start)
            await run(turn)
            let shownMs = ms(start)
            await pause(settle)
            snapshot(id, into: folder)
            note(["step": id, "said": text, "model_ms": modelMs, "until_shown_ms": shownMs,
                  "calls": turn.calls.map { "\($0.name) \($0.arguments)" }, "sentence": turn.sentence ?? "",
                  "answer": answer, "trace": core.lastTrace, "footprint_mb": Self.footprintMB()])
        }

        await say("01-slope", "show me the slope layer")
        await say("02-fly-and-bulletin", "fly to the hornli hut and whats the avalanche danger there")
        await say("03-route", "find a walking route to the gandegg hut", settle: 9)

        // Camera hazard check on the sample photo, with the route's goal for the detour.
        cameraOpen = true
        await pause(2)
        snapshot("04-camera", into: folder)
        let photoStart = Date()
        assess(photo: CameraCheckView.sample)
        await pause(0.3)
        while assessing && ms(photoStart) < 120_000 { await pause(0.2) }
        let assessedMs = ms(photoStart)
        while hazard == nil && ms(photoStart) < assessedMs + 8_000 { await pause(0.2) }
        await pause(1.5)
        snapshot("05-hazard-card", into: folder)
        note(["step": "05-hazard-card", "photo_ms": assessedMs, "goal": core.goal ?? "none",
              "hazard": hazard.map { "\($0.level) \($0.hazard ?? "-") rerouted to \($0.rerouted ?? "-"): \($0.title)" } ?? "none",
              "trace": core.lastTrace, "footprint_mb": Self.footprintMB()])
        // "Show on map" closes the camera; the map shows the marked hazard and the line around it.
        cameraOpen = false
        await pause(6)
        snapshot("06-map-detour", into: folder)
        note(["step": "06-map-detour", "route": route?.title ?? "none"])

        await say("07-emergency", "my friend fell his leg is broken he is conscious there are two of us", settle: 3)
        note(["step": "07-emergency screen", "open": emergency != nil])
        emergency = nil
        await pause(1.5)
        await say("08-small-talk", "tell me a joke")
        await say("09-after-photo-map", "zoom out")

        note(["step": "done", "ms": ms(launched), "footprint_mb": Self.footprintMB()])
        if let data = try? JSONSerialization.data(withJSONObject: log.map { $0.mapValues { "\($0)" } },
                                                  options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: folder.appending(path: "log.json"))
        }
        print("[summit] auto: finished")
    }

    private func snapshot(_ name: String, into folder: URL) {
        guard let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first,
              let window = scene.windows.first(where: \.isKeyWindow) ?? scene.windows.first else { return }
        let image = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
        }
        try? image.jpegData(compressionQuality: 0.7)?.write(to: folder.appending(path: "\(name).jpg"))
    }

    static func footprintMB() -> Int {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let result = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        return result == KERN_SUCCESS ? Int(info.phys_footprint / 1_048_576) : -1
    }
}
