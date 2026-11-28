import Foundation

/// Team rule (DECISIONS, BRIEF): nothing the app says or shows contains "safe", "safely" or "safety", and the app
/// never gives an all-clear. Every spoken sentence passes through `Wording.check` before it reaches the voice.
public enum Wording {
    public static let cannotHelp = "I can help with the map, the avalanche bulletin, terrain and emergencies."
    public static let didNotUnderstand = "Sorry, I did not get that. Please say it again."
    public static let notBuiltYet = "That part of the app is not ready yet."
    public static let noHazardRecognised =
        "No hazard recognised in this photo. The camera can miss things; check it yourself."

    private static let banned = ["safe", "safely", "safety"]

    /// The banned words found in `text` (whole words, any case). Empty = fine.
    public static func violations(in text: String) -> [String] {
        let words = text.lowercased().split { !$0.isLetter }.map(String.init)
        return banned.filter { words.contains($0) }
    }

    /// Returns the text if it follows the rules, otherwise a neutral replacement, so a bad stored string or tool
    /// output can never be spoken.
    public static func check(_ text: String) -> String {
        violations(in: text).isEmpty ? text : "Check the card on screen."
    }
}
