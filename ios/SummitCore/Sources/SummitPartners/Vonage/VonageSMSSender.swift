import Foundation
import SummitContract

/// The result of sending one text to one contact.
public struct SMSDeliveryResult: Sendable, Equatable {
    /// The normalised number, or what the caller gave when it could not be normalised.
    public let number: String
    /// Vonage's message id when the message was accepted.
    public let messageID: String?
    public let error: PartnerError?
    public var delivered: Bool { error == nil }

    public init(number: String, messageID: String?, error: PartnerError?) {
        self.number = number; self.messageID = messageID; self.error = error
    }
}

/// Sends the emergency report's SMS text through Vonage's SMS API (`POST https://rest.nexmo.com/sms/json`).
/// One request per contact, so a partial failure can be retried for the failed numbers only (`ReportOutbox`).
/// Online only: the app calls it when there is signal. The key and secret never appear in errors or logs.
public struct VonageSMSSender: ReportSender, TextMessageSender, CustomStringConvertible, CustomDebugStringConvertible,
    CustomReflectable {
    public static let endpoint = URL(string: "https://rest.nexmo.com/sms/json")!
    public static let defaultSender = "SUMMIT"
    static let requestTimeout: TimeInterval = 20

    private let apiKey: String
    private let apiSecret: String
    public let from: String
    public let defaultCountryCode: String
    private let session: URLSession

    /// - Parameters:
    ///   - apiKey / apiSecret: from `SummitSecrets` (`vonageAPIKey`, `vonageAPISecret`); missing ones throw.
    ///   - from: alphanumeric sender id (1 to 11 letters or digits), or a phone number of up to 15 digits.
    ///   - session: inject one for tests (a `URLProtocol` stub on an ephemeral configuration).
    public init(apiKey: String?, apiSecret: String?, from: String = VonageSMSSender.defaultSender,
                defaultCountryCode: String = PhoneNumber.swissCountryCode, session: URLSession = .shared) throws {
        guard let apiKey, !apiKey.isEmpty else { throw PartnerError.missingKey("VONAGE_API_KEY") }
        guard let apiSecret, !apiSecret.isEmpty else { throw PartnerError.missingKey("VONAGE_API_SECRET") }
        guard Self.isValidSender(from) else {
            throw PartnerError.failed("The SMS sender id \"\(from)\" must be 1 to 11 letters or digits (or a number of up to 15 digits).")
        }
        self.apiKey = apiKey; self.apiSecret = apiSecret; self.from = from
        self.defaultCountryCode = defaultCountryCode; self.session = session
    }

    // MARK: Keys stay out of prints, dumps and debugger output.

    public var description: String { "VonageSMSSender(from: \(from), key: redacted)" }
    public var debugDescription: String { description }
    public var customMirror: Mirror { Mirror(self, children: ["from": from], displayStyle: .struct) }

    // MARK: Sending

    /// ReportSender: sends the report's SMS to every contact. Throws when any contact failed, naming which.
    public func send(_ report: EmergencyReport, to contacts: [String]) async throws {
        let results = await deliver(report.sms, to: contacts)
        let failures = results.filter { !$0.delivered }
        guard !failures.isEmpty else { return }
        if failures.allSatisfy({ $0.error == .offline }) { throw PartnerError.offline }
        let reasons = failures.map { "\($0.number): \($0.error.map(Self.plainText) ?? "unknown error")" }
        throw PartnerError.failed("Sent to \(results.count - failures.count) of \(results.count) contacts. "
            + reasons.joined(separator: " "))
    }

    /// Sends `text` to each contact, one request each, and reports every contact's result.
    public func deliver(_ text: String, to contacts: [String]) async -> [SMSDeliveryResult] {
        var results: [SMSDeliveryResult] = []
        for contact in contacts {
            do {
                let number = try PhoneNumber.normalize(contact, defaultCountryCode: defaultCountryCode)
                do {
                    let id = try await sendText(text, to: number)
                    results.append(SMSDeliveryResult(number: number, messageID: id, error: nil))
                } catch {
                    results.append(SMSDeliveryResult(number: number, messageID: nil, error: Self.partnerError(error)))
                }
            } catch {
                results.append(SMSDeliveryResult(number: contact, messageID: nil, error: Self.partnerError(error)))
            }
        }
        return results
    }

    /// TextMessageSender: one SMS to one number. Returns Vonage's message id.
    public func sendText(_ text: String, to number: String) async throws -> String {
        let to = try PhoneNumber.normalize(number, defaultCountryCode: defaultCountryCode)
        guard !text.isEmpty else { throw PartnerError.failed("The SMS text is empty.") }
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: request(text: text, to: to))
        } catch let error as URLError {
            throw Self.transportError(error)
        } catch {
            throw PartnerError.failed("Could not reach Vonage.")
        }
        if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
            throw PartnerError.failed(scrub("Vonage answered HTTP \(http.statusCode)."))
        }
        return try VonageResponse.messageID(from: data, scrub: scrub)
    }

    // MARK: Request

    func request(text: String, to: String) -> URLRequest {
        var fields: [(String, String)] = [
            ("api_key", apiKey), ("api_secret", apiSecret), ("from", from), ("to", to), ("text", text),
        ]
        if SMSText.needsUnicode(text) { fields.append(("type", "unicode")) }
        var request = URLRequest(url: Self.endpoint, timeoutInterval: Self.requestTimeout)
        request.httpMethod = "POST"
        request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        request.setValue(WebIdentity.userAgent, forHTTPHeaderField: "User-Agent")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.httpBody = Data(FormEncoding.encode(fields).utf8)
        return request
    }

    /// Removes the key and secret from any text that might leave this type (Vonage error texts included).
    private func scrub(_ text: String) -> String {
        text.replacingOccurrences(of: apiKey, with: "[redacted]").replacingOccurrences(of: apiSecret, with: "[redacted]")
    }

    // MARK: Helpers

    static func isValidSender(_ from: String) -> Bool {
        guard !from.isEmpty, from.allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber) }) else { return false }
        return from.allSatisfy(\.isNumber) ? from.count <= 15 : from.count <= 11
    }

    static func transportError(_ error: URLError) -> PartnerError {
        switch error.code {
        case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed, .internationalRoamingOff,
             .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed, .timedOut:
            return .offline
        default:
            return .failed("Could not reach Vonage (network error \(error.code.rawValue)).")
        }
    }

    static func partnerError(_ error: Error) -> PartnerError {
        (error as? PartnerError) ?? .failed("Sending the SMS failed.")
    }

    /// No exhaustive switch, so new PartnerError cases elsewhere do not break this file.
    static func plainText(_ error: PartnerError) -> String {
        if case .failed(let text) = error { return text }
        if case .invalidNumber(let text) = error { return text }
        if case .missingKey(let name) = error { return "\(name) is missing." }
        if error == .offline { return "no signal." }
        return String(describing: error)
    }
}

