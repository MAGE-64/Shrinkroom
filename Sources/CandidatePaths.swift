import Foundation

struct IntraQueueRow {
  let id:String,queue:String,status:String,confirmed:Bool
}
func removableIntraIDs(rows:[IntraQueueRow],queue:String,active:String,planned:Set<String>?=nil)->Set<String> {
  Set(rows.filter{ $0.queue==queue && $0.id != active && $0.confirmed &&
    ["waiting","failed","cancelled"].contains($0.status) && (planned?.contains($0.id) ?? true) }.map(\.id))
}

func automaticOrdinaryTier(fps:Double,area:Double)->String {
  let hd=1920.0*1080.0
  if area <= hd*1.25 {
    if [240000.0/1001.0,240.0].contains(fps) {return "hd-fast240"}
    if [50.0,60000.0/1001.0,60.0].contains(fps) {return "hd-fast"}
    return "hd"
  }
  if [100.0,120000.0/1001.0,120.0].contains(fps) {return "uhd-fast120"}
  return fps <= 30.01 ? "uhd" : "fast"
}

func adaptiveOrdinaryRate(base: Double, tier: String, area: Double) -> Double {
  let hd = 1920.0*1080.0, uhd = 3840.0*2160.0
  guard area.isFinite && area > 0 && base.isFinite && base > 0 else { return base }
  let standard: Double
  if area <= hd { standard = 30 * sqrt(area / hd) }
  else if area <= uhd { standard = 30 + 20 * (area-hd)/(uhd-hd) }
  else { standard = 50 * area/uhd }
  let target = ["fast","uhd-fast120"].contains(tier) ? base * area/uhd : base * standard/(["hd","hd-fast","hd-fast240"].contains(tier) ? 30 : 50)
  return max(1, (target*10).rounded()/10)
}
func isReviewDirectory(_ name: String) -> Bool {
  name.hasSuffix("_缩印候选") || name.lowercased().hasSuffix("_pendingreview") || name.hasPrefix("Archive-")
}
func adjacentCandidate(source: URL) -> URL {
  let dir = source.deletingLastPathComponent()
  return dir.deletingLastPathComponent().appendingPathComponent(dir.lastPathComponent + "_PendingReview",isDirectory:true)
}
func realLocalDirectory(_ u: URL) -> Bool {
  u.standardizedFileURL.path == u.path && u.resolvingSymlinksInPath().path == u.path &&
  (try? u.resourceValues(forKeys:[.volumeIsLocalKey,.isDirectoryKey]).volumeIsLocal) == true &&
  (try? u.resourceValues(forKeys:[.isDirectoryKey]).isDirectory) == true
}
func sameVolume(_ a: URL,_ b: URL) -> Bool {
  let fm=FileManager.default
  guard let x=(try? fm.attributesOfFileSystem(forPath:a.path))?[.systemNumber] as? NSNumber,
        let y=(try? fm.attributesOfFileSystem(forPath:b.path))?[.systemNumber] as? NSNumber else { return false }
  return x==y
}
func prepareAdjacentCandidate(source: URL) throws -> String {
  let fm = FileManager.default
  let sourceDir = source.deletingLastPathComponent()
  let parent = sourceDir.deletingLastPathComponent()
  let u = adjacentCandidate(source:source)
  let marker = u.appendingPathComponent(".archive-studio-candidates-v1")
  guard realLocalDirectory(sourceDir), realLocalDirectory(parent), sameVolume(sourceDir,parent), sourceDir.path != parent.path,
        !isReviewDirectory(sourceDir.lastPathComponent), sourceDir.path != fm.homeDirectoryForCurrentUser.path,
        u.path == u.standardizedFileURL.path,
        !fm.fileExists(atPath:u.path) || realLocalDirectory(u)
  else { throw CocoaError(.fileWriteNoPermission) }
  if !fm.fileExists(atPath:u.path) {
    do { try fm.createDirectory(at:u,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700]) }
    catch { if !realLocalDirectory(u) { throw error } }
  }
  guard realLocalDirectory(u) && sameVolume(sourceDir,u) && !u.resolvingSymlinksInPath().path.hasPrefix(sourceDir.path + "/") else {
    throw CocoaError(.fileWriteNoPermission)
  }
  let expected = Data(sourceDir.path.utf8)
  if fm.fileExists(atPath:marker.path) {
    guard marker.resolvingSymlinksInPath().path == marker.path,
          let meta = try? fm.attributesOfItem(atPath:marker.path),
          meta[.type] as? FileAttributeType == .typeRegular,
          (meta[.referenceCount] as? NSNumber)?.intValue == 1,
          (meta[.size] as? NSNumber)?.intValue == expected.count,
          try Data(contentsOf:marker) == expected
    else { throw CocoaError(.fileWriteFileExists) }
  } else {
    guard try fm.contentsOfDirectory(atPath:u.path).isEmpty else { throw CocoaError(.fileWriteFileExists) }
    try expected.write(to:marker,options:.withoutOverwriting)
  }
  return u.path
}

func folderStamp(_ path:String)->String? {
  guard realLocalDirectory(URL(fileURLWithPath:path,isDirectory:true)),
        let attr=try? FileManager.default.attributesOfItem(atPath:path),
        let volume=attr[.systemNumber] as? NSNumber,
        let inode=attr[.systemFileNumber] as? NSNumber else {return nil}
  return volume.stringValue+"-"+inode.stringValue
}
