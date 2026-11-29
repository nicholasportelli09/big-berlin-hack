import Foundation
@testable import SummitPartners
import Synchronization
import Testing

// MARK: - URLProtocol stub for Verify v2 (no real network), one handler per session.

struct VerifyStubRequest: Sendable {
    let url: URL?
    let method: String?
    let authorization: String?
    let json: [String: String]
    let workflow: [[String: String]]
}

final class VerifyStub: URLProtocol, @unchecked Sendable {
    typealias Handler = @Sendable (VerifyStubRequest) throws -> (Int, String)
    static let tokenHeader = "X-Verify-Stub"
    private static let handlers = Mutex<[String: Handler]>([:])

    static func session(_ handler: @escaping Handler) -> URLSession {
        let token = UUID().uuidString
        handlers.withLock { $0[token] = handler }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [VerifyStub.self]
        configuration.httpAdditionalHeaders = [tokenHeader: token]
        return URLSession(configuration: configuration)
    }

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}

    override func startLoading() {
        let token = request.value(forHTTPHeaderField: Self.tokenHeader) ?? ""
        guard let handler = Self.handlers.withLock({ $0[token] }) else {
            client?.urlProtocol(self, didFailWithError: URLError(.unsupportedURL)); return
        }
        let object = (try? JSONSerialization.jsonObject(with: Self.body(of: request))) as? [String: Any] ?? [:]
        let json = object.compactMapValues { value -> String? in
            if let s = value as? String { return s }
            if let n = value as? NSNumber { return n.stringValue }
            return nil
        }
        let workflow = (object["workflow"] as? [[String: String]]) ?? []
        do {
            let (status, text) = try handler(VerifyStubRequest(
                url: request.url, method: request.httpMethod,
                authorization: request.value(forHTTPHeaderField: "Authorization"), json: json, workflow: workflow))
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1",
                                           headerFields: ["Content-Type": "application/json"])!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Data(text.utf8))
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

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
}

private let key = "test-key-123"
private let secret = "test-secret-456"

private func client(_ handler: @escaping VerifyStub.Handler) throws -> VonageVerifyClient {
    try VonageVerifyClient(apiKey: key, apiSecret: secret, session: VerifyStub.session(handler))
}

/// A fake Verify v2 server: one code per request id, a 5-minute life counted by a clock the test moves.
private final class FakeVerify: Sendable {
    let code = "482913"
    let seen = Mutex<[VerifyStubRequest]>([])
    let expired = Mutex(false)

