// The 3D map: the bundled terrain page in a WKWebView, in map-only mode (?chrome=0).
// Files are served from the app bundle through a custom scheme, so nothing touches the network.

import SwiftUI
import WebKit
import UniformTypeIdentifiers

/// Serves summit://app/<path> from the "web" folder in the app bundle (a copy of terrain/dist).
final class BundleSchemeHandler: NSObject, WKURLSchemeHandler {
    static let scheme = "summit"
    private let root: URL? = {
        // Measurement only (launch argument `-web-override`): another build of the page, copied to
        // Documents/web-override, so two map pages can be compared in the same app.
        let override = URL.documentsDirectory.appending(path: "web-override", directoryHint: .isDirectory)
        if CommandLine.arguments.contains("-web-override"),
           FileManager.default.fileExists(atPath: override.appending(path: "index.html").path) {
            return override
        }
        return Bundle.main.resourceURL?.appendingPathComponent("web", isDirectory: true)
    }()
    /// SLF bulletins the backend downloaded at run time (SummitCore `BulletinRefresher`); they win over the bundled copy.
    static let refreshedBulletins = URL.applicationSupportDirectory.appendingPathComponent("SummitBulletins", isDirectory: true)
    static let refreshable: Set<String> = ["/data/slf_bulletin.geojson", "/data/slf_zermatt.json", "/data/slf_bulletin.json"]

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, let root else {
            task.didFailWithError(URLError(.badURL))
            return
        }
        var path = url.path
        if path.isEmpty || path == "/" { path = "/index.html" }
        var file = root.appendingPathComponent(String(path.dropFirst())).standardizedFileURL
        if Self.refreshable.contains(path) {
            let refreshed = Self.refreshedBulletins.appendingPathComponent(file.lastPathComponent)
            if FileManager.default.fileExists(atPath: refreshed.path) { file = refreshed }
        }
        guard file.path.hasPrefix(root.standardizedFileURL.path) || file.path.hasPrefix(Self.refreshedBulletins.path),
              let data = try? Data(contentsOf: file, options: .mappedIfSafe) else {
            task.didFailWithError(URLError(.fileDoesNotExist))
            return
        }
        let headers = [
            "Content-Type": Self.mime(for: file.pathExtension),
            "Content-Length": String(data.count),
            "Cache-Control": "no-cache",
            "Access-Control-Allow-Origin": "*",
        ]
        guard let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: headers) else {
            task.didFailWithError(URLError(.cannotParseResponse))
            return
        }
        task.didReceive(response)
        task.didReceive(data)
        task.didFinish()
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}

    private static func mime(for ext: String) -> String {
        switch ext.lowercased() {
        case "html": return "text/html; charset=utf-8"
        case "js", "mjs": return "text/javascript; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "json", "geojson": return "application/json; charset=utf-8"
        case "jpg", "jpeg": return "image/jpeg"
        case "png": return "image/png"
        case "svg": return "image/svg+xml"
        case "woff2": return "font/woff2"
        case "wasm": return "application/wasm" // the texture transcoder for the detail patch
        default: return "application/octet-stream"
        }
    }
}

/// Owns the web view. Sends tool calls to the page and turns the page's events into app state.
@MainActor
final class MapBridge: NSObject, ObservableObject, WKScriptMessageHandler, WKNavigationDelegate {
    let webView: WKWebView
    weak var state: AppState?
    private var ready = false
    private var readyCount = 0
    private var reloads = 0
    private var lastReload: Date?
    private var queue: [() -> Void] = []

    init(page: String = "index.html?chrome=0") {
        let config = WKWebViewConfiguration()
        config.setURLSchemeHandler(BundleSchemeHandler(), forURLScheme: BundleSchemeHandler.scheme)
        config.allowsInlineMediaPlayback = true
        webView = WKWebView(frame: .zero, configuration: config)
        super.init()
        webView.configuration.userContentController.add(self, name: "summit")
        webView.navigationDelegate = self
        webView.isOpaque = true
        webView.backgroundColor = UIColor(red: 0.8, green: 0.87, blue: 0.94, alpha: 1)
        webView.scrollView.isScrollEnabled = false
        webView.scrollView.bounces = false
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        #if DEBUG
        if #available(iOS 16.4, *) { webView.isInspectable = true }
        #endif
        if let url = URL(string: "\(BundleSchemeHandler.scheme)://app/\(page)") {
            webView.load(URLRequest(url: url))
        }
    }

    // MARK: app -> page

    /// Runs one tool call on the map. The result carries the sentence to speak (`say`) and the line to show (`show`).
    func apply(_ call: ToolCall) async -> ToolResult {
        let value = await run("return await window.summit.apply(cmd)", ["cmd": call.json])
        return PageJSON.decode(ToolResult.self, from: value) ?? ToolResult(ok: false, error: "no answer from the map")
    }

    /// The fixed spoken commands: a transcript that is one of them comes back as its `ui_action` call.
    func match(_ transcript: String) async -> ToolCall? {
        guard !transcript.isEmpty,
              let value = await run("return window.summit.match(text)", ["text": transcript]) as? [String: Any],
              let name = value["name"] as? String else { return nil }
        return ToolCall(name: name, arguments: value["arguments"] as? [String: Any] ?? [:])
    }

    /// Fire-and-forget page calls for the native map buttons (see "map-only mode" in CONTRACT section 2).
    func ui(_ js: String, _ arguments: [String: Any] = [:]) {
        whenReady { [weak self] in
            self?.webView.callAsyncJavaScript("window.summit.ui.\(js)", arguments: arguments, in: nil, in: .page) { _ in }
        }
    }

