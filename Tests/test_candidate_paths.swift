import Foundation

@main struct CandidateTests {
 static func main() throws {
   let root = URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true).resolvingSymlinksInPath()
   let fm=FileManager.default
   let a=root.appendingPathComponent("VIDEO",isDirectory:true)
   let b=root.appendingPathComponent("FX5",isDirectory:true)
   try fm.createDirectory(at:a,withIntermediateDirectories:false)
   try fm.createDirectory(at:b,withIntermediateDirectories:false)
   let p=a.appendingPathComponent("Sample.mov")
   try Data("source".utf8).write(to:p)
   let expected=root.appendingPathComponent("VIDEO_PendingReview",isDirectory:true)
   precondition(adjacentCandidate(source:p).path==expected.path)
   let first=try prepareAdjacentCandidate(source:p)
   precondition(first==expected.path)
   let next=try prepareAdjacentCandidate(source:p)
   precondition(next==first)
   let occupied=root.appendingPathComponent("FX5_PendingReview",isDirectory:true)
   try fm.createDirectory(at:occupied,withIntermediateDirectories:false)
   try Data("keep".utf8).write(to:occupied.appendingPathComponent("personal.txt"))
   do { _=try prepareAdjacentCandidate(source:b.appendingPathComponent("Sample.mov")); fatalError("accepted occupied folder") }
   catch { print("Occupied folder refused") }
   precondition(isReviewDirectory("VIDEO_缩印候选"))
   precondition(isReviewDirectory("VIDEO_PendingReview"))
   precondition(isReviewDirectory("VIDEO_PENDINGREVIEW"))
   precondition(!isReviewDirectory("VIDEO"))
   let old=root.appendingPathComponent("OLD_缩印候选",isDirectory:true)
   try fm.createDirectory(at:old,withIntermediateDirectories:false)
   let oldFile=old.appendingPathComponent("old.mov")
   try Data("old export".utf8).write(to:oldFile)
   do { _=try prepareAdjacentCandidate(source:oldFile); fatalError("old output accepted as input") } catch { print("Legacy candidate folder refused") }
   let oldBytes=try Data(contentsOf:oldFile)
   precondition(oldBytes==Data("old export".utf8))
   let original=try Data(contentsOf:p)
   precondition(original==Data("source".utf8))
   precondition(adaptiveOrdinaryRate(base:30,tier:"hd",area:1920*1080)==30)
   precondition(adaptiveOrdinaryRate(base:30,tier:"hd",area:1080*1920)==30)
   precondition(adaptiveOrdinaryRate(base:50,tier:"uhd",area:3840*2160)==50)
   precondition(adaptiveOrdinaryRate(base:50,tier:"uhd",area:4096*2160)==53.3)
   precondition(adaptiveOrdinaryRate(base:80,tier:"fast",area:3840*2160)==80)
   print("PASS adjacent/reuse/occupied/source untouched; 5 adaptive rate cases")
 }
}
