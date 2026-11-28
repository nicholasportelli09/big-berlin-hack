import Foundation
import SummitContract
@testable import SummitPartners
import Synchronization
import Testing

// MARK: - URLProtocol stub (no real network). Each session gets its own handler, routed by a header token,
// so suites running in parallel never see each other's requests.

struct VonageStubRequest: Sendable {
    let url: URL?
    let method: String?
    let contentType: String?
    let form: [String: String]
}

final class VonageStub: URLProtocol, @unchecked Sendable {
    typealias Handler = @Sendable (VonageStubRequest) throws -> (Int, Data)
    static let tokenHeader = "X-Vonage-Stub"
    private static let handlers = Mutex<[String: Handler]>([:])

    /// A session whose requests all go to `handler` (status code, body); a thrown URLError fails the request.
    static func session(_ handler: @escaping Handler) -> URLSession {
        let token = UUID().uuidString
        handlers.withLock { $0[token] = handler }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [VonageStub.self]
        configuration.httpAdditionalHeaders = [tokenHeader: token]
        return URLSession(configuration: configuration)
    }

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let token = request.value(forHTTPHeaderField: Self.tokenHeader) ?? ""
        guard let handler = Self.handlers.withLock({ $0[token] }) else {
            client?.urlProtocol(self, didFailWithError: URLError(.unsupportedURL))
            return
        }
        let captured = VonageStubRequest(url: request.url, method: request.httpMethod,
                                         contentType: request.value(forHTTPHeaderField: "Content-Type"),
                                         form: Self.form(Self.body(of: request)))
        do {
            let (status, data) = try handler(captured)
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1",
                                           headerFields: ["Content-Type": "application/json"])!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    override func stopLoading() {}

    private static func body(of request: URLRequest) -> Data {
        if let body = request.httpBody { return body }
        guard let stream = request.httpBodyStream else { return Data() }
        stream.open()
        defer { stream.close() }
        var data = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while stream.hasBytesAvailable {
            let read = stream.read(&buffer, maxLength: buffer.count)
            guard read > 0 else { break }
            data.append(buffer, count: read)
        }
        return data
    }

    private static func form(_ body: Data) -> [String: String] {
        let text = String(decoding: body, as: UTF8.self)
        var fields: [String: String] = [:]
        for pair in text.split(separator: "&") {
            let parts = pair.split(separator: "=", maxSplits: 1).map(String.init)
            let key = parts[0].removingPercentEncoding ?? parts[0]
            let value = parts.count > 1 ? (parts[1].replacingOccurrences(of: "+", with: " ").removingPercentEncoding ?? "") : ""
            fields[key] = value
        }
        return fields
    }
}

/// Counts and records what the stub saw (thread-safe).
final class VonageRecorder: Sendable {
    private let seen = Mutex<[VonageStubRequest]>([])
    func record(_ request: VonageStubRequest) { seen.withLock { $0.append(request) } }
    var requests: [VonageStubRequest] { seen.withLock { $0 } }
    var numbers: [String] { requests.compactMap { $0.form["to"] } }
}

enum VonageFixture {
    static let key = "k3y-abc123"
    static let secret = "s3cr3t-xyz789"
    static let number = "41791234567"

    static func reply(status: String, errorText: String? = nil, to: String = number) -> Data {
        var message: [String: String] = ["to": to, "status": status]
        if status == "0" { message["message-id"] = "msg-\(to)" }
        if let errorText { message["error-text"] = errorText }
        let body: [String: Any] = ["message-count": "1", "messages": [message]]
        return try! JSONSerialization.data(withJSONObject: body)
    }

    static func sender(_ handler: @escaping VonageStub.Handler) throws -> VonageSMSSender {
        try VonageSMSSender(apiKey: key, apiSecret: secret, session: VonageStub.session(handler))
    }

    static func report(sms: String = "SUMMIT emergency: fall near Hornli hut, 1 injured.",
                       at createdAt: Date = Date(timeIntervalSince1970: 1_795_000_000)) -> EmergencyReport {
        EmergencyReport(call: ToolCall(name: "create_emergency_report"), createdAt: createdAt, position: nil,
                        lv95: nil, nearestPlace: "Hornli hut", transcript: "my friend fell", readout: "Fall.",
                        sms: sms, cards: [])
    }
}

// MARK: - Tests

@Suite struct VonageTests {
    @Test func requestShapeIsVonageFormPost() async throws {
        let recorder = VonageRecorder()
        let sender = try VonageFixture.sender { request in
            recorder.record(request)
            return (200, VonageFixture.reply(status: "0"))
        }
        let id = try await sender.sendText("Fall at Hörnli hut & 2 hurt", to: "+41 79 123 45 67")
        #expect(id == "msg-41791234567")

        let request = try #require(recorder.requests.first)
        #expect(request.url == URL(string: "https://rest.nexmo.com/sms/json"))
        #expect(request.method == "POST")
        #expect(request.contentType == "application/x-www-form-urlencoded")
        #expect(request.form["api_key"] == VonageFixture.key)
        #expect(request.form["api_secret"] == VonageFixture.secret)
        #expect(request.form["from"] == "SUMMIT")
        #expect(request.form["to"] == "41791234567")
        #expect(request.form["text"] == "Fall at Hörnli hut & 2 hurt")
        #expect(request.form["type"] == "unicode")
    }

