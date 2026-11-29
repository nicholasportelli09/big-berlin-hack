import Foundation
import SummitContract

/// What checking a code gave.
public enum VerifyCheckResult: Sendable, Equatable {
    /// The code matched: the number belongs to the person who read it.
    case verified
    /// Not the code that was sent; the user can try again.
    case wrongCode
    /// The code timed out, was used, or had too many wrong tries: send a new one.
    case expired
}

/// Starts and checks a one-time code through the Vonage Verify API v2 (SMS channel), to confirm that a contact's
/// number is right before the app relies on it for the emergency SMS. Online only. Basic auth with the shipped
/// key and secret; neither ever appears in errors, prints or logs.
///   start: `POST https://api.nexmo.com/v2/verify` -> 202 `{"request_id"}`
///   check: `POST https://api.nexmo.com/v2/verify/{request_id}` `{"code"}` -> 200 `{"status": "completed"}`
public struct VonageVerifyClient: Sendable, CustomStringConvertible, CustomDebugStringConvertible, CustomReflectable {
    public static let endpoint = URL(string: "https://api.nexmo.com/v2/verify")!
    public static let brand = "SUMMIT"
    public static let codeLength = 6
    /// How long a code stays valid (Vonage's `channel_timeout`, seconds).
    public static let codeLifetime: TimeInterval = 300
    static let requestTimeout: TimeInterval = 20

    private let apiKey: String
    private let apiSecret: String
    public let defaultCountryCode: String
    private let session: URLSession

    public init(apiKey: String?, apiSecret: String?, defaultCountryCode: String = PhoneNumber.swissCountryCode,
                session: URLSession = .shared) throws {
        guard let apiKey, !apiKey.isEmpty else { throw PartnerError.missingKey("VONAGE_API_KEY") }
        guard let apiSecret, !apiSecret.isEmpty else { throw PartnerError.missingKey("VONAGE_API_SECRET") }
        self.apiKey = apiKey; self.apiSecret = apiSecret
        self.defaultCountryCode = defaultCountryCode; self.session = session
    }

    public var description: String { "VonageVerifyClient(key: redacted)" }
    public var debugDescription: String { description }
    public var customMirror: Mirror { Mirror(self, children: [:], displayStyle: .struct) }

    /// Sends a code by SMS to `number` and returns Vonage's request id (needed to check the code).
    public func start(number: String) async throws -> String {
        let to = try PhoneNumber.normalize(number, defaultCountryCode: defaultCountryCode)
        let body: [String: Any] = [
            "brand": Self.brand, "code_length": Self.codeLength, "channel_timeout": Int(Self.codeLifetime),
            "workflow": [["channel": "sms", "to": to]],
        ]
        let (status, data) = try await post(Self.endpoint, json: body)
        switch status {
        case 200..<300:
            struct Started: Decodable { let request_id: String }
            guard let started = try? JSONDecoder().decode(Started.self, from: data), !started.request_id.isEmpty else {
                throw PartnerError.failed("Vonage sent an answer SUMMIT could not read.")
            }
            return started.request_id
        case 409:
            throw PartnerError.failed("A code was already sent to this number. Enter it, or wait a few minutes and send a new one.")
        case 422:
            throw PartnerError.invalidNumber("Vonage cannot send a code to this number.")
        case 429:
            throw PartnerError.failed("Too many codes asked for. Wait a minute and try again.")
        default:
            throw Self.httpError(status, data, scrub: scrub)
        }
    }

    /// Checks the code the user typed for one request.
    public func check(requestID: String, code: String) async throws -> VerifyCheckResult {
        let cleaned = code.filter { !$0.isWhitespace }
        guard !cleaned.isEmpty, cleaned.allSatisfy({ $0.isASCII && $0.isNumber }) else { return .wrongCode }
        guard let id = requestID.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed), !id.isEmpty else {
            return .expired
        }
        let (status, data) = try await post(Self.endpoint.appending(path: id), json: ["code": cleaned])
        switch status {
        case 200..<300: return .verified
        case 400: return .wrongCode
        case 404, 409, 410: return .expired
        case 429: throw PartnerError.failed("Too many tries. Wait a minute and try again.")
        default: throw Self.httpError(status, data, scrub: scrub)
        }
    }

    // MARK: Request

    func request(_ url: URL, json: [String: Any]) throws -> URLRequest {
        var request = URLRequest(url: url, timeoutInterval: Self.requestTimeout)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue(WebIdentity.userAgent, forHTTPHeaderField: "User-Agent")
        let basic = Data("\(apiKey):\(apiSecret)".utf8).base64EncodedString()
        request.setValue("Basic \(basic)", forHTTPHeaderField: "Authorization")
        request.httpBody = try JSONSerialization.data(withJSONObject: json, options: [.sortedKeys])
        return request
    }

    private func post(_ url: URL, json: [String: Any]) async throws -> (Int, Data) {
        do {
            let (data, response) = try await session.data(for: request(url, json: json))
            return ((response as? HTTPURLResponse)?.statusCode ?? 0, data)
        } catch let error as URLError {
            throw VonageSMSSender.transportError(error)
        } catch {
            throw PartnerError.failed("Could not reach Vonage.")
        }
    }

    private func scrub(_ text: String) -> String {
        text.replacingOccurrences(of: apiKey, with: "[redacted]").replacingOccurrences(of: apiSecret, with: "[redacted]")
    }

    static func httpError(_ status: Int, _ data: Data, scrub: (String) -> String) -> PartnerError {
        if status == 401 || status == 403 {
            return .failed("Vonage did not accept the API key or secret.")
        }
        struct Problem: Decodable { let title: String?; let detail: String? }
        let problem = try? JSONDecoder().decode(Problem.self, from: data)
        let detail = [problem?.title, problem?.detail].compactMap { $0 }.joined(separator: ": ")
        return .failed(scrub("Vonage could not check the number (HTTP \(status)" + (detail.isEmpty ? ")." : ", \(detail)).")))
    }
}

/// The contact numbers the user confirmed with a Vonage code, saved as `{"numbers": ["41791234567"]}`.
/// Kept apart from the contacts file so the contacts format does not change.
public struct VerifiedNumbers: Codable, Sendable, Equatable {
    public let numbers: [String]

    public init(numbers: [String] = []) { self.numbers = numbers }

    public func contains(_ number: String) -> Bool { numbers.contains(number) }

    public func adding(_ number: String) -> VerifiedNumbers {
        contains(number) ? self : VerifiedNumbers(numbers: numbers + [number])
    }

    public func removing(_ number: String) -> VerifiedNumbers {
        VerifiedNumbers(numbers: numbers.filter { $0 != number })
    }

    /// A missing or unreadable file is an empty list: worst case the user verifies again.
    public static func load(from url: URL) -> VerifiedNumbers {
        guard let data = try? Data(contentsOf: url) else { return VerifiedNumbers() }
        return (try? JSONDecoder().decode(VerifiedNumbers.self, from: data)) ?? VerifiedNumbers()
    }

    public func save(to url: URL) throws {
        do {
            try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
            try JSONEncoder().encode(self).write(to: url, options: .atomic)
        } catch {
            throw PartnerError.failed("The verified numbers could not be saved.")
        }
    }
}
