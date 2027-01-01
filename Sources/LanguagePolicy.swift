import Foundation

// Only the first macOS preferred language determines a fresh profile. No location or network lookup.
enum LanguagePolicy {
  static func defaultEnglish(_ preferred: [String] = Locale.preferredLanguages) -> Bool {
    guard let first = preferred.first else { return true }
    let primary = first.lowercased().split(whereSeparator: { $0 == "-" || $0 == "_" }).first
    return primary != "zh"
  }
  static func resolve(_ saved: Bool?, preferred: [String] = Locale.preferredLanguages) -> Bool {
    saved ?? defaultEnglish(preferred)
  }
}
