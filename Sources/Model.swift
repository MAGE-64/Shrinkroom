import Foundation
import SwiftUI
import UniformTypeIdentifiers

let fm = FileManager.default
let home = fm.homeDirectoryForCurrentUser
let demo = CommandLine.arguments.contains("--isolated-demo")
let base =
  scoped
  ? scopeProfile
  : demo
    ? Bundle.main.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
      .appendingPathComponent("work/UITest")
    : home.appendingPathComponent("Library/Application Support/Shrinkroom074Internal")
let config = base.appendingPathComponent("Library.json")
let history = base.appendingPathComponent("History.log")

func bytes(_ n: Int64) -> String { ByteCountFormatter.string(fromByteCount: n, countStyle: .file) }
func duration(_ seconds: Double) -> String {
  guard seconds.isFinite && seconds >= 0 && seconds < 1e10 else { return "—" }
  let s = Int(seconds)
  return String(format: "%02d:%02d:%02d", s / 3600, s / 60 % 60, s % 60)
}
typealias Dict = [String: Any]
func object<T: Encodable>(_ x: T) -> Any {
  (try? JSONSerialization.jsonObject(with: JSONEncoder().encode(x))) ?? [:]
}
func decode<T: Decodable>(_ x: Any) -> T? {
  guard let d = try? JSONSerialization.data(withJSONObject: x) else { return nil }
  return try? JSONDecoder().decode(T.self, from: d)
}
struct Preset: Codable, Identifiable, Equatable {
  var id = UUID().uuidString
  var name = "Custom"
  var codec = "hevc", mode = "ABR", pixel = "", container = "", size = "", fps = ""
  var rate = 50.0, quality = 65, gop = 0
  var speed = false, custom = false
  var proresProfile: String? = nil
  var manualFPS: Bool? = nil
  static let initial = [
    Preset(id: "hd", name: "1080P 档 · 30 Mbps", rate: 30),
    Preset(id: "hd-fast", name: "1080P 50/60p 档 · 40 Mbps", rate: 40),
    Preset(id: "hd-fast240", name: "1080P 239.76/240p 档 · 120 Mbps", rate: 120),
    Preset(id: "uhd", name: "4K 档 · 50 Mbps", rate: 50),
    Preset(id: "fast", name: "4K 高帧率档 · 80 Mbps", rate: 80),
    Preset(id: "uhd-fast120", name: "4K 100/120p 档 · 120 Mbps", rate: 120),
    Preset(id: "action", name: "运动影像档 · 80 Mbps", rate: 80),
    Preset(id: "osv", name: "全景档 · 40 × 2 Mbps", rate: 40),
  ]
  func displayName(_ english: Bool) -> String {
    guard english, Preset.initial.first(where: { $0.id == id })?.name == name else { return name }
    switch id {
    case "hd": return "1080P · 30 Mbps"
    case "hd-fast": return "1080P 50/60p · 40 Mbps"
    case "hd-fast240": return "1080P 239.76/240p · 120 Mbps"
    case "uhd": return "4K · 50 Mbps"
    case "fast": return "4K High FPS · 80 Mbps"
    case "uhd-fast120": return "4K 100/120p · 120 Mbps"
    case "action": return "Action · 80 Mbps"
    case "osv": return "360 · 40 × 2 Mbps"
    default: return name
    }
  }
  var validFPS:Bool {
    if fps.isEmpty {return true}
    guard custom,fps.count<=24,fps.range(of:"^[0-9]+([.][0-9]+|/[0-9]+)?$",options:.regularExpression) != nil else{return false}
    let n=fps.components(separatedBy:"/").compactMap{Double($0)}
    return !n.isEmpty && n.allSatisfy{$0.isFinite && $0>0}
  }
  var valid: Bool {
    !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && name.count <= 100
      && ["hevc", "h264", "prores"].contains(codec)
      && ["ABR", "Quality", "CBR", "Profile"].contains(mode)
      && ["", "mov", "mp4"].contains(container)
      && ["", "yuv420p", "yuv420p10le", "yuv422p10le", "yuv444p10le"].contains(pixel)
      && validFPS && rate > 0 && rate.isFinite && (1...100).contains(quality) && gop >= 0
      && (size.isEmpty || (custom && size.range(of: "^[1-9][0-9]{0,4}x[1-9][0-9]{0,4}$", options: .regularExpression) != nil))
  }
}
struct Cap: Codable {
  var codec: String
  var pixel: String
  var modes: [String]
  var fast: Bool
}
struct Media: Codable {
  var size: Int64
  var seconds: Double
  var details: String
  var width: Int
  var height: Int
  var fps: Double
  var bitrate: Double
  var format: String
  var pixel: String
  var device: String
  var lrfBytes: Int64?
  var xmlBytes: Int64?
  var xmlFiles: [String]?
  var cpfBytes: Int64?
  var cpfFiles: [String]?
  var intraStatus: String?
  var intraReason: String?
  var confirmedIntra: Bool {intraStatus=="confirmedIntra"}
  var binding: [Int64]?
  var protection: String?
  var rawKind: String?
  var sourceCodec: String?
  var recordWarning: String?
  var videoCodec: String {
    if let sourceCodec, !sourceCodec.isEmpty { return sourceCodec }
    for line in details.components(separatedBy:"\n") { let fields=line.components(separatedBy:" · "); if fields.count > 2 && fields[1]=="video" { return fields[2].lowercased() } }; return ""
  }
  var sonyNativeHEVC: Bool { videoCodec=="hevc" && pixel=="yuv422p10le" && (protection ?? "").hasPrefix("Sony XAVC 原生 HEVC") }
  var sidecarBytes: Int64 { (lrfBytes ?? 0) + (xmlBytes ?? 0) + (cpfBytes ?? 0) }
}
struct Job: Identifiable, Codable {
  var id = UUID().uuidString
  var url: URL
  var media: Media?
  var preset: Preset
  var status = "inspect", reason = "", folder = ""
  var progress = 0.0, speed = 0.0
  var actual: Int64?
  var queueID: String?
  var osv: Bool { url.pathExtension.lowercased() == "osv" }
  var estimate: Int64? {
    guard let m = media, ["ABR", "CBR"].contains(preset.mode) else { return nil }
    let n = m.seconds * preset.rate * 125000 * (osv ? 2 : 1)
    return n.isFinite && n >= 0 && n < 9e18 ? Int64(n) : nil
  }
}
struct QueueGroup: Codable, Identifiable, Equatable {
  var id: String = UUID().uuidString
  var name: String
  var directoryStamp: String? = nil
  var outputPath: String? = nil
  var codecPolicy: String? = nil
}
struct Library: Codable {
  var appearance: String? = nil
  var completionSound: Bool? = nil
  var completionSoundName: String? = nil
  var completionSoundFile: String? = nil
  var sidebarWidth: Double? = nil
  var english: Bool? = LanguagePolicy.defaultEnglish()
  var presets = Preset.initial, preferred = "auto"
  var hfrPresetMigration: Bool? = nil
  var output =
    scoped
    ? scopeOutput.path
    : (demo
      ? base.appendingPathComponent("Candidates")
      : home.appendingPathComponent("Movies/Archive Candidates")).path
  var queues: [QueueGroup]? = nil
  var selectedQueueID: String? = nil
  var directoryStamp: String? = nil
  var outputMode: String? = nil // nil = source-adjacent by default; scoped MCP always uses explicit output.
  var jobs = [Job]()
}
struct Product: Identifiable, Decodable {
  var id: String, source: String, candidate: String, state: String, backup: String, preset: String
  var compatible: Bool
  struct Proof: Decodable {
    struct Pair: Decodable {
      struct File: Decodable { var path: String }
      var candidate: File?
    }
    var output: Media
    var lrf: Pair?
  }
  var verified: Proof
  var warning: String?
  var rawArchiveEligible:Bool?
  struct RawArchiveProof:Decodable { struct Gate:Decodable {var status:String};var quality:Gate;var relink:Gate }
  var rawArchiveProof:RawArchiveProof?
  struct RawArchive:Decodable {var target:String}
  var rawArchive:RawArchive?
  struct DiscardFile:Decodable {var from:String;var to:String}
  var discardFolder:String?
  var discardFolderID:[Int64]?
  var discardFiles:[DiscardFile]?
  var queueName: String?
  var originalBytes: Int64?
  var retiredLogicalBytes: Int64?
  var observedFreeDeltaBytes: Int64?
  var heldBackupBytes: Int64 {
    if ["sealed","raw-sealed","raw-verified"].contains(state) { return originalBytes ?? 0 }
    if state == "restored" { return verified.output.size }
    return 0
  }
  var canSeal: Bool { compatible && ["ready", "restored"].contains(state) }
}
final class Bridge {
  let process = Process()
  private let lock = NSLock()
  private var cancelled = false
  func stop() {
    lock.lock()
    defer { lock.unlock() }
    cancelled = true
    if process.isRunning { process.terminate() }
  }
  func call(
    _ request: Dict, progress: @escaping (Dict) -> Void = { _ in },
    done: @escaping (Any?, String?) -> Void
  ) {
    DispatchQueue.global(qos: .userInitiated).async { [self] in
      do {
        let input = Pipe()
        let output = Pipe()
        process.executableURL = Bundle.main.resourceURL!.appendingPathComponent("Python/bin/python3.14")
        process.arguments = [
          "-IB", Bundle.main.resourceURL!.appendingPathComponent("engine.py").path, base.path,
        ]
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.nullDevice
        process.environment = [
          "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8", "HOME": home.path,
        ]
        let payload = try JSONSerialization.data(withJSONObject: request)
        try process.run()
        lock.lock()
        if cancelled && process.isRunning { process.terminate() }
        lock.unlock()
        try input.fileHandleForWriting.write(contentsOf: payload)
        try input.fileHandleForWriting.close()
        var buffer = Data()
        var result: Any?
        var error: String?
        while true {
          let data = output.fileHandleForReading.availableData
          if data.isEmpty { break }
          buffer.append(data)
          while let newline = buffer.firstIndex(of: 10) {
            let line = buffer[..<newline]
            buffer.removeSubrange(...newline)
            guard let obj = try? JSONSerialization.jsonObject(with: line) as? Dict else { continue }
            if let r = obj["result"] {
              result = r
            } else if let e = obj["error"] as? String {
              error = e
            } else {
              DispatchQueue.main.async { progress(obj) }
            }
          }
        }
        process.waitUntilExit()
        let answer = result
        let msg = error ?? (result == nil ? "进程中断 / Worker interrupted" : nil)
        DispatchQueue.main.async { done(answer, msg) }
      } catch { DispatchQueue.main.async { done(nil, error.localizedDescription) } }
    }
  }
}

