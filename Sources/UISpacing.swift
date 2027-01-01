import SwiftUI

/// Shared visual rhythm; all values are points. Text can grow to its intrinsic height.
enum UIGrid {
  static let tight: CGFloat = 4       // label / supporting text, consecutive lines
  static let row: CGFloat = 8         // equivalent controls and rows
  static let group: CGFloat = 12      // independent functional groups within a card
  static let section: CGFloat = 16    // between cards / major sections
  static let page: CGFloat = 20       // outer page insets
  static let sidebarInset: CGFloat = 16
  static let rowHeight: CGFloat = 28  // minimum, never a fixed text height
  static let queueControl: CGFloat = 30
}