    @Test func plainASCIITextHasNoUnicodeType() async throws {
        let recorder = VonageRecorder()
        let sender = try VonageFixture.sender { request in
            recorder.record(request)
            return (200, VonageFixture.reply(status: "0"))
        }
        _ = try await sender.sendText("Fall at Hornli hut, LV95 2617000 / 1092000.", to: VonageFixture.number)
        #expect(recorder.requests.first?.form["type"] == nil)
        #expect(SMSText.needsUnicode("Hörnli"))
        #expect(SMSText.needsUnicode("3200 m, 45°"))
        #expect(!SMSText.needsUnicode("Line one\nLine two: 100% [ok] {x} ~ ^ | \\ @ $"))
    }

    @Test(arguments: ["+41 79 123 45 67", "0041791234567", "079 123 45 67", "41791234567", "+41 (0)79 123 45 67",
                      "079-123-45-67", "+41.79.123.45.67"])
    func normalisesSwissNumbers(_ raw: String) throws {
        #expect(try PhoneNumber.normalize(raw) == "41791234567")
    }

    @Test func normalisesOtherCountries() throws {
        #expect(try PhoneNumber.normalize("+49 151 2345 6789") == "4915123456789")
        #expect(try PhoneNumber.normalize("0151 2345 6789", defaultCountryCode: "49") == "4915123456789")
        #expect(try PhoneNumber.normalize("+39 347 123 4567") == "393471234567")
    }

