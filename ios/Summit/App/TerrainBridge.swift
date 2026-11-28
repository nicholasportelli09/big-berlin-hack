import Observation
import SwiftUI
import WebKit

struct TerrainResult: Decodable {
    let ok: Bool
    let say: String?
    let show: String?
    let error: String?
    let routes: [Route]?

    struct Route: Decodable {
        let length_m: Int
        let ascent_m: Int
    }
}

struct TerrainPoint: Decodable {
    let lat: Double
    let lon: Double
    let elevation_m: Int
    let slope_deg: Int?
    let aspect: String?
    let near: String?
}

@MainActor @Observable
final class TerrainBridge {
    private(set) var ready = false
    private(set) var failed = false
    private(set) var picked: TerrainPoint?
    private(set) var bearing = 0
    var onCameraRequested: (() -> Void)?

    @ObservationIgnored private weak var webView: WKWebView?

    func attach(_ webView: WKWebView) {
        self.webView = webView
        reload()
    }

    func reload() {
        guard let webView else { return }
        ready = false
        failed = false
        picked = nil
        let request = URLRequest(url: URL(string: "summit://terrain/index.html?chrome=0")!)
        webView.load(request)
    }

    func didFail() {
        ready = false
        failed = true
    }

    func receive(_ message: [String: Any]) {
        switch message["type"] as? String {
        case "ready":
            ready = true
            failed = false
        case "picked":
            picked = try? Self.decode(TerrainPoint.self, from: message)
        case "view":
            if let heading = message["bearing"] as? Double, heading.isFinite {
                bearing = Int(heading.rounded())
            }
        case "ui":
            if message["what"] as? String == "camera" { onCameraRequested?() }
        case "result":
            break  // The matching promise returns the same result to the caller.
        default:
            break
        }
    }

    func apply(_ command: ToolCall) async throws -> TerrainResult {
        let data = try JSONEncoder().encode(command)
        let object = try JSONSerialization.jsonObject(with: data)
        let value = try await evaluate("return await window.summit.apply(command)", ["command": object])
        return try Self.decode(TerrainResult.self, from: value)
    }

    func configure(top: Double, bottom: Double, reducedMotion: Bool) async {
        _ = try? await evaluate(
            "window.summit.ui.cover(top, bottom); window.summit.ui.reducedMotion(reduced)",
            ["top": top, "bottom": bottom, "reduced": reducedMotion]
        )
    }

    func setPosition(_ position: PositionFix) async {
        var args: [String: Any] = ["lat": position.lat, "lon": position.lon, "source": position.isDemo ? "demo" : "gps"]
        if let heading = position.heading { args["heading"] = heading }
        if let accuracy = position.accuracy { args["accuracy_m"] = accuracy }
        _ = try? await evaluate("return window.summit.setPosition(position)", ["position": args])
    }

    func northUp() async {
        _ = try? await evaluate("window.summit.ui.northUp()")
    }

    func clearPicked() async {
        picked = nil
        _ = try? await evaluate("window.summit.ui.pin(false)")
    }

    private func evaluate(_ source: String, _ arguments: [String: Any] = [:]) async throws -> Any {
        guard ready, let webView else { throw TerrainError.unavailable }
        return try await webView.callAsyncJavaScript(source, arguments: arguments, in: nil, contentWorld: .page) ?? NSNull()
    }

    private static func decode<T: Decodable>(_ type: T.Type, from object: Any) throws -> T {
        try JSONDecoder().decode(type, from: JSONSerialization.data(withJSONObject: object))
    }
}

enum TerrainError: LocalizedError {
    case unavailable

    var errorDescription: String? { "The terrain map is still opening. Try again in a moment." }
}

struct TerrainView: UIViewRepresentable {
    let bridge: TerrainBridge

    func makeCoordinator() -> Coordinator { Coordinator(bridge: bridge) }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        configuration.setURLSchemeHandler(BundleTerrainScheme(), forURLScheme: "summit")
        configuration.userContentController.add(context.coordinator, name: "summit")
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.navigationDelegate = context.coordinator
        view.isOpaque = false
        view.backgroundColor = UIColor(red: 0.04, green: 0.08, blue: 0.12, alpha: 1)
        view.scrollView.isScrollEnabled = false
        view.scrollView.contentInsetAdjustmentBehavior = .never
        #if DEBUG
        view.isInspectable = true
        #endif
        bridge.attach(view)
        return view
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}

    static func dismantleUIView(_ view: WKWebView, coordinator: Coordinator) {
        view.configuration.userContentController.removeScriptMessageHandler(forName: "summit")
    }

    final class Coordinator: NSObject, WKScriptMessageHandler, WKNavigationDelegate {
        let bridge: TerrainBridge

        init(bridge: TerrainBridge) { self.bridge = bridge }

        func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
            guard message.frameInfo.isMainFrame, let payload = message.body as? [String: Any] else { return }
            bridge.receive(payload)
        }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: any Error) {
            if (error as NSError).code != NSURLErrorCancelled { bridge.didFail() }
        }

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: any Error) {
            if (error as NSError).code != NSURLErrorCancelled { bridge.didFail() }
        }

        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
            bridge.didFail()
        }

        func webView(
            _ webView: WKWebView,
            decidePolicyFor navigationAction: WKNavigationAction,
            decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void
        ) {
            let url = navigationAction.request.url
            decisionHandler(url?.scheme == "summit" && url?.host == "terrain" ? .allow : .cancel)
        }
    }
}

private final class BundleTerrainScheme: NSObject, WKURLSchemeHandler {
    func webView(_ webView: WKWebView, start task: any WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "terrain",
              let root = Bundle.main.resourceURL else {
            task.didFailWithError(URLError(.badURL))
            return
        }
        let path = url.pathComponents.filter { $0 != "/" }
        guard !path.isEmpty, path.allSatisfy({ $0 != "." && $0 != ".." && !$0.contains("/") && !$0.contains("\\") }) else {
            task.didFailWithError(URLError(.badURL))
            return
        }
        let base = path.first == "data" ? root.appendingPathComponent("TerrainData") : root.appendingPathComponent("TerrainWeb")
        let components = path.first == "data" ? Array(path.dropFirst()) : path
        let file = components.reduce(base) { $0.appendingPathComponent($1) }
        do {
            let body = try Data(contentsOf: file, options: .mappedIfSafe)
            let type = switch file.pathExtension {
            case "html": "text/html; charset=utf-8"
            case "css": "text/css; charset=utf-8"
            case "js": "application/javascript; charset=utf-8"
            case "json", "geojson": "application/json"
            case "jpg", "jpeg": "image/jpeg"
            case "png": "image/png"
            case "woff2": "font/woff2"
            default: "application/octet-stream"
            }
            let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: [
                "Content-Type": type,
                "Content-Length": "\(body.count)",
                "Access-Control-Allow-Origin": "*",
                "Content-Security-Policy": "default-src 'self' data: blob:; script-src 'self'; style-src 'self' 'unsafe-inline'"
            ])!
            task.didReceive(response)
            task.didReceive(body)
            task.didFinish()
        } catch {
            task.didFailWithError(URLError(.fileDoesNotExist))
        }
    }

    func webView(_ webView: WKWebView, stop task: any WKURLSchemeTask) {}
}
