import Foundation
import SummitContract

// MARK: - Text rules

/// Team rules for web text: quoted snippets with their source only; drop any sentence with "safe" / "safely" /
/// "safety" or that reads as an all-clear; about 300 characters, cut at a sentence end.
enum BriefingText {
    static let maxSnippetLength = 300

    static let allClearPhrases = [
        "all clear", "all-clear", "no danger", "no risk", "risk-free", "risk free", "hazard-free", "no hazard",
        "danger-free", "nothing to worry", "no need to worry", "no problem", "harmless", "without risk",
        "without danger", "perfectly fine",
        // Web pages also reassure in these words; each reads as an all-clear, so the sentence goes.
        "no-risk", "zero risk", "low risk", "minimal risk", "no avalanche danger", "no avalanche risk",
        "danger free", "hazard free", "free of danger", "free of risk", "worry-free", "worry free", "no worries",
        "nothing to fear", "no crevasses", "ideal conditions", "perfect conditions", "excellent conditions",
        "good conditions", "conditions are good", "conditions are excellent", "conditions are perfect",
    ]

    /// Sites that give page clutter instead of conditions: stock photos, social media, travel aggregators.
    static let blockedDomains = ["alamy.com", "shutterstock.com", "gettyimages.com", "istockphoto.com", "facebook.com",
                                 "instagram.com", "tiktok.com", "pinterest.com", "x.com", "twitter.com",
                                 "youtube.com", "trip.com", "tripadvisor.com", "booking.com", "expedia.com"]

    /// Sentences that are page furniture, not information.
    static let boilerplate = ["subscribe", "sign in", "log in", "cookie", "newsletter", "book now", "all rights reserved",
                              "javascript", "share this", "read more", "click here", "accept all", "privacy policy",
                              "opens with", "select a product", "must-see", "ski passes"]

    /// Avalanche danger is spoken from the SLF bulletin only: no other site's avalanche wording is quoted ("mostly
    /// favourable avalanche situation" is how some phrase level 2, and it reads as an all-clear).
    static let avalancheWords = ["avalanche", "lawine", "valanga", "favourable", "favorable",
                                 "steep slope", "one person at a time"]

    /// Words that only mean something with a date.
    static let relativeTime: Set<String> = ["today", "tomorrow", "tonight", "yesterday", "currently", "now"]

    /// Is the result worth showing at all: about the region, not a blocked site, not raw data.
    static func isRelevant(_ result: TavilyResult, regionTerms: [String]?, excludeTerms: [String]? = nil) -> Bool {
        let host = domain(of: result.url).lowercased()
        if blockedDomains.contains(where: { host == $0 || host.hasSuffix("." + $0) }) { return false }
        let body = result.content.trimmingCharacters(in: .whitespacesAndNewlines)
        if body.hasPrefix("{") || body.hasPrefix("[") { return false }  // raw JSON from a data API
        let text = (result.title + " " + result.content + " " + result.url).lowercased()
        if let excluded = excludeTerms, excluded.contains(where: { text.contains($0.lowercased()) }) { return false }
        guard let terms = regionTerms, !terms.isEmpty else { return true }
        return terms.contains { text.contains($0.lowercased()) }
    }

