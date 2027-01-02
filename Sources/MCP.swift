import Darwin
import Foundation
import SwiftUI

// The Python transport starts one ordinary visible Studio for this exact input/output pair.
// Only inherited pipes carry commands. There are no listeners, command strings or deletion routes.
let pipeMode = CommandLine.arguments.contains("--mcp-worker")
let scoped = pipeMode || CommandLine.arguments.contains("--mcp-review")
func scopeURL(_ key: String) -> URL {
  guard let value = ProcessInfo.processInfo.environment[key], value.hasPrefix("/"), value.count > 2
  else { exit(64) }
  return URL(fileURLWithPath: value, isDirectory: true)
}
let scopeRoot = scopeURL("ARCHIVE_SCOPE")
let scopeOutput = scopeURL("ARCHIVE_OUT")
let scopeProfile = scopeURL("ARCHIVE_PROFILE")
func validRoot(_ u: URL) -> Bool {
  u.standardizedFileURL.path == u.path && u.resolvingSymlinksInPath().path == u.path
    && (try? u.resourceValues(forKeys: [.volumeIsLocalKey]).volumeIsLocal) == true
}
func inScope(_ u: URL) -> Bool {
  if !scoped { return true }
  guard u.isFileURL, validRoot(scopeRoot), validRoot(u), u.path.hasPrefix(scopeRoot.path + "/"),
    ["mp4", "mov", "osv", "mxf", "crm", "rmf", "braw", "cri", "ari", "arx", "nev", "vrw", "cine", "r3d"].contains(u.pathExtension.lowercased()),
    !u.pathComponents.dropFirst(scopeRoot.pathComponents.count).contains(where: {
      $0.hasPrefix(".")
    }),
    let attr = try? fm.attributesOfItem(atPath: u.path),
    attr[.type] as? FileAttributeType == .typeRegular,
    (attr[.referenceCount] as? NSNumber)?.intValue == 1
  else { return false }
  return true
}
func outputAllowed(_ value: String) -> Bool {
  !scoped || (scopeOutput.path == value && validRoot(scopeOutput) && validRoot(scopeProfile))
}