final class Studio: ObservableObject {
  let updates=UpdateService()
  @Published var dragWidth: CGFloat? = nil
  @Published var splitterHover = false
  @Published var settingsHeights:[String:CGFloat] = [:]
  @Published var choosing=false
  @Published var rawTask:Bridge?
  @Published var rawProgress=0.0
  @Published var rawCodec="lt"
  @Published var rawBitrate="120"
  @Published var rawResult="Idle"
  @Published var library = Library()
  @Published var selected: String?
  @Published var caps = [Cap]()
  @Published var products = [Product]()
  @Published var picked = Set<String>()
  @Published var page = 0
  @Published var log = ""
  @Published var alert = ""
  @Published var pending = ""
  @Published var active = ""
  @Published var processingQueueID: String? = nil
  @Published var stage = ""
  @Published var transaction = false
  @Published var paused = true
  @Published var stopping = false
  @Published var checking = true
  @Published var hover = false
  @Published var editing = Preset.initial[0]
  @Published var mcpClient = "codex"
  @Published var mcpInput = ""
  @Published var mcpOutput = ""
  @Published var mcpMessage = ""
  @Published var mcpPerforming = false
  @Published var mcpConfirm = false
  @Published var confirmIntraRemoval=false
  @Published var intraQueue=""
  @Published var intraQueueName=""
  @Published var intraIDs=Set<String>()
  var worker: Bridge?
  var configBlocked = false
  var scanning = false
  var completionSound: Bool { library.completionSound ?? true }
  func setCompletionSound(_ enabled: Bool) {
    library.completionSound = enabled
    save()
  }
  let systemSounds = ["Glass","Ping","Pop","Tink","Hero","Basso","Bottle","Frog","Funk","Morse","Purr","Sosumi","Submarine","Blow"]
  private var currentSound: NSSound?
  var selectedCompletionSound: String {
    let choice = library.completionSoundName ?? "Glass"
    return systemSounds.contains(choice) || (choice == "custom" && library.completionSoundFile != nil) ? choice : "Glass"
  }
  func setCompletionSoundName(_ name: String) {
    guard systemSounds.contains(name) || (name == "custom" && library.completionSoundFile != nil) else { return }
    library.completionSoundName = name
    save()
  }
  func chooseCompletionSound() {
    let panel = NSOpenPanel()
    panel.canChooseFiles = true; panel.canChooseDirectories = false
    panel.allowsMultipleSelection = false; panel.allowedContentTypes = [.audio]
    panel.message = t("选择本机的短提示音文件（最多 10 秒）","Choose a local sound file (up to 10 seconds)")
    guard panel.runModal() == .OK, let u=panel.url else { return }
    guard let sound=NSSound(contentsOf:u,byReference:true), sound.duration.isFinite, sound.duration > 0, sound.duration <= 10 else {
      alert=t("请选择可播放的音频文件，时长不超过 10 秒","Choose a playable audio file up to 10 seconds")
      return
    }
    library.completionSoundFile = u.path; library.completionSoundName = "custom"; save()
  }
  func playCompletionSound(preview: Bool = false) {
    guard preview || (completionSound && !scoped) else { return }
    let choice = selectedCompletionSound
    let custom = choice == "custom" ? library.completionSoundFile.flatMap{NSSound(contentsOfFile:$0,byReference:true)} : nil
    currentSound = custom ?? NSSound(named: NSSound.Name(choice == "custom" ? "Glass" : choice))
      ?? NSSound(named:NSSound.Name("Glass"))
    if currentSound == nil {
      currentSound = NSSound(contentsOfFile:"/System/Library/Sounds/Glass.aiff",byReference:true)
    }
    if let sound = currentSound { sound.volume=2.0/3.0;sound.play() }
  }
  var en: Bool { LanguagePolicy.resolve(library.english) }
  func t(_ zh: String, _ en: String) -> String { self.en ? en : zh }
  func label(_ s: String) -> String {
    let zh = [
      "inspect": "读取中", "waiting": "等待开始", "running": "处理中", "done": "待人工查看", "failed": "未通过",
      "cancelled": "已取消", "discarded":"已删除成品", "ready": "待评估", "sealed": "已封回", "restored": "已恢复", "retired": "已清退",
      "conflict": "需检查", "prepare": "硬件试写", "encode": "硬件编码", "verify": "核对轨道和时间轴", "seal": "封回原路径",
      "restore": "恢复原片", "purge": "清退原片",
      "raw-prepared":"RAW 安全暂存", "raw-sealed":"MOV 已落地 · 待重连", "raw-verified":"落地重连已验证 · RAW 可恢复", "raw-restored":"RAW 已恢复", "raw-retired":"RAW 已清退 · 不可恢复",
    ]
    let eng = [
      "done": "Ready to review", "discarded":"Generated output deleted", "ready": "Review", "seal": "Seal at original path",
      "restore": "Restore original", "purge": "Delete original backup", "retired": "Backup removed",
      "verify": "Verifying tracks", "prepare": "Testing hardware",
      "raw-prepared":"RAW safely staged", "raw-sealed":"MOV installed · relink pending", "raw-verified":"Relink verified · RAW recoverable", "raw-restored":"RAW restored", "raw-retired":"RAW deleted · cannot restore",
    ]
    return en ? eng[s] ?? s.capitalized : zh[s] ?? s
  }
  var groups: [QueueGroup] { library.queues ?? [QueueGroup(id:"default",name:"默认队列")] }
  var currentQueueID: String { library.selectedQueueID ?? groups.first?.id ?? "default" }
  var visibleJobs: [Job] { library.jobs.filter { ($0.queueID ?? "default") == currentQueueID } }
  func queueName(_ id: String) -> String { id == "default" ? t("默认队列","Default queue") : groups.first{$0.id==id}?.name ?? id }
  var currentIntraCount:Int {visibleJobs.filter{$0.media?.confirmedIntra==true}.count}
  private var intraRows:[IntraQueueRow] {
    library.jobs.map{IntraQueueRow(id:$0.id,queue:$0.queueID ?? "default",status:$0.status,confirmed:$0.media?.confirmedIntra==true)}
  }
  var currentIntraRemovable:Set<String> {removableIntraIDs(rows:intraRows,queue:currentQueueID,active:active)}
  func removeConfirmedIntra(queue:String,planned:Set<String>) {
    guard queue==currentQueueID,!transaction,!configBlocked else {
      alert=t("队列已变化，请重新确认。","Queue changed. Review and confirm again.");return
    }
    let ids=removableIntraIDs(rows:intraRows,queue:queue,active:active,planned:planned)
    guard !ids.isEmpty else {alert=t("没有仍可移除的帧内素材。","No remaining eligible intra-frame media.");return}
    let previous=library
    library.jobs.removeAll{ids.contains($0.id)}
    do {try JSONEncoder().encode(library).write(to:config,options:.atomic)}
    catch {library=previous;alert=error.localizedDescription;return}
    if ids.contains(selected ?? "") {selected=visibleJobs.first?.id}
    record(t("仅从队列移除 \(ids.count) 个已确认帧内素材，原片与附属文件保留。","Removed \(ids.count) confirmed intra-frame media from queue only; source and companions retained."))
  }
  var currentQueueName: String { queueName(currentQueueID) }
  var currentQueueOverride: String? { scoped ? nil : groups.first{$0.id==currentQueueID}?.outputPath }
  func setQueueOutput(_ path: String?) {
    guard !scoped, active.isEmpty, paused, !transaction else { return }
    if let path, !realLocalDirectory(URL(fileURLWithPath:path,isDirectory:true)) { alert=t("请选择实际存在的本机文件夹。","Choose an existing local folder."); return }
    var updated=groups
    if let i=updated.firstIndex(where:{$0.id==currentQueueID}) { updated[i].outputPath=path; updated[i].directoryStamp=path.flatMap(folderStamp); library.queues=updated; save() }
  }
  func chooseQueueOutput() {
    let p=NSOpenPanel();p.canChooseDirectories=true;p.canChooseFiles=false;p.allowsMultipleSelection=false
    if p.runModal() == .OK, let u=p.url { setQueueOutput(u.path) }
  }
  var canStart: Bool { paused && active.isEmpty && !transaction && !checking && !caps.isEmpty && visibleJobs.contains(where:{$0.status=="waiting"}) && !visibleJobs.contains(where:{$0.status=="waiting" && !$0.preset.valid}) }
  func codecPolicy(_ id: String) -> String { groups.first{$0.id==id}?.codecPolicy ?? "preserve" }
  var currentCodecPolicy: String { codecPolicy(currentQueueID) }
  func forcedCodec(_ m: Media?, _ id: String) -> String {
    guard let m else { return "" }
    return SourceCodecPolicy.target(m.videoCodec,m.pixel,codecPolicy(id),sonyNative:m.sonyNativeHEVC)
  }
  func sourceCodecPreset(_ preset: Preset, _ m: Media?, queueID: String? = nil) -> Preset {
    let codec=forcedCodec(m,queueID ?? currentQueueID)
    guard !codec.isEmpty else { return preset }
    var p=preset
    let preserve422 = m.map { SourceCodecPolicy.requiresHEVC($0.videoCodec,$0.pixel) || $0.sonyNativeHEVC } ?? false
    let requestedPixel=p.pixel
    if p.codec != codec { p.codec=codec; p.mode="ABR"; p.pixel=""; p.proresProfile=nil; p.speed=false }
    if preserve422 { p.pixel=requestedPixel.isEmpty ? SourceCodecPolicy.requiredPixel : requestedPixel }
    return p
  }
  func setCodecPolicy(_ policy: String) {
    guard !scoped, active.isEmpty, paused, !transaction, ["preserve","hevc","h264"].contains(policy) else { return }
    var updated=groups
    if let i=updated.firstIndex(where:{$0.id==currentQueueID}) {
      updated[i].codecPolicy=policy; library.queues=updated
      for n in library.jobs.indices where (library.jobs[n].queueID ?? "default")==currentQueueID && ["waiting","failed","cancelled"].contains(library.jobs[n].status) && !library.jobs[n].osv {
        let j=library.jobs[n];library.jobs[n].preset=sourceCodecPreset(j.preset,j.media,queueID:currentQueueID)
      }
      save()
    }
  }
  func selectQueue(_ id: String) {
    guard groups.contains(where: { $0.id == id }) else { return }
    library.selectedQueueID = id
    selected = visibleJobs.first?.id
    save()
  }
  func createQueue(_ name: String) -> String? {
    let clean = name.trimmingCharacters(in:.whitespacesAndNewlines)
    guard !clean.isEmpty && clean.count <= 60 && !groups.contains(where:{$0.name.caseInsensitiveCompare(clean) == .orderedSame}) else { return nil }
    let q = QueueGroup(name:clean)
    library.queues = groups + [q]
    selectQueue(q.id)
    return q.id
  }
  func askCreateQueue() {
    let a = NSAlert(); a.messageText = t("新建素材队列","Create a media queue")
    a.informativeText = t("例如：主相机、运动相机、航拍。各队列独立开始，已完成任务不重跑。","For example: main camera, action camera or drone. Start each queue independently.")
    let field=NSTextField(frame:NSRect(x:0,y:0,width:260,height:26))
    field.placeholderString=t("队列名称","Queue name")
    a.accessoryView=field
    a.addButton(withTitle:t("创建","Create"));a.addButton(withTitle:t("取消","Cancel"))
    if a.runModal() == .alertFirstButtonReturn && createQueue(field.stringValue) == nil {
      alert=t("请输入不重复的队列名称","Enter a unique queue name")
    }
  }
  func startCurrentQueue() {
    guard paused && active.isEmpty && !transaction && !checking else { return }
    guard canStart else { return }
    processingQueueID = currentQueueID
    paused = false
    pump()
  }
  var index: Int? { library.jobs.firstIndex { $0.id == selected && ($0.queueID ?? "default") == currentQueueID } }
  init() {
    if scoped
      && (!validRoot(scopeRoot) || !validRoot(scopeOutput) || !validRoot(scopeProfile)
        || scopeProfile.deletingLastPathComponent().path != scopeOutput.path)
    {
      exit(64)
    }
    do {
      try fm.createDirectory(
        at: base, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
      if fm.fileExists(atPath: config.path) {
        library = try JSONDecoder().decode(Library.self, from: Data(contentsOf: config))
      }
      if library.english == nil {library.english=LanguagePolicy.defaultEnglish()}
      // Add only the new built-ins; preserve existing presets, custom values,
      // queue jobs and the user's chosen default. Never recreate deleted older
      // presets or overwrite an ID that already exists.
      if library.hfrPresetMigration != true {
        for id in ["hd-fast","hd-fast240","uhd-fast120"] {
          if !library.presets.contains(where:{$0.id==id}),let p=Preset.initial.first(where:{$0.id==id}) {library.presets.append(p)}
        }
        library.hfrPresetMigration=true
      }
      if scoped
        && (!outputAllowed(library.output)
          || !library.jobs.allSatisfy({ $0.url.path.hasPrefix(scopeRoot.path + "/") }))
      {
        exit(64)
      }
      if let s = try? String(contentsOf: history, encoding: .utf8) { log = String(s.suffix(30000)) }
      for i in library.presets.indices {library.presets[i].gop=0}
      for i in library.jobs.indices {library.jobs[i].preset.gop=0}
      for i in library.jobs.indices where library.jobs[i].status == "running" {
        library.jobs[i].status = "failed"
        library.jobs[i].reason = "中断，请核对成品 / Interrupted. Check products before retry."
      }
      // Ignore old mistakenly queued attachments; never delete any underlying file.
      library.jobs.removeAll { ["lrf","xml","cpf"].contains($0.url.pathExtension.lowercased()) }
      if library.queues == nil { library.queues = groups }
      if !groups.contains(where:{$0.id == currentQueueID}) { library.selectedQueueID=groups.first?.id }
      for i in library.jobs.indices where ["waiting","failed","cancelled"].contains(library.jobs[i].status) && !library.jobs[i].osv {
        let j=library.jobs[i];library.jobs[i].preset=sourceCodecPreset(j.preset,j.media,queueID:j.queueID ?? "default")
      }
      selected = visibleJobs.first?.id
      if library.jobs.isEmpty && !scoped && !demo { page=4 }
    } catch {configBlocked=true;alert=error.localizedDescription;return}
    save()
    installControl()
    editing = library.presets.first ?? Preset.initial[0]
    refresh()
    probe()
    scan()
  }
  func save() {
    guard !configBlocked else{return}
    do { try JSONEncoder().encode(library).write(to: config, options: .atomic) } catch {
      alert = error.localizedDescription
    }
  }
  func record(_ msg: String) {
    let line = Date().formatted(date: .numeric, time: .standard) + "  " + msg + "\n"
    log = String((log + line).suffix(30000))
    do {
      if !fm.fileExists(atPath: history.path) {
        try Data().write(to: history, options: .withoutOverwriting)
      }
      let f = try FileHandle(forWritingTo: history)
      defer { try? f.close() }
      try f.seekToEnd()
      try f.write(contentsOf: Data(line.utf8))
    } catch { alert = error.localizedDescription }
    save()
  }
  func probe() {
    checking = true
    Bridge().call(["op": "caps"]) { [self] value, error in
      caps = value.flatMap { decode($0) } ?? []
      checking = false
      if let e = error { alert = e }
    }
  }
  func refresh() {
    Bridge().call(["op": "list"]) { [self] value, error in
      if let v = value, let list: [Product] = decode(v) {
        let rejected=list.filter{$0.state=="discarded"}
        var changed=false
        for p in rejected {
          let path=URL(fileURLWithPath:p.candidate).deletingLastPathComponent().path
          for i in library.jobs.indices where library.jobs[i].url.path==p.source && library.jobs[i].folder==path && library.jobs[i].status=="done" {
            library.jobs[i].status="discarded";library.jobs[i].actual=nil;library.jobs[i].progress=0;changed=true
          }
        }
        if changed {save()}
        products = list.filter{$0.state != "discarded"}
        picked.formIntersection(Set(products.map(\.id)))
      } else {
        alert = error ?? "Journal read failed / 日志读取失败"
      }
    }
  }
  func defaultPreset(_ j: Job, _ m: Media) -> Preset {
    let automatic = library.preferred == "auto"
    let hd = 1920.0 * 1080.0
    let area = Double(m.width) * Double(m.height)
    var key = library.preferred
    if j.osv {
      key = "osv"
    } else if automatic {
      let tag = (j.url.lastPathComponent + " " + m.device).lowercased()
      if tag.contains("action") || tag.contains("gopro") {
        key = "action"
      } else {
        key = automaticOrdinaryTier(fps:m.fps,area:area)
      }
    }
    var preset = library.presets.first { $0.id == key } ?? Preset.initial.first { $0.id == key }
      ?? library.presets[0]
    // Built-in default rates are reference tiers, not resolution constraints.
    // Manual selection and custom presets preserve the exact user-entered rate.
    if automatic && !j.osv && !preset.custom && area > 0 && ["hd","hd-fast","hd-fast240","uhd","fast","uhd-fast120"].contains(key) {
      preset.rate = adaptiveOrdinaryRate(base: preset.rate, tier: key, area: area)
      preset.size = ""
    }
    if !preset.custom || j.osv { preset.size = "" }
    return j.osv ? preset : sourceCodecPreset(preset,m,queueID:j.queueID ?? currentQueueID)
  }
  func choose() {
    let p = NSOpenPanel()
    p.canChooseFiles = true
    p.canChooseDirectories = true
    p.allowsMultipleSelection = true
    if p.runModal() == .OK { add(p.urls) }
  }
  func add(_ urls: [URL]) {
    page = 0
    let targetQueue = currentQueueID
    DispatchQueue.global().async {
      var files = [URL]()
      var observedCPF = Set<URL>()
      for url in urls where url.isFileURL {
        guard (try? url.resourceValues(forKeys: [.volumeIsLocalKey]).volumeIsLocal) == true else {
          continue
        }
        if (try? url.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) == true {
          if isReviewDirectory(url.lastPathComponent) { continue }
          if let list = fm.enumerator(
            at: url, includingPropertiesForKeys: [.isRegularFileKey],
            options: [.skipsHiddenFiles, .skipsPackageDescendants])
          {
            for case let u as URL in list {
              if isReviewDirectory(u.lastPathComponent) && u.hasDirectoryPath {
                list.skipDescendants()
                continue
              }
              if u.pathExtension.lowercased()=="cpf" {observedCPF.insert(u);continue}
              if !["lrf","xml","cpf"].contains(u.pathExtension.lowercased()),
                (try? u.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true
                  && (UTType(filenameExtension: u.pathExtension)?.conforms(to: .movie) == true
                    || ["osv", "mxf", "mkv", "avi", "mts", "webm", "ts", "crm", "braw", "r3d", "ari", "arx", "nev", "vrw", "cine", "rmf", "cri"].contains(
                      u.pathExtension.lowercased()))
              {
                files.append(u)
              }
            }
          }
        } else if url.pathExtension.lowercased()=="cpf" { observedCPF.insert(url) }
        else if !["lrf","xml","cpf"].contains(url.pathExtension.lowercased()) {
          files.append(url)
        }
      }
      let inputs = files.sorted { $0.path.localizedStandardCompare($1.path) == .orderedAscending }
      var cpfReview=0
      for (parent,profiles) in Dictionary(grouping:observedCPF,by:{$0.deletingLastPathComponent()}) {
        guard let siblings=try? fm.contentsOfDirectory(at:parent,includingPropertiesForKeys:nil) else{cpfReview+=profiles.count;continue}
        let grouped=Dictionary(grouping:siblings,by:{$0.deletingPathExtension().lastPathComponent.precomposedStringWithCanonicalMapping.lowercased()})
        for u in profiles {
          let stem=u.deletingPathExtension().lastPathComponent
          let relatives=grouped[stem.precomposedStringWithCanonicalMapping.lowercased()] ?? []
          let possible=relatives.filter{["mp4","mov","crm","mxf"].contains($0.pathExtension.lowercased())}
          let variants=relatives.filter{$0.pathExtension.lowercased()=="cpf"}
          if possible.count != 1 || variants.count != 1 || possible.first?.deletingPathExtension().lastPathComponent != stem {cpfReview+=1}
        }
      }
      let orphanCPF=cpfReview
      DispatchQueue.main.async { [self] in
        var seen = Set(library.jobs.map { $0.url.path })
        var first: String?
        for u in inputs where inScope(u) && seen.insert(u.path).inserted {
          var j = Job(url: u, preset: library.presets[0])
          j.queueID = targetQueue
          first = first ?? j.id
          library.jobs.append(j)
        }
        if let first = first {
          if currentQueueID == targetQueue { selected = first }
          save()
          scan()
        } else {
          alert = t("没有新的视频。LRF、XML 和 CPF 会随主片输出，不单独入队。", "No new videos. LRF, XML and CPF companions follow primary media.")
        }
        if orphanCPF>0 { alert=t("有 \(orphanCPF) 个孤立或归属不明的 CPF，已保留，不入队；请核对同目录原名。","\(orphanCPF) orphan or ambiguous CPF companions retained and not queued; check their original names.") }
      }
    }
  }
  func scan() {
    guard !scanning, let j = library.jobs.first(where: { $0.status == "inspect" }) else { return }
    guard inScope(j.url) else {
      if let i = library.jobs.firstIndex(where: { $0.id == j.id }) {
        library.jobs[i].status = "failed"
        library.jobs[i].reason = "Out of scope"
      }
      save()
      return
    }
    scanning = true
    Bridge().call(["op": "inspect", "path": j.url.path]) { [self] result, error in
      scanning = false
      if let i = library.jobs.firstIndex(where: { $0.id == j.id }) {
        if let r = result, let m: Media = decode(r) {
          library.jobs[i].media = m
          if let warning=m.recordWarning { record(warning);alert=warning }
          library.jobs[i].preset = defaultPreset(j, m)
          library.jobs[i].status = "waiting"
          if let reason=m.protection,reason.hasPrefix("HOLD") {
            library.jobs[i].status="failed";library.jobs[i].reason=reason
          }
          if !(m.rawKind ?? "").isEmpty {
            library.jobs[i].status = "failed"
            library.jobs[i].reason = t("RAW 保护中。请在压缩参数页使用 RAW 自动转码，仅独立输出。","RAW protected. Use RAW auto export on the encode settings page; independent output only.")
          }
        } else {
          library.jobs[i].status = "failed"
          library.jobs[i].reason = error ?? "Invalid media"
        }
        save()
      }
      scan()
      pump()
    }
  }
  var sourceAdjacent: Bool { !scoped && library.outputMode != "custom" && !demo }
  func queueOverride(_ j: Job) -> String? { scoped ? nil : groups.first{$0.id==(j.queueID ?? "default")}?.outputPath }
  func outputFor(_ j: Job) -> String {
    if let path=queueOverride(j) { return path }
    guard sourceAdjacent else { return library.output }
    return adjacentCandidate(source: j.url).path
  }
  var displayedOutput: String {
    if let j = library.jobs.first(where: { $0.id == active }) ?? index.map({ library.jobs[$0] }) {
      return outputFor(j)
    }
    return currentQueueOverride ?? (sourceAdjacent ? "" : library.output)
  }
  func prepareOutput(_ j: Job) throws -> String {
    let path = outputFor(j)
    if queueOverride(j) != nil || !sourceAdjacent {
      if !scoped && (queueOverride(j) != nil || library.outputMode=="custom") {
        let binding=queueOverride(j) != nil ? groups.first{$0.id==(j.queueID ?? "default")}?.directoryStamp : library.directoryStamp
        guard let binding,folderStamp(path)==binding else {throw CocoaError(.fileNoSuchFile)}
      }
      guard outputAllowed(path) else { throw CocoaError(.fileWriteNoPermission) }
      if queueOverride(j) != nil { guard realLocalDirectory(URL(fileURLWithPath:path,isDirectory:true)) else { throw CocoaError(.fileWriteNoPermission) } }
      else if library.outputMode=="custom" || scoped || path.hasPrefix("/Volumes/") {
        guard realLocalDirectory(URL(fileURLWithPath:path,isDirectory:true)) else {throw CocoaError(.fileNoSuchFile)}
      } else { try fm.createDirectory(atPath: path, withIntermediateDirectories: true) }
      return path
    }
    return try prepareAdjacentCandidate(source: j.url)
  }
  func pump() {
    guard !paused, active.isEmpty, !transaction, !checking, !caps.isEmpty else { return }
    let targetQueue = processingQueueID ?? currentQueueID
    guard let i = library.jobs.firstIndex(where: { $0.status == "waiting" && ($0.queueID ?? "default") == targetQueue }) else {
      if !scanning { paused = true; processingQueueID = nil }
      return
    }
    if !library.jobs[i].osv { library.jobs[i].preset = sourceCodecPreset(library.jobs[i].preset,library.jobs[i].media,queueID:targetQueue) }
    let j = library.jobs[i]
    if !j.osv, let m=j.media, let conflict=SourceCodecPolicy.conflict(m.videoCodec,m.pixel,codecPolicy(targetQueue),j.preset.pixel,sonyNative:m.sonyNativeHEVC) {
      let reason=conflict == "H264_CONFLICT" ? t("强制 H.264 与保留 10-bit 4:2:2 冲突，请选择保持或 H.265。","Forced H.264 conflicts with 10-bit 4:2:2. Select Preserve or H.265.") : t("输出必须保持 10-bit 4:2:2，不允许降低位深或色度。","Output must remain 10-bit 4:2:2; no bit-depth or chroma reduction.")
      library.jobs[i].status="failed";library.jobs[i].reason=reason;record("HOLD \(reason)");save()
      if inScope(j.url) {
        Bridge().call(["op":"recordSkipped","path":j.url.path,"reason":reason,"eventID":UUID().uuidString]) { [self] _, error in
          if let error { record("Record skipped event pending: "+error); alert=error }
          self.pump()
        }
      } else { DispatchQueue.main.async { self.pump() } }
      return
    }
    guard inScope(j.url) && outputAllowed(outputFor(j)) else {
      paused = true
      alert = "Out of scope"
      return
    }
    guard j.preset.valid else {
      paused = true
      selected = j.id
      alert = t("请检查预设值", "Check preset values")
      return
    }
    let outputPath: String
    do { outputPath = try prepareOutput(j) } catch {
      paused = true
      alert = t("待确认成品目录无法安全创建或已被其他内容占用：", "Cannot safely create candidate directory or it is occupied: ") + outputFor(j) + "\n" + error.localizedDescription
      return
    }
    active = j.id
    stopping = false
    stage = "prepare"
    library.jobs[i].status = "running"
    library.jobs[i].progress = 0
    library.jobs[i].speed = 0
    record("START \(j.url.path) · \(j.preset.name)")
    let b = Bridge()
    worker = b
    let recordDiscoveries: [Dict] = library.jobs.filter{$0.url.deletingLastPathComponent()==j.url.deletingLastPathComponent()}.map {
      var row:Dict=["name":$0.url.lastPathComponent,"status":$0.status,"reason":$0.reason]
      if let media=$0.media {row["media"]=object(media)}
      return row
    }
    b.call(
      ["op": "encode", "binding":j.media?.binding ?? [], "path": j.url.path, "output": outputPath, "preset": object(j.preset), "codecPolicy": codecPolicy(targetQueue), "recordDiscoveries":recordDiscoveries, "queueName": groups.first { $0.id == (j.queueID ?? "default") }?.name ?? "默认队列"],
      progress: { [self] p in
        guard let n = library.jobs.firstIndex(where: { $0.id == j.id }) else { return }
        stage = p["stage"] as? String ?? stage
        if let notice = p["codecPolicyNotice"] as? String { record(notice) }
        if let path = p["folder"] as? String {
          library.jobs[n].folder = path
          save()
        }
        if let v = p["progress"] as? Double { library.jobs[n].progress = v }
        if let v = p["speed"] as? Double { library.jobs[n].speed = v }
      }
    ) { [self] result, error in
      if let n = library.jobs.firstIndex(where: { $0.id == j.id }) {
        if let v = result, let product: Product = decode(v) {
          library.jobs[n].status = "done"
          library.jobs[n].progress = 1
          library.jobs[n].actual = product.verified.output.size
          library.jobs[n].media?.lrfBytes = product.verified.output.lrfBytes
          library.jobs[n].media?.xmlFiles = product.verified.output.xmlFiles
          library.jobs[n].media?.xmlBytes = product.verified.output.xmlBytes
          library.jobs[n].media?.cpfFiles = product.verified.output.cpfFiles
          library.jobs[n].media?.cpfBytes = product.verified.output.cpfBytes
          record("REVIEW \(product.candidate) · \(bytes(product.verified.output.size))")
          refresh()
          playCompletionSound()
        } else {
          library.jobs[n].status = stopping ? "cancelled" : "failed"
          library.jobs[n].reason = error ?? "Verification failed"
          record("\(library.jobs[n].status) \(j.url.path) \(library.jobs[n].reason)")
        }
      }
      active = ""
      stage = ""
      worker = nil
      stopping = false
      pump()
    }
  }
  func cancelCurrent() {
    paused = true
    stopping = true
    worker?.stop()
  }
  func retry() {
    guard let i = index, ["failed","cancelled","discarded"].contains(library.jobs[i].status) else { return }
    library.jobs[i].status = library.jobs[i].media == nil ? "inspect" : "waiting"
    library.jobs[i].reason = ""
    library.jobs[i].progress = 0
    library.jobs[i].speed = 0
    save()
    scan()
    pump()
  }
  func store(_ p: Preset) {
    guard p.valid else {
      alert = t("检查名称及参数", "Check name and settings")
      return
    }
    let item = p
    if let n = library.presets.firstIndex(where: { $0.id == item.id }) {
      library.presets[n] = item
    } else {
      library.presets.append(item)
    }
    if [0,5].contains(page), let i = index, library.jobs[i].status != "running",
      library.jobs[i].status != "done"
    {
      library.jobs[i].preset = item
    }
    save()
  }
  func exchangePresets(importing: Bool) {
    do {
      if importing {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.json]
        guard panel.runModal() == .OK, let u = panel.url else { return }
        let list = try JSONDecoder().decode([Preset].self, from: Data(contentsOf: u))
        guard !list.isEmpty, list.allSatisfy(\.valid) else {
          alert = t("无效预设", "Invalid presets")
          return
        }
        for var item in list {
          item.gop = 0
          item.id = UUID().uuidString
          item.custom = true
          library.presets.append(item)
        }
        save()
      } else {
        let p = NSSavePanel()
        p.nameFieldStringValue = "Archive-Presets.json"
        p.allowedContentTypes = [.json]
        guard p.runModal() == .OK, let u = p.url else { return }
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(library.presets).write(to: u, options: .withoutOverwriting)
      }
    } catch { alert = error.localizedDescription }
  }
  var targets: [Product] { products.filter { picked.contains($0.id) } }
  func discard(_ product:Product) {
    guard !scoped,paused,active.isEmpty,!transaction,product.state=="ready",product.backup.isEmpty else{return}
    transaction=true
    Bridge().call(["op":"discard","id":product.id,"confirmation":"discard:"+product.id]) { [self] result,error in
      defer {transaction=false;refresh()}
      guard error==nil,let v=result,let item:Product=decode(v),item.state=="discarded" else {
        alert=error ?? t("删除生成未完成，原片保留","Generated output deletion incomplete; original retained");return
      }
      record("DELETED GENERATED OUTPUT "+product.candidate)

    }
  }
  func rawArchiveAction(_ product:Product,_ op:String) {
    guard !scoped,paused,active.isEmpty,!transaction,product.rawArchiveEligible == true else{return}
    let msg:[String:(String,String)]=[
      "rawArchivePrepare":("检查实际画质与独立达芬奇重连（不修改原片或正式工程）。需退出正在使用的达芬奇。","Check actual quality and an isolated Resolve relink; the source and production project remain unchanged. Close any running Resolve first."),
      "rawArchiveSeal":("将同名合法 MOV 放进原片所在目录，RAW 原片移至同卷保护备份。不会修改正式工程，须重新链接素材。MOV 不再保留 RAW ISO、白平衡或显影控制。","Install the legitimate MOV in the original folder and move the RAW to a protected same-volume backup. Manually relink your project; RAW ISO, white balance and development controls are lost."),
      "rawArchiveRestore":("恢复 RAW 原片原路径，保留 MOV 成品及副本。","Restore original RAW at its original path; retain the MOV and its copies."),
      "rawArchiveVerify":("在独立达芬奇测试工程中重新链接实际落地 MOV，不修改正式工程。","Verify the installed MOV in an isolated Resolve test project, not your production project."),
      "rawArchivePurge":("永久删除受保护的 RAW 原片，无法由本软件恢复。仅在所有使用该素材的正式工程均已备份并完成 Replace Clip（替换片段）到新 MOV，确认帧数、时间码、剪辑点、音轨、色彩及接受失去 RAW 显影控制之后，才确认清退。隔离测试工程不代替正式工程核查。","Permanently delete the protected RAW source. The app cannot recover it. Only confirm after backing up and relinking every production project using this clip via Replace Clip to the new MOV, verifying frame count, timecode, edits, audio and color, and accepting loss of RAW development controls. An isolated test does not replace production project checks.")]
    guard let text=msg[op] else{return};let a=NSAlert();a.alertStyle=op=="rawArchivePurge" ? .critical : .warning
    a.messageText=t("RAW 归档","RAW archival");a.informativeText=t(text.0,text.1)+"\n"+product.source+"\n"+(product.rawArchive?.target ?? URL(fileURLWithPath:product.source).deletingPathExtension().appendingPathExtension("mov").path) + (product.originalBytes.map { n in "\n"+t("RAW 原片：","RAW source: ")+bytes(n)+t("；MOV 成品：","; MOV output: ")+bytes(product.verified.output.size)+t("；变化：","; change: ")+bytes(product.verified.output.size-n)+"\n"+t("即使持平或变大，也由你决定可编辑性是否值得替换。","You decide whether editability is worthwhile, even if size is unchanged or larger.") } ?? "")
    a.addButton(withTitle:t("取消","Cancel"));a.addButton(withTitle:op=="rawArchivePurge" ? t("已核所有正式工程，永久清退 RAW","All projects checked; permanently delete RAW") : t("确认","Confirm"));guard a.runModal() == .alertSecondButtonReturn else{return}
    transaction=true;Bridge().call(["op":op,"id":product.id,"confirmation":op+":"+product.id]){[self] result,error in
      transaction=false;record("\(op) \(product.source) \(error ?? "OK")");if let error {alert=error};refresh()
    }
  }
  func confirm(_ op: String) {
    let items = targets
    let sheet = NSAlert()
    sheet.alertStyle = op == "purge" ? .critical : .warning
    sheet.messageText = label(op) + " · \(items.count)"
    sheet.informativeText =
      (op == "seal"
        ? t(
          "请先查看所有待确认成品。将原片移到同卷独立备份，成品副本接回原路径。",
          "Review every candidate first. Originals move to same-volume backups. A candidate copy takes each original path."
        )
        : op == "restore"
          ? t("将原片交换回原路径。成品保留。", "Restore originals and keep candidates.")
          : t(
            "永久删除所列原片备份，无法从本应用恢复。请确认原路径上的成品可用。",
            "Permanently delete the listed original backups. This cannot be undone. Check the sealed files first."
          ))
    let scroll = NSScrollView(
      frame: NSRect(x: 0, y: 0, width: 440, height: items.count > 1 ? 180 : 96))
    scroll.hasVerticalScroller = true
    scroll.borderType = .bezelBorder
    let text = NSTextView(frame: NSRect(x: 0, y: 0, width: 416, height: 92))
    text.isEditable = false
    text.isSelectable = true
    text.isVerticallyResizable = true
    text.autoresizingMask = [.width]
    text.textContainer?.widthTracksTextView = true
    text.textContainerInset = NSSize(width: 5, height: 6)
    text.string = items.enumerated().map { i, row in
      let path = op == "purge" ? row.backup : row.source
      return String(i + 1) + ". " + path + (op == "seal" ? "\n← " + row.candidate : "")
    }.joined(separator: "\n\n")
    scroll.documentView = text
    sheet.accessoryView = scroll
    sheet.addButton(withTitle: t("取消", "Cancel"))
    sheet.addButton(withTitle: label(op))
    guard sheet.runModal() == .alertSecondButtonReturn else { return }
    transaction = true
    act(items[...], op)
  }
  func act(_ items: ArraySlice<Product>, _ op: String) {
    guard let j = items.first else {
      transaction = false
      picked = []
      refresh()
      return
    }
    Bridge().call(["op": op, "id": j.id, "confirmation": op + ":" + j.id]) { [self] result, error in
      record("\(op) \(j.source) \(error ?? "OK")")
      if let e = error {
        alert = e
        transaction = false
        refresh()
      } else {
        act(items.dropFirst(), op)
      }
    }
  }
}