    @Test(arguments: ["", "   ", "abc", "079 12a 45 67", "+41 79 123 45", "+41 79 123 45 678", "123",
                      "+0041 79 123 45 67", "+1234567890123456", "41+791234567"])
    func rejectsInvalidNumbers(_ raw: String) {
        #expect {
            try PhoneNumber.normalize(raw)
        } throws: { error in
            guard case .invalidNumber(let text) = error as? PartnerError else { return false }
            return !text.isEmpty
        }
    }

    @Test func statusZeroIsSent() async throws {
        let sender = try VonageFixture.sender { _ in (200, VonageFixture.reply(status: "0")) }
        let results = await sender.deliver("test", to: ["079 123 45 67"])
        #expect(results == [SMSDeliveryResult(number: "41791234567", messageID: "msg-41791234567", error: nil)])
        try await sender.send(VonageFixture.report(), to: ["079 123 45 67"])
    }

    @Test(arguments: [
        ("29", "Non White-listed Destination - rejected", "not on the Vonage trial account's list"),
        ("2", "Missing api_key", "did not accept the API key or secret"),
        ("4", "Bad Credentials", "did not accept the API key or secret"),
        ("9", "Partner quota exceeded", "out of credit or over its quota"),
    ])
    func rejectedStatusesSayWhyWithoutKeys(status: String, errorText: String, plain: String) async throws {
        // A hostile error text that echoes the credentials must still not leak them.
        let echoed = "\(errorText) for \(VonageFixture.key) / \(VonageFixture.secret)"
        let sender = try VonageFixture.sender { _ in (200, VonageFixture.reply(status: status, errorText: echoed)) }
        do {
            _ = try await sender.sendText("test", to: VonageFixture.number)
            Issue.record("status \(status) should fail")
        } catch let error as PartnerError {
            guard case .failed(let text) = error else { Issue.record("unexpected \(error)"); return }
            #expect(text.contains(plain))
            #expect(text.contains("status \(status)"))
            #expect(text.contains(errorText))
            #expect(!text.contains(VonageFixture.key))
            #expect(!text.contains(VonageFixture.secret))
        }
    }

    @Test func partialFailureReportsEachContact() async throws {
        let sender = try VonageFixture.sender { request in
            let to = request.form["to"] ?? ""
            return to == "41791234567"
                ? (200, VonageFixture.reply(status: "0", to: to))
                : (200, VonageFixture.reply(status: "29", errorText: "Non White-listed Destination", to: to))
        }
        let results = await sender.deliver("test", to: ["079 123 45 67", "+41 78 000 00 00", "nope"])
        #expect(results.map(\.number) == ["41791234567", "41780000000", "nope"])
        #expect(results.map(\.delivered) == [true, false, false])
        if case .invalidNumber = results[2].error {} else { Issue.record("invalid number not reported") }
        await #expect(throws: PartnerError.self) { try await sender.send(VonageFixture.report(), to: ["0780000000"]) }
    }

    @Test func httpErrorsAndOfflineAreClear() async throws {
        let offline = try VonageFixture.sender { _ in throw URLError(.notConnectedToInternet) }
        await #expect(throws: PartnerError.offline) { try await offline.sendText("t", to: VonageFixture.number) }

        let unauthorised = try VonageFixture.sender { _ in (401, Data("{}".utf8)) }
        await #expect(throws: PartnerError.failed("Vonage answered HTTP 401.")) {
            try await unauthorised.sendText("t", to: VonageFixture.number)
        }
        let garbage = try VonageFixture.sender { _ in (200, Data("not json".utf8)) }
        await #expect(throws: PartnerError.failed("Vonage sent an answer SUMMIT could not read.")) {
            try await garbage.sendText("t", to: VonageFixture.number)
        }
    }

    @Test func keysAreRequiredAndNeverPrinted() throws {
        #expect(throws: PartnerError.missingKey("VONAGE_API_KEY")) { try VonageSMSSender(apiKey: nil, apiSecret: "x") }
        #expect(throws: PartnerError.missingKey("VONAGE_API_SECRET")) { try VonageSMSSender(apiKey: "x", apiSecret: "") }
        let sender = try VonageSMSSender(apiKey: VonageFixture.key, apiSecret: VonageFixture.secret)
        var dumped = ""
        dump(sender, to: &dumped)
        for text in [String(describing: sender), String(reflecting: sender), dumped] {
            #expect(!text.contains(VonageFixture.key))
            #expect(!text.contains(VonageFixture.secret))
        }
    }

    @Test func senderIDIsCheckedAndConfigurable() async throws {
        #expect(throws: PartnerError.self) { try VonageSMSSender(apiKey: "k", apiSecret: "s", from: "SUMMIT RESCUE") }
        #expect(throws: PartnerError.self) { try VonageSMSSender(apiKey: "k", apiSecret: "s", from: "") }
        #expect(throws: PartnerError.self) { try VonageSMSSender(apiKey: "k", apiSecret: "s", from: "Zermatt-Rescue") }
        _ = try VonageSMSSender(apiKey: "k", apiSecret: "s", from: "41791234567")
        let recorder = VonageRecorder()
        let sender = try VonageSMSSender(apiKey: "k", apiSecret: "s", from: "Matterhorn", session: VonageStub.session {
            recorder.record($0)
            return (200, VonageFixture.reply(status: "0"))
        })
        _ = try await sender.sendText("t", to: VonageFixture.number)
        #expect(recorder.requests.first?.form["from"] == "Matterhorn")
    }

    @Test func trustedContactsValidateAndRoundTrip() throws {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("summit-contacts-\(UUID().uuidString)/contacts.json")
        defer { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }

        #expect(try TrustedContacts.load(from: url).contacts.isEmpty)
        let list = try TrustedContacts()
            .adding(name: "Anna", number: "079 123 45 67")
            .adding(name: "Ben", number: "+49 151 2345 6789")
            .adding(name: "Anna B.", number: "+41 79 123 45 67")   // same number: renamed, not duplicated
        #expect(list.contacts == [TrustedContact(name: "Anna B.", number: "41791234567"),
                                  TrustedContact(name: "Ben", number: "4915123456789")])
        #expect(throws: PartnerError.self) { try list.adding(name: "Bad", number: "12ab") }
        // A missing name is not a number problem (review fix: it used to be reported as .invalidNumber).
        #expect(throws: PartnerError.failed("A trusted contact needs a name.")) {
            try list.adding(name: "  ", number: "079 123 45 67")
        }

        try list.save(to: url)
        let loaded = try TrustedContacts.load(from: url)
        #expect(loaded == list)
        #expect(loaded.removing(number: "0041791234567").numbers == ["4915123456789"])

        try Data("{broken".utf8).write(to: url)
        #expect(throws: PartnerError.self) { try TrustedContacts.load(from: url) }
    }

    /// Sends ONE real SMS. Runs only with VONAGE_API_KEY, VONAGE_API_SECRET and VONAGE_TEST_TO set.
    @Test(.enabled(if: VonageLive.isConfigured, "set VONAGE_API_KEY, VONAGE_API_SECRET and VONAGE_TEST_TO"))
    func liveSendsOneTestMessage() async throws {
        let env = ProcessInfo.processInfo.environment
        let sender = try VonageSMSSender(apiKey: env["VONAGE_API_KEY"], apiSecret: env["VONAGE_API_SECRET"])
        let id = try await sender.sendText("SUMMIT test message, please ignore", to: env["VONAGE_TEST_TO"] ?? "")
        #expect(!id.isEmpty)
    }
}

enum VonageLive {
    static var isConfigured: Bool {
        let env = ProcessInfo.processInfo.environment
        return ["VONAGE_API_KEY", "VONAGE_API_SECRET", "VONAGE_TEST_TO"].allSatisfy { !(env[$0] ?? "").isEmpty }
    }
}
