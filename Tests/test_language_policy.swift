import Foundation
@main struct TestLanguagePolicy { static func main() {
  for p in ["zh", "zh-Hans", "zh-Hant", "zh-CN", "zh-TW", "zh_HK"] {precondition(!LanguagePolicy.defaultEnglish([p,"en-US"]))}
  for p in ["en-US","ja-JP","fr-FR","ko-KR"] {precondition(LanguagePolicy.defaultEnglish([p,"zh-Hans"]))}
  precondition(LanguagePolicy.defaultEnglish([]));precondition(LanguagePolicy.resolve(false,preferred:["en-US"]) == false);precondition(LanguagePolicy.resolve(true,preferred:["zh-Hans"]) == true)
  print("PASS preference variants, primary language only, empty->EN, explicit saved language preserved")
}}
