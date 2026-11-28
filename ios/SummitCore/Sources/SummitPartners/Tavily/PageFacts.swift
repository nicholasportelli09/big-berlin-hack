import Foundation
import SummitContract

/// An official page to read for a topic, and which of its sentences to quote.
public struct TripPage: Codable, Sendable, Equatable {
    /// Shown before each quote ("Monte Rosa hut: Summer season: ..."), so a quote never stands without its subject.
    public let name: String
    public let url: String
    /// Patterns (case-insensitive regular expressions), most important first. Only sentences that match one are
    /// quoted: a page that changed, or that carries injected advertising, adds nothing by accident.
    public let keep: [String]
    public let max: Int?
    /// Place and route names of `shared/tools.json` this page is about: a turn about one of them shows the quotes.
    public let places: [String]?
    /// Closure wording that always stands on this page and is not news ("open when the hut is closed").
    public let ignore: [String]?

    public init(name: String, url: String, keep: [String], max: Int? = nil, places: [String]? = nil,
                ignore: [String]? = nil) {
        self.name = name; self.url = url; self.keep = keep; self.max = max; self.places = places; self.ignore = ignore
    }
}

/// Quotes a page's sentences word for word. The same rules as for search snippets hold (no "safe", no all-clear, no
/// avalanche wording, no "now" / "today": Tavily may return a stored copy of the page).
enum PageFacts {
    static let defaultMax = 4

    static func notes(from content: String, page: TripPage) -> [TripBriefing.Note] {
        let all = sentences(in: content, pageURL: page.url)
        let sentences = all.filter(isQuotable)
            .map { $0.count <= BriefingText.maxSnippetLength ? $0 : BriefingText.cutAtWord($0) }
        var kept: [String] = []
        let limit = page.max ?? defaultMax
        for pattern in page.keep {
            for sentence in sentences where kept.count < limit && !kept.contains(sentence) {
                if matches(sentence, pattern) { kept.append(sentence) }
            }
        }
        // The rules that keep reassurance out ("safe", "now", avalanche wording) must never hide a closure: when one
        // is on the page but not among the quotes, a fixed sentence says so.
        let hidden = all.contains { sentence in
            isWarning(sentence) && !kept.contains(sentence) && !kept.contains(BriefingText.cutAtWord(sentence))
                && !(page.ignore ?? []).contains { matches(sentence, $0) }
        }
        // Closures before anything else (the sort is stable: otherwise the order of `keep`).
        let ordered = kept.filter(isWarning) + kept.filter { !isWarning($0) }
        return ((hidden ? [hiddenWarning] : []) + ordered).map {
            TripBriefing.Note(title: page.name, url: page.url, snippet: $0, label: page.name, places: page.places)
        }
    }

    static let hiddenWarning = "This page has a closure or warning notice. Read it before you go."

    private static let warningPattern = #"\b(closed|closures?|suspended|cancell?ed|no trains|not running|(partly|not|im) ?passable|"#
        + #"blocked|out of (service|order)|evacuat\w*|rockfall|gesperrt|geschlossen|eingestellt|fermé|chiuso)\b"#

    static func isWarning(_ sentence: String) -> Bool { matches(sentence, warningPattern) }

    static func matches(_ text: String, _ pattern: String) -> Bool {
        text.range(of: pattern, options: [.regularExpression, .caseInsensitive]) != nil
    }

    /// A line that links to another site is not the page's own statement (injected advertising does this).
    static func linksElsewhere(_ line: String, pageURL: String) -> Bool {
        func site(_ host: String) -> String { host.split(separator: ".").suffix(2).joined(separator: ".") }
        let own = site(BriefingText.domain(of: pageURL))
        guard let regex = try? NSRegularExpression(pattern: #"https?://([^/\s)>\]"?#]+)"#) else { return true }
        return regex.matches(in: line, range: NSRange(line.startIndex..., in: line)).contains { match in
            Range(match.range(at: 1), in: line).map { site(line[$0].lowercased()) != own } ?? true
        }
    }

    /// The page's sentences, line by line (a heading never runs into the next paragraph).
    static func sentences(in content: String, pageURL: String) -> [String] {
        content.split(whereSeparator: \.isNewline).flatMap { raw -> [String] in
            guard !linksElsewhere(String(raw), pageURL: pageURL) else { return [] }
            var line = BriefingText.stripClutter(String(raw))
            for (pattern, template) in [(#"<https?://[^>]*>"#, ""), (#"[*_]{1,3}"#, ""), (#"^\s*[-+•]\s+"#, ""),
                                        (#"\.(?=[A-Z][a-z])"#, ". ")] {
                line = line.replacingOccurrences(of: pattern, with: template, options: .regularExpression)
            }
            return BriefingText.sentences(in: BriefingText.normalise(line))
        }
    }

    static func isQuotable(_ sentence: String) -> Bool {
        let words = sentence.lowercased().split { !$0.isLetter }.map(String.init)
        return words.count >= 3 && BriefingText.isAllowed(sentence)
            && BriefingText.relativeTime.isDisjoint(with: words)
            && !sentence.contains("http") && !sentence.contains("@") && !sentence.lowercased().contains("iban")
    }
}

/// A timetable row that says when it applies: "28.11.2026 – 12.12.2026 Every 24 minutes from 08:24".
enum DatedRow {
    /// True when `text` starts with a date or range that does not include the day of `now` (Swiss time), or with a date
    /// that cannot be read (then nobody knows when it applies). Text that starts with no date always applies.
    static func isOutside(_ text: String, now: Date) -> Bool {
        guard PageFacts.matches(text, #"^\s*\d{1,2}\.\s?\d{1,2}\."#) else { return false }
        guard let range = range(of: text) else { return true }
        return now < range.start || now >= range.end
    }

    static func range(of text: String) -> (start: Date, end: Date)? {
        let day = #"(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})"#
        let separator = #"\s*(?:[–—‒−-]|to|until|till|bis|au|al)\s*"#
        // One date alone is a one-day row, unless something that looks like a second date follows.
        let pattern = #"^\s*"# + day + "(?:" + separator + day + #"|(?!"# + separator + #"\d))"#
        guard let regex = try? NSRegularExpression(pattern: pattern),
              let match = regex.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)) else { return nil }
        let n = (1...6).compactMap { i in Range(match.range(at: i), in: text).flatMap { Int(text[$0]) } }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "Europe/Zurich") ?? .gmt
        guard n.count == 6 || n.count == 3,
              stride(from: 0, to: n.count, by: 3).allSatisfy({ (1...31).contains(n[$0]) && (1...12).contains(n[$0 + 1]) }),
              let start = calendar.date(from: DateComponents(year: n[2], month: n[1], day: n[0])),
              let last = calendar.date(from: DateComponents(year: n[n.count - 1], month: n[n.count - 2], day: n[n.count - 3])),
              let end = calendar.date(byAdding: .day, value: 1, to: last), start < end else { return nil }
        return (start, end)
    }
}