    /// Strips web-page clutter: markdown images and links (keeps the link text), "Title:" prefixes, table bars,
    /// escape backslashes.
    static func stripClutter(_ text: String) -> String {
        var t = text
        for (pattern, template) in [(#"!\[[^\]]*\]\([^)]*\)"#, ""), (#"!\[[^\]]*\]"#, ""), (#"\[([^\]]*)\]\([^)]*\)"#, "$1"),
                                    (#"\[\[[^\]]*\]\]"#, ""), (#"(?m)^\s*Title:\s*"#, ""), (#"\s*\|\s*"#, " "),
                                    (#"\\([+*_#\[\]()])"#, "$1"), (#"\]\([^)]*\)"#, ""),
                                    (#"(?m)^\\"#, ""), (#"\[\.\.\.\]"#, " "), (#"\s{2,}"#, " ")] {
            t = t.replacingOccurrences(of: pattern, with: template, options: .regularExpression)
        }
        return t.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    static func note(from result: TavilyResult, regionTerms: [String]? = nil,
                     excludeTerms: [String]? = nil, requireTerms: [String]? = nil) -> TripBriefing.Note? {
        guard isRelevant(result, regionTerms: regionTerms, excludeTerms: excludeTerms) else { return nil }
        // "Today" on a page without a date can be days old (28 Nov: a forecast crawled days earlier).
        let undated = (result.publishedDate ?? "").isEmpty
        let snippet = clean(stripClutter(result.content), dropping: undated ? relativeTime : [])
        guard snippet.count >= 10, !domain(of: result.url).isEmpty else { return nil }  // drops leftover fragments only
        // The quoted words themselves must be about the topic, not just the page they come from. A term with a
        // leading space starts a word (" hut" is not in "shuttle").
        if let required = requireTerms, !required.isEmpty,
           !required.contains(where: { (" " + snippet.lowercased()).contains($0.lowercased()) }) { return nil }
        // The page title is stored too; it follows the same rules as the snippet (dropped when it does not).
        let title = normalise(stripClutter(result.title))
        return .init(title: isAllowed(title) ? title : "", url: result.url, snippet: snippet,
                     published: result.publishedDate, score: result.score)
    }

    /// Normalised, rule-checked, trimmed snippet ("" when nothing usable is left).
    static func clean(_ text: String, dropping words: Set<String> = []) -> String {
        let kept = sentences(in: normalise(text)).filter { sentence in
            isAllowed(sentence)
                && words.isDisjoint(with: sentence.lowercased().split { !$0.isLetter }.map(String.init))
        }
        var out = ""
        for sentence in kept {
            let candidate = out.isEmpty ? sentence : out + " " + sentence
            if candidate.count <= maxSnippetLength { out = candidate; continue }
            if out.isEmpty { out = cutAtWord(sentence) }
            break
        }
        return out
    }

    static func isAllowed(_ sentence: String) -> Bool {
        let lower = sentence.lowercased()
        return Wording.violations(in: sentence).isEmpty && !allClearPhrases.contains { lower.contains($0) }
            && !(boilerplate + avalancheWords).contains { lower.contains($0) }
    }

    static func normalise(_ text: String) -> String {
        let stripped = text.replacingOccurrences(of: "**", with: "").replacingOccurrences(of: "#", with: " ")
        return stripped.split(whereSeparator: \.isWhitespace).joined(separator: " ")
    }

    /// Splits after ".", "!" or "?" when followed by a space (or at the end).
    static func sentences(in text: String) -> [String] {
        var result: [String] = []
        var current = ""
        let chars = Array(text)
        for (i, ch) in chars.enumerated() {
            current.append(ch)
            let atEnd = i + 1 == chars.count
            if ".!?".contains(ch), atEnd || chars[i + 1] == " " {
                result.append(current.trimmingCharacters(in: .whitespaces)); current = ""
            }
        }
        let rest = current.trimmingCharacters(in: .whitespaces)
        if !rest.isEmpty { result.append(rest) }
        return result.filter { !$0.isEmpty }
    }

    /// A single over-long sentence: cut at the last word that fits and mark the cut.
    static func cutAtWord(_ sentence: String) -> String {
        let limit = maxSnippetLength - 1
        let head = String(sentence.prefix(limit))
        let cut = head.lastIndex(of: " ").map { String(head[..<$0]) } ?? head
        return cut.trimmingCharacters(in: CharacterSet(charactersIn: " ,;:-")) + "…"
    }

    static func domain(of url: String) -> String {
        guard let host = URL(string: url)?.host()?.lowercased() else { return "" }
        return host.hasPrefix("www.") ? String(host.dropFirst(4)) : host
    }

    static func message(for error: Error) -> String {
        switch error {
        case PartnerError.missingKey(let text), PartnerError.failed(let text), PartnerError.notImplemented(let text):
            return text
        case PartnerError.offline: return "No signal"
        default: return "Search failed"
        }
    }
}