extension Studio {
  func installControl() {
    guard pipeMode else { return }
    signal(SIGPIPE, SIG_IGN)
    DispatchQueue.global(qos: .utility).async { [weak self] in
      while let line = readLine() {
        guard let msg = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? Dict,
          let tool = msg["tool"] as? String, let args = msg["args"] as? [String: String],
          let tag = msg["tag"] as? String
        else { continue }
        DispatchQueue.main.async { [weak self] in
          self?.handleTool(tool, args) { value, problem in
            var reply: Dict = ["tag": tag]
            if let problem = problem { reply["error"] = problem } else { reply["value"] = value }
            if let payload = try? JSONSerialization.data(withJSONObject: reply) {
              try? FileHandle.standardOutput.write(
                contentsOf: Data("ARCHIVE_RESULT ".utf8) + payload + Data([10]))
            }
          }
        }
      }
      DispatchQueue.main.async { [weak self] in
        guard let model = self else { return }
        model.paused = true
        if model.active.isEmpty && !model.transaction && !model.scanning && NSApp.modalWindow == nil
        {
          NSApp.terminate(nil)
        } else {
          model.record(
            "MCP disconnected. Queue paused. Review and close the window after current work.")
        }
      }
    }
  }
  func handleTool(_ name: String, _ args: [String: String], reply: @escaping (Any, String?) -> Void)
  {
    func err(_ text: String) { reply([:], text) }
    func ok(_ data: Any) { reply(data, nil) }
    func state() -> Dict {
      let safe = library.jobs.map { item -> Job in
        var copy = item
        if !item.reason.isEmpty { copy.reason = "Review the local window for diagnostics" }
        return copy
      }
      return [
        "jobs": object(safe), "paused": paused, "scanning": scanning, "active": active,
        "stage": stage, "stopping": stopping, "transaction": transaction, "hardwareCheck": checking,
        "queues":object(groups),"selectedQueue":currentQueueID,"processingQueue":processingQueueID ?? "",
      ]
    }
    guard pipeMode, outputAllowed(library.output), validRoot(scopeRoot) else {
      return err("Inactive workspace")
    }
    guard (!transaction || (rawTask != nil && ["raw_status","raw_cancel","queue_status","capabilities"].contains(name))), NSApp.modalWindow == nil else {
      return err("Finish the manual dialog or transaction first")
    }
    switch name {
    case "capabilities":
      ok(
        [
          "version": "0.7.10", "hardware": object(caps), "checking": checking,
          "softwareFallback": false,
          "inputRoot": scopeRoot.path, "outputRoot": scopeOutput.path,
          "containers": ["MOV", "MP4", "OSV"], "rawExport": "Vendor-listed local RAW; wide gamut/Log export only",
          "osv": "HEVC Main10 4:2:0 x2, default 40 Mbps per lens, LRF copy-only",
          "originalActions": "GUI confirmation only",
        ] as Dict)
    case "list_queues":
      ok(["queues":object(groups),"selected":currentQueueID,"processing":processingQueueID ?? ""] as Dict)
    case "queue_create":
      guard let name=args["name"], let id=createQueue(name) else { return err("Invalid or duplicate queue name") }
      ok(["id":id,"name":name])
    case "queue_select":
      guard let id=args["id"],groups.contains(where:{$0.id==id}) else { return err("Unknown queue ID") }
      selectQueue(id);ok(state())
    case "list_presets":
      ok(["presets": object(library.presets), "default": library.preferred] as Dict)
    case "queue_status": ok(state())
    case "job_log":
      let events = log.split(separator: "\n").filter {
        line in
        ["  START ", "  REVIEW ", "  MCP ADD ", "  restore ", "  seal ", "  purge "].contains(
          where: { line.contains($0) })
      }
      ok(["history": String(events.joined(separator: "\n").suffix(16000))])
    case "inspect_media", "queue_add":
      guard let path = args["path"] else { return err("Missing path") }
      let u = URL(fileURLWithPath: path)
      guard inScope(u) else { return err("Out of scope") }
      let chosen = args["preset_id"]
      let preset = library.presets.first(where: { $0.id == chosen })
      if chosen != nil && preset == nil { return err("Unknown preset ID") }
      if name == "queue_add" && (!paused || !active.isEmpty) {
        return err("Pause and wait before adding")
      }
      Bridge().call(["op": "inspect", "path": u.path]) { [self] val, error in
        guard let v = val, let m: Media = decode(v), inScope(u) else {
          reply([:], "Media inspection failed or scope changed")
          return
        }
        if name == "inspect_media" {
          reply(object(m), nil)
          return
        }
        guard
          paused && active.isEmpty && !transaction
            && !library.jobs.contains(where: { $0.url.path == u.path })
        else {
          reply([:], "Already queued or busy")
          return
        }
        if let reason=m.protection,reason.hasPrefix("HOLD") {reply([:],reason);return}
        var j = Job(url: u, media: m, preset: library.presets[0])
        j.preset = j.osv ? (preset ?? defaultPreset(j,m)) : sourceCodecPreset(preset ?? defaultPreset(j,m),m,queueID:currentQueueID)
        j.queueID = currentQueueID
        j.status = "waiting"
        guard j.preset.valid else {
          reply([:], "Invalid preset")
          return
        }
        library.jobs.append(j)
        selected = j.id
        page = 0
        record("MCP ADD \(j.url.lastPathComponent) · \(j.id)")
        reply(object(j), nil)
      }
    case "raw_status":
      ok(["running":rawTask != nil,"progress":rawProgress,"result":rawResult] as Dict)
    case "raw_cancel":
      guard let task=rawTask else{return err("No RAW operation")}
      task.stop();ok(["stopping":true])
    case "raw_export_start":
      guard paused,active.isEmpty,!scanning,!checking,rawTask == nil,
            let path=args["path"],let codec=args["codec"],["lt","hevc"].contains(codec)
      else{return err("Workspace busy or invalid RAW policy")}
      let u=URL(fileURLWithPath:path)
      guard inScope(u), outputAllowed(library.output), validRoot(scopeOutput),
            ["mov","mxf","crm","rmf","braw","cri","ari","arx","nev","vrw","cine","r3d"].contains(u.pathExtension.lowercased())
      else{return err("RAW source not authorized")}
      let rate=Double(args["bitrate"] ?? "")
      if codec=="hevc" && (rate == nil || !rate!.isFinite || rate! < 20 || rate! > 1000){return err("Explicit target 20–1000 Mbps required")}
      let bridge=Bridge();rawTask=bridge;transaction=true;rawProgress=0;rawResult="Running"
      record("RAW MCP START · "+u.lastPathComponent)
      bridge.call(["op":"rawAuto","path":u.path,"output":scopeOutput.path,"codec":codec,"bitrate":rate ?? 120],progress:{[weak self] row in
        guard let s=self else{return};s.rawProgress=max(s.rawProgress,row["progress"] as? Double ?? 0)
      }){[weak self] value,error in
        guard let s=self else{return};s.transaction=false;s.rawTask=nil
        if let j=value as? Dict,let path=j["candidate"] as? String {s.rawResult="Export only · "+path;s.record(s.rawResult);s.refresh()}
        else{s.rawResult=error ?? "HOLD";s.record("RAW HOLD · "+s.rawResult)}
      }
      ok(["started":true,"originalActions":"Export only"])
    case "queue_start":
      guard !checking, !caps.isEmpty, !scanning, paused, !stopping, active.isEmpty,
        visibleJobs.contains(where: { $0.status == "waiting" }),
        visibleJobs.filter({ $0.status == "waiting" }).allSatisfy({
          inScope($0.url) && $0.preset.valid
        })
      else { return err("No ready jobs, capability check in progress, or out of scope") }
      startCurrentQueue()
      ok(state())
    case "queue_pause":
      paused = true
      ok(state())
    case "queue_cancel":
      guard active == args["id"], !active.isEmpty, !stopping else {
        return err("Active job ID must match")
      }
      cancelCurrent()
      ok(state())
    case "queue_retry":
      guard paused, active.isEmpty, let j = library.jobs.first(where: { $0.id == args["id"] }),
        ["failed", "cancelled"].contains(j.status), inScope(j.url)
      else { return err("Retry requires paused failed/cancelled job") }
      selectQueue(j.queueID ?? "default")
      selected = j.id
      retry()
      ok(state())
    case "products":
      let list: [Dict] = products.map { p in
        var row: Dict = [
          "id": p.id, "source": p.source, "candidate": p.candidate, "state": p.state,
          "preset": p.preset,
          "output": object(p.verified.output), "canSeal": p.canSeal,
        ]
        if let pair = p.verified.lrf?.candidate { row["lrf"] = pair.path }
        if let xml = p.verified.output.xmlFiles { row["xmlFiles"] = xml }
        if let group = p.queueName { row["queueName"] = group }
        return row
      }
      ok(["items": list])
    case "transaction_plan":
      guard let p = products.first(where: { $0.id == args["product_id"] }),
        let action = args["action"],
        ["seal", "restore", "purge"].contains(action)
      else { return err("Unknown action or product") }
      ok(
        [
          "product": p.id, "state": p.state, "source": p.source, "candidate": p.candidate,
          "action": action,
          "eligibleByState": action == "seal" ? p.canSeal : p.state == "sealed",
          "execution": false,
          "confirmation":
            "Select in Products and confirm manually. A second independent GUI confirmation is required to delete a backup. LRF remains untouched.",
        ] as Dict)
    default: err("Unknown tool")
    }
  }
}
