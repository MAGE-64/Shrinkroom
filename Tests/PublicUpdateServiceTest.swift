import Foundation
@main struct ServiceTest {
  @MainActor static func main() async {
    let s=UpdateService()
    precondition(s.currentVersion=="0.7.6" && !s.privateAccess && !s.automatic)
    s.checkIfDue();precondition(!s.checking && s.outcome==nil)
    s.check()
    let start=ContinuousClock().now
    while s.checking && start.duration(to:ContinuousClock().now) < .seconds(65) {
      try? await Task.sleep(for:.milliseconds(100))
    }
    precondition(!s.checking && s.outcome == .current && s.checkedDate != nil)
    let checked=s.checkedDate;s.setAutomatic(true);s.checkIfDue()
    precondition(!s.checking && s.checkedDate==checked)
    s.setAutomatic(false)
    print("PASS compiled UpdateService entry: public default, automatic off, manual check current, at-most-daily automatic")
  }
}