/// Vonage's answer: `{"message-count": "1", "messages": [{"to", "message-id", "status": "0", "error-text"?}]}`.
enum VonageResponse {
    private struct Body: Decodable {
        let messages: [Message]
    }

    private struct Message: Decodable {
        let status: String
        let messageID: String?
        let errorText: String?

        enum CodingKeys: String, CodingKey {
            case status, messageID = "message-id", errorText = "error-text"
        }
    }

    /// The first part's message id when every part has status "0"; otherwise a plain-language error.
    static func messageID(from data: Data, scrub: (String) -> String) throws -> String {
        guard let body = try? JSONDecoder().decode(Body.self, from: data), let first = body.messages.first else {
            throw PartnerError.failed("Vonage sent an answer SUMMIT could not read.")
        }
        if let rejected = body.messages.first(where: { $0.status != "0" }) {
            throw PartnerError.failed(scrub(explain(status: rejected.status, errorText: rejected.errorText)))
        }
        return first.messageID ?? ""
    }

    static func explain(status: String, errorText: String?) -> String {
        let detail = " (Vonage status \(status)" + (errorText.map { ": \($0)" } ?? "") + ")"
        switch status {
        case "1":
            return "Vonage is sending too fast and held the message back; it will be retried." + detail
        case "2", "4":
            return "Vonage did not accept the API key or secret. Check VONAGE_API_KEY and VONAGE_API_SECRET." + detail
        case "3":
            return "Vonage rejected the message as invalid." + detail
        case "6", "7":
            return "Vonage cannot send to this number." + detail
        case "8":
            return "The Vonage account is barred from sending." + detail
        case "9":
            return "The Vonage account is out of credit or over its quota." + detail
        case "15":
            return "Vonage did not accept the sender id." + detail
        case "29":
            return "This number is not on the Vonage trial account's list of allowed test numbers. "
                + "Add it under Test numbers in the Vonage dashboard, or upgrade the account." + detail
        default:
            return "Vonage did not send the message." + detail
        }
    }
}

/// `application/x-www-form-urlencoded`: only unreserved characters stay as they are; everything else is
/// percent-encoded as UTF-8 (so "+" and "&" in the text cannot break the form).
enum FormEncoding {
    private static let unreserved = CharacterSet(
        charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")

    static func encode(_ fields: [(String, String)]) -> String {
        fields.map { "\(escape($0.0))=\(escape($0.1))" }.joined(separator: "&")
    }

    static func escape(_ value: String) -> String {
        value.addingPercentEncoding(withAllowedCharacters: unreserved) ?? ""
    }
}

/// Which SMS encoding a text needs.
public enum SMSText {
    /// True when the text has anything outside plain ASCII that GSM-7 carries (letters, digits, punctuation,
    /// newlines). Deliberately strict: GSM-7 has a few accented letters (ä, ö, ü, é ...), but carriers render them
    /// unevenly, and a rescue text must arrive exactly, so any non-ASCII ("Hörnli", "°") goes as unicode.
    public static func needsUnicode(_ text: String) -> Bool {
        text.unicodeScalars.contains { scalar in
            let value = scalar.value
            let printable = (0x20...0x7E).contains(value) && scalar != "`"
            return !(printable || scalar == "\n" || scalar == "\r")
        }
    }
}