    func handle(_ request: VerifyStubRequest) throws -> (Int, String) {
        seen.withLock { $0.append(request) }
        let path = request.url?.path() ?? ""
        if path == "/v2/verify" { return (202, #"{"request_id":"req-1"}"#) }
        guard path == "/v2/verify/req-1" else { return (404, #"{"title":"Not Found"}"#) }
        if expired.withLock({ $0 }) { return (404, #"{"title":"Not Found","detail":"Request was not found or it has been verified already."}"#) }
        if request.json["code"] == code { return (200, #"{"request_id":"req-1","status":"completed"}"#) }
        return (400, #"{"title":"Invalid Code","detail":"The code you provided does not match the expected value."}"#)
    }
}

@Suite("Vonage Verify (2FA for the emergency contact)")
struct VonageVerifyTests {
    @Test("start sends an SMS workflow to the normalised number, with Basic auth")
    func start() async throws {
        let fake = FakeVerify()
        let verifier = try client(fake.handle)
        let id = try await verifier.start(number: "079 123 45 67")
        #expect(id == "req-1")
        let request = try #require(fake.seen.withLock { $0.first })
        #expect(request.url?.absoluteString == "https://api.nexmo.com/v2/verify")
        #expect(request.method == "POST")
        #expect(request.workflow == [["channel": "sms", "to": "41791234567"]])
        #expect(request.json["brand"] == "SUMMIT")
        #expect(request.json["code_length"] == "6")
        let basic = Data("\(key):\(secret)".utf8).base64EncodedString()
        #expect(request.authorization == "Basic \(basic)")
    }

    @Test("the right code verifies the number")
    func rightCode() async throws {
        let fake = FakeVerify()
        let verifier = try client(fake.handle)
        let id = try await verifier.start(number: "+41 79 123 45 67")
        #expect(try await verifier.check(requestID: id, code: " 482 913 ") == .verified)
        #expect(fake.seen.withLock { $0.last?.url?.path() } == "/v2/verify/req-1")
    }

    @Test("a wrong code is wrongCode and the right one still works after it")
    func wrongCode() async throws {
        let fake = FakeVerify()
        let verifier = try client(fake.handle)
        let id = try await verifier.start(number: "+41 79 123 45 67")
        #expect(try await verifier.check(requestID: id, code: "111111") == .wrongCode)
        #expect(try await verifier.check(requestID: id, code: "12ab") == .wrongCode)
        #expect(try await verifier.check(requestID: id, code: "482913") == .verified)
    }

    @Test("an expired or used-up code is expired (404 and 410)")
    func expiry() async throws {
        let fake = FakeVerify()
        let verifier = try client(fake.handle)
        let id = try await verifier.start(number: "+41 79 123 45 67")
        fake.expired.withLock { $0 = true }
        #expect(try await verifier.check(requestID: id, code: "482913") == .expired)
        let gone = try client { _ in (410, #"{"title":"Gone","detail":"An incorrect code has been provided too many times."}"#) }
        #expect(try await gone.check(requestID: "req-2", code: "000000") == .expired)
    }

    @Test("no network is PartnerError.offline, for start and check")
    func noNetwork() async throws {
        let verifier = try client { _ in throw URLError(.notConnectedToInternet) }
        await #expect(throws: PartnerError.offline) { try await verifier.start(number: "+41 79 123 45 67") }
        await #expect(throws: PartnerError.offline) { try await verifier.check(requestID: "req-1", code: "482913") }
    }

    @Test("no key or no secret is missingKey, and no request is made")
    func noKey() throws {
        #expect(throws: PartnerError.missingKey("VONAGE_API_KEY")) { try VonageVerifyClient(apiKey: nil, apiSecret: secret) }
        #expect(throws: PartnerError.missingKey("VONAGE_API_KEY")) { try VonageVerifyClient(apiKey: "", apiSecret: secret) }
        #expect(throws: PartnerError.missingKey("VONAGE_API_SECRET")) { try VonageVerifyClient(apiKey: key, apiSecret: nil) }
    }

    @Test("bad auth and other errors never show the key or secret")
    func errorsAreScrubbed() async throws {
        let bad = try client { _ in (401, #"{"title":"Unauthorized"}"#) }
        await #expect(throws: PartnerError.failed("Vonage did not accept the API key or secret.")) {
            try await bad.start(number: "+41 79 123 45 67")
        }
        let echo = try client { _ in (500, "{\"title\":\"Error\",\"detail\":\"key \(key) secret \(secret)\"}") }
        do {
            _ = try await echo.start(number: "+41 79 123 45 67")
            Issue.record("expected an error")
        } catch let error as PartnerError {
            let text = String(describing: error)
            #expect(!text.contains(key) && !text.contains(secret))
        }
        let verifier = try client { _ in (202, "{}") }
        #expect(!String(describing: verifier).contains(key))
        #expect(!String(reflecting: verifier).contains(secret))
    }

    @Test("an invalid number fails before any request")
    func invalidNumber() async throws {
        let fake = FakeVerify()
        let verifier = try client(fake.handle)
        await #expect(throws: PartnerError.self) { try await verifier.start(number: "abc") }
        #expect(fake.seen.withLock { $0.isEmpty })
    }

    @Test("verified numbers save, load, and a missing file is empty")
    func verifiedNumbers() throws {
        let url = FileManager.default.temporaryDirectory.appending(path: "verified-\(UUID().uuidString)/v.json")
        #expect(VerifiedNumbers.load(from: url).numbers.isEmpty)
        let list = VerifiedNumbers().adding("41791234567").adding("41791234567").adding("447700900000")
        #expect(list.numbers == ["41791234567", "447700900000"])
        try list.save(to: url)
        #expect(VerifiedNumbers.load(from: url) == list)
        #expect(!list.removing("41791234567").contains("41791234567"))
        try? FileManager.default.removeItem(at: url.deletingLastPathComponent())
    }
}
