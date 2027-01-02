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
   for f in [100.0,120000.0/1001.0,120.0] {precondition(automaticOrdinaryTier(fps:f,area:3840*2160)=="uhd-fast120")}
   for f in [50.0,60000.0/1001.0,60.0] {precondition(automaticOrdinaryTier(fps:f,area:1920*1080)=="hd-fast")}
   precondition(automaticOrdinaryTier(fps:59.9401,area:1920*1080)=="hd")
   precondition(automaticOrdinaryTier(fps:99.99,area:3840*2160)=="fast")
   for f in [240000.0/1001.0,240.0] {precondition(automaticOrdinaryTier(fps:f,area:1920*1080)=="hd-fast240")}
   precondition(adaptiveOrdinaryRate(base:120,tier:"hd-fast240",area:1920*1080)==120)
   precondition(adaptiveOrdinaryRate(base:120,tier:"uhd-fast120",area:3840*2160)==120)
   precondition(adaptiveOrdinaryRate(base:40,tier:"hd-fast",area:1920*1080)==40)
   let rows=[IntraQueueRow(id:"a",queue:"one",status:"waiting",confirmed:true),
     IntraQueueRow(id:"b",queue:"one",status:"running",confirmed:true),
     IntraQueueRow(id:"c",queue:"one",status:"done",confirmed:true),
     IntraQueueRow(id:"d",queue:"two",status:"waiting",confirmed:true),
     IntraQueueRow(id:"e",queue:"one",status:"waiting",confirmed:false),
     IntraQueueRow(id:"f",queue:"one",status:"failed",confirmed:true),
     IntraQueueRow(id:"g",queue:"one",status:"cancelled",confirmed:true)]
   precondition(removableIntraIDs(rows:rows,queue:"one",active:"b")==Set(["a","f","g"]))
   precondition(removableIntraIDs(rows:rows,queue:"one",active:"a",planned:Set(["a","f"]))==Set(["f"]))
   precondition(removableIntraIDs(rows:rows,queue:"two",active:"")==Set(["d"]))
   print("PASS adaptive rates, exact HFR classification and old tiers")
 }
}
