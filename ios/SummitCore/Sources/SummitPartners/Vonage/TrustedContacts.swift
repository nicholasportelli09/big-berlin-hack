import Foundation

/// Phone numbers as Vonage wants them: E.164 digits without "+", e.g. "41791234567".
///
/// Accepted: "+41 79 123 45 67", "0041791234567", "079 123 45 67" (national, gets the default country code),
/// "+41 (0)79 123 45 67", and an already normalised "41791234567". Spaces, dashes, dots, slashes and brackets
/// are ignored. Anything else (letters, too short, too long, a Swiss number of the wrong length) is rejected.
public enum PhoneNumber {
    public static let swissCountryCode = "41"
    private static let separators = Set<Character>(" -./()\u{00A0}")
    /// E.164: at most 15 digits including the country code; 8 is the shortest real-world full number.
    private static let digitRange = 8...15
    /// Swiss numbers: 41 + 9 national digits.
    private static let swissLength = 11

    public static func normalize(_ raw: String, defaultCountryCode: String = swissCountryCode) throws -> String {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { throw PartnerError.invalidNumber("The phone number is empty.") }
        let cleaned = String(trimmed.replacingOccurrences(of: "(0)", with: "").filter { !separators.contains($0) })
        let digits = try international(cleaned, raw: trimmed, defaultCountryCode: defaultCountryCode)
        guard digitRange.contains(digits.count) else {
            throw PartnerError.invalidNumber("\"\(trimmed)\" has \(digits.count) digits; a full phone number has 8 to 15.")
        }
        if digits.hasPrefix(swissCountryCode), digits.count != swissLength {
            throw PartnerError.invalidNumber("\"\(trimmed)\" is not a Swiss number: after +41 come exactly 9 digits.")
        }
        return digits
    }

    private static func international(_ cleaned: String, raw: String, defaultCountryCode: String) throws -> String {
        let body: String
        if cleaned.hasPrefix("+") {
            body = String(cleaned.dropFirst())
        } else if cleaned.hasPrefix("00") {
            body = String(cleaned.dropFirst(2))
        } else if cleaned.hasPrefix("0") {
            body = defaultCountryCode + cleaned.dropFirst()
        } else {
            body = cleaned
        }
        guard !body.isEmpty, body.allSatisfy({ $0.isASCII && $0.isNumber }) else {
            throw PartnerError.invalidNumber("\"\(raw)\" is not a phone number: use digits, e.g. +41 79 123 45 67.")
        }
        guard !body.hasPrefix("0") else {
            throw PartnerError.invalidNumber("\"\(raw)\" has no valid country code after the international prefix.")
        }
        return body
    }
}

/// One person the user chose to receive their emergency report by SMS.
public struct TrustedContact: Codable, Sendable, Equatable, Identifiable {
    public let name: String
    /// Normalised E.164 digits without "+".
    public let number: String
    public var id: String { number }

    public init(name: String, number: String) {
        self.name = name; self.number = number
    }
}

/// The user's trusted contacts, saved as JSON at a caller-given URL: `{"contacts": [{"name", "number"}]}`.
/// Value type: `adding` / `removing` return a new list; `save(to:)` writes it atomically.
public struct TrustedContacts: Codable, Sendable, Equatable {
    public static let maxNameLength = 60
    public let contacts: [TrustedContact]

    public init(contacts: [TrustedContact] = []) { self.contacts = contacts }

    /// The numbers to send to, in the order the user added them.
    public var numbers: [String] { contacts.map(\.number) }

    /// Reads the list; a missing file is an empty list. A file that exists but cannot be read is an error.
    public static func load(from url: URL) throws -> TrustedContacts {
        guard FileManager.default.fileExists(atPath: url.path) else { return TrustedContacts() }
        do {
            return try JSONDecoder().decode(TrustedContacts.self, from: Data(contentsOf: url))
        } catch {
            throw PartnerError.failed("The trusted contacts file could not be read (\(url.lastPathComponent)).")
        }
    }

    public func save(to url: URL) throws {
        do {
            try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
            try encoder.encode(self).write(to: url, options: .atomic)
        } catch {
            throw PartnerError.failed("The trusted contacts could not be saved (\(url.lastPathComponent)).")
        }
    }

    /// Adds a contact (number normalised and checked). Adding a number that is already there renames it.
    public func adding(name: String, number: String,
                       defaultCountryCode: String = PhoneNumber.swissCountryCode) throws -> TrustedContacts {
        let cleanName = name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cleanName.isEmpty else { throw PartnerError.failed("A trusted contact needs a name.") }
        guard cleanName.count <= Self.maxNameLength else {
            throw PartnerError.failed("A contact name can be at most \(Self.maxNameLength) characters.")
        }
        let normalised = try PhoneNumber.normalize(number, defaultCountryCode: defaultCountryCode)
        let contact = TrustedContact(name: cleanName, number: normalised)
        if contacts.contains(where: { $0.number == normalised }) {
            return TrustedContacts(contacts: contacts.map { $0.number == normalised ? contact : $0 })
        }
        return TrustedContacts(contacts: contacts + [contact])
    }

    /// Removes a contact by number, written any accepted way ("079 123 45 67" removes "41791234567").
    public func removing(number: String, defaultCountryCode: String = PhoneNumber.swissCountryCode) -> TrustedContacts {
        let target = (try? PhoneNumber.normalize(number, defaultCountryCode: defaultCountryCode)) ?? number
        return TrustedContacts(contacts: contacts.filter { $0.number != target })
    }
}
