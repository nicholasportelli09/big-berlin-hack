import Foundation
import SummitContract

/// Asks each service whether its key works, with the cheapest read-only request it has: no search credits, no text
/// message, no speech. Results carry words only; a key is never part of them.
public struct KeyCheck: Sendable {
    public enum Status: Sendable, Equatable {
        case works(String)
        case missing
        case rejected
        case unreachable(String)

        public var isProblem: Bool { if case .works = self { return false }; return true }
    }

    private let session: URLSession

    public init(session: URLSession = .shared) { self.session = session }

    public func tavily(_ key: String?) async -> Status {
        guard let key, !key.isEmpty else { return .missing }
        return await ask("https://api.tavily.com/usage", ["Authorization": "Bearer \(key)"]) { json in
            let account = json["account"] as? [String: Any]
            guard let used = account?["plan_usage"] as? Int, let limit = account?["plan_limit"] as? Int else { return "" }
            return "\(used) of \(limit) credits used"
        }
    }

    public func gradium(_ key: String?) async -> Status {
        guard let key, !key.isEmpty else { return .missing }
        return await ask("https://api.gradium.ai/api/usages/credits", ["x-api-key": key]) { json in
            (json["remaining_credits"] as? Int).map { "\($0) credits left" } ?? ""
        }
    }

    public func vonage(key: String?, secret: String?) async -> Status {
        guard let key, let secret, !key.isEmpty, !secret.isEmpty else { return .missing }
        let basic = Data("\(key):\(secret)".utf8).base64EncodedString()
        return await ask("https://rest.nexmo.com/account/get-balance", ["Authorization": "Basic \(basic)"]) { json in
            (json["value"] as? Double).map { String(format: "balance %.2f", $0) } ?? ""
        }
    }

    private func ask(_ url: String, _ headers: [String: String], detail: ([String: Any]) -> String) async -> Status {
        guard let url = URL(string: url) else { return .unreachable("bad address") }
        var request = URLRequest(url: url, timeoutInterval: 20)
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue(WebIdentity.userAgent, forHTTPHeaderField: "User-Agent")
        for (name, value) in headers { request.setValue(value, forHTTPHeaderField: name) }
        do {
            let (data, response) = try await session.data(for: request)
            switch (response as? HTTPURLResponse)?.statusCode ?? 0 {
            case 200:
                return .works(detail((try? JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]))
            case 401, 403: return .rejected
            case let code: return .unreachable("HTTP \(code)")
            }
        } catch {
            return .unreachable("no answer")
        }
    }
}