    func setPosition(lat: Double, lon: Double, heading: Double?, accuracy: Double?) {
        var p: [String: Any] = ["lat": lat, "lon": lon]
        if let heading { p["heading"] = heading }
        if let accuracy { p["accuracy_m"] = accuracy }
        whenReady { [weak self] in
            self?.webView.callAsyncJavaScript("window.summit.setPosition(p)", arguments: ["p": p], in: nil, in: .page) { _ in }
        }
    }

    /// A value from the page as JSON text, for measurements (`window.summit._mem()`); nil if the page has none.
    func pageJSON(_ expression: String) async -> String? {
        await run("try { return JSON.stringify(\(expression)) } catch (e) { return null }", [:]) as? String
    }

    private func run(_ body: String, _ arguments: [String: Any], waitAtMost: Double = 6) async -> Any? {
        await withCheckedContinuation { (done: CheckedContinuation<Any?, Never>) in
            let call = PendingCall(done)
            // The map may never come up (failed to load, its web process ended): drop the call instead of hanging (F3).
            DispatchQueue.main.asyncAfter(deadline: .now() + waitAtMost) {
                if !call.started {
                    print("[summit] the map is not ready: page call dropped")
                    call.finish(nil)
                }
            }
            whenReady { [weak self] in
                guard let self, !call.finished else { return }
                call.started = true
                self.webView.callAsyncJavaScript(body, arguments: arguments, in: nil, in: .page) { result in
                    switch result {
                    case .success(let value): call.finish(value)
                    case .failure(let error):
                        print("[summit] page call failed: \(error)")
                        call.finish(nil)
                    }
                }
            }
        }
    }

    private func whenReady(_ work: @escaping () -> Void) {
        if ready { work() } else { queue.append(work) }
    }

    // MARK: page -> app

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let msg = message.body as? [String: Any], let type = msg["type"] as? String else { return }
        handle(type, msg)
    }

    private func handle(_ type: String, _ msg: [String: Any]) {
        guard let state else { return }
        switch type {
        case "ready":
            ready = true
            if let r = PageJSON.decode(ReadyPayload.self, from: msg) {
                if let b = r.bulletin { state.bulletin = b }
                if let l = r.layers { state.layers = l }
                if let p = r.places { state.places = p }
                if let s = r.routes { state.storedRoutes = s }
            }
            state.mapReady = true
            queue.forEach { $0() }
            queue.removeAll()
            readyCount += 1
            if readyCount > 1 {
                // A reloaded page starts empty (review F14): the old route card goes, and a page reloaded under the
                // camera or emergency screen stops drawing again.
                state.route = nil
                ui("away(on)", ["on": state.cameraOpen || state.emergency != nil])
            }
            #if DEBUG
            state.walk()
            #endif
        case "view":
            if let v = PageJSON.decode(ViewInfo.self, from: msg) { state.view = v }
        case "picked":
            state.picked = PageJSON.decode(PickedPoint.self, from: msg)
        case "ui":
            let data = msg["data"]
            switch msg["what"] as? String {
            case "layers": if let l = PageJSON.decode(LayerState.self, from: data) { state.layers = l }
            case "route": state.showRoute(PageJSON.decode(RoutePayload.self, from: data))
            case "bulletin": state.showBulletin(PageJSON.decode(BulletinPayload.self, from: data))
            case "emergency":
                // The same turn's report, made by the app, stays; any other report replaces the one on screen (F12).
                if !state.reportTurnOpen { state.emergency = PageJSON.decode(EmergencyPayload.self, from: data) }
            case "hazard": state.hazard = PageJSON.decode(HazardPayload.self, from: data)
            case "camera": state.cameraOpen = true
            case "action":
                if let d = data as? [String: Any], let action = d["action"] as? String {
                    state.uiAction(action, option: (d["option"] as? NSNumber)?.intValue)
                }
            default: break
            }
        default:
            break
        }
    }

    func webView(_ webView: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) {
        ready = false  // a (re)load: calls wait for this page's "ready" (F14)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        // iOS ends the map's web process when memory runs short (the models, the map and the camera together: the
        // phone's JetsamEvent reports, 29 Nov 13:37 and 13:41). Only a page that ends again within a minute of its
        // last reload counts towards the cap, so a long session keeps its map.
        if let last = lastReload, Date().timeIntervalSince(last) > 60 { reloads = 0 }
        lastReload = Date()
        reloads += 1
        guard reloads <= 3 else {
            print("[summit] the map's web process ended again: not reloading a fourth time")
            return
        }
        print("[summit] the map's web process ended: reloading the page")
        ready = false
        state?.mapReady = false
        webView.reload()
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        print("[summit] map failed to load: \(error)")
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        print("[summit] map failed to load: \(error). Is the web folder in the app bundle? Run npm run build in terrain/.")
    }
}

struct MapWebView: UIViewRepresentable {
    let bridge: MapBridge
    func makeUIView(context: Context) -> WKWebView { bridge.webView }
    func updateUIView(_ view: WKWebView, context: Context) {}
}

/// One page call: finished once, by its answer or by the wait running out (main thread only).
private final class PendingCall {
    private var done: CheckedContinuation<Any?, Never>?
    var started = false
    var finished: Bool { done == nil }
    init(_ done: CheckedContinuation<Any?, Never>) { self.done = done }
    func finish(_ value: Any?) {
        guard let done else { return }
        self.done = nil
        done.resume(returning: value)
    }
}
