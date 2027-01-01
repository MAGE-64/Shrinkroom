import Foundation
import SwiftUI
import AppKit

struct VolumeAvailability: View {
  let path: String
  let english: Bool
  private func t(_ zh: String, _ en: String) -> String { english ? en : zh }
  var body: some View {
    let u = URL(fileURLWithPath: path, isDirectory: true)
    let exists = FileManager.default.fileExists(atPath: path)
    let checkURL = exists ? u : u.deletingLastPathComponent()
    let attr = path.isEmpty ? nil : try? FileManager.default.attributesOfFileSystem(forPath: checkURL.path)
    let free = (attr?[.systemFreeSize] as? NSNumber)?.int64Value
    let cap = (attr?[.systemSize] as? NSNumber)?.int64Value
    let format = (try? checkURL.resourceValues(forKeys: [.volumeLocalizedFormatDescriptionKey]))?.volumeLocalizedFormatDescription
    let nonApple = format?.lowercased().contains("exfat") == true || format?.lowercased().contains("fat32") == true
    return VStack(alignment: .leading, spacing: UIGrid.tight) {
      Text(free != nil ? (exists ? t("输出卷可用 ", "Output volume free ") : t("候选目录预计所在卷可用 ", "Proposed volume free ")) + bytes(free ?? 0) + " / " + bytes(cap ?? 0) + (format.map { " · " + $0 } ?? "") : t("尚未创建或选择有效输出目录", "Output directory unavailable"))
        .font(.system(size:11)).foregroundStyle(free != nil ? Color.secondary : Color.orange)
      if nonApple { Text(t("外置 FAT/exFAT 可能不支持 OSV 安全发布或原子封回，建议使用 APFS","FAT/exFAT may not support safe OSV publishing or atomic sealing; use APFS.")).font(.system(size:11)).foregroundStyle(.orange) }
    }
  }
}
struct MCPConnect: View {
  @ObservedObject var s: Studio
  var client: String { s.mcpClient }
  var english: Bool { s.en }
  private func t(_ zh: String, _ en: String) -> String { english ? en : zh }
  func pick(_ isInput: Bool) {
    let p = NSOpenPanel()
    p.canChooseDirectories = true
    p.canChooseFiles = false
    p.allowsMultipleSelection = false
    if p.runModal() == .OK, let u = p.url {
      if isInput { s.mcpInput = u.path } else { s.mcpOutput = u.path }
    }
  }
  func setup(_ install: Bool) {
    let a = s.mcpInput, b = s.mcpOutput, selectedClient=client
    guard !a.isEmpty, !b.isEmpty else { return }
    s.mcpPerforming = true
    let python = Bundle.main.resourceURL!.appendingPathComponent("Python/bin/python3.14").path
    let helper = Bundle.main.resourceURL!.appendingPathComponent("mcp_setup.py").path
    DispatchQueue.global(qos: .userInitiated).async {
      let proc = Process(), out = Pipe()
      proc.executableURL = URL(fileURLWithPath: python)
      proc.arguments = ["-IB", helper, "--root", a, "--output", b, "--client", selectedClient] + (install ? ["--install"] : [])
      proc.standardOutput = out
      proc.standardError = FileHandle.nullDevice
      do {
        try proc.run()
        let data = out.fileHandleForReading.readDataToEndOfFile()
        proc.waitUntilExit()
        let json = (try JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:]
        let status = json["status"] as? String ?? "error"
        DispatchQueue.main.async {
          s.mcpPerforming = false
          if proc.terminationStatus == 0, let config = json["config"] as? String {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(config, forType: .string)
            s.mcpMessage = install ? t("已注册并验证本机配置，配置已复制。请重新加载客户端。","Registered and verified local config; reload the client. Copied config.") : t("已复制限定目录的客户端配置。","Copied scoped client configuration.")
            if status == "already" { s.mcpMessage = t("相同连接已注册，未改配置。","Identical connection already registered. No change.") }
          } else { s.mcpMessage = json["error"] as? String ?? t("接入失败，请查看路径和所选客户端。","Connection setup failed. Check paths and selected client.") }
        }
      } catch {
        DispatchQueue.main.async { s.mcpPerforming = false; s.mcpMessage = error.localizedDescription }
      }
    }
  }
  var body: some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      Label(t("本机 MCP 接入", "Local MCP connection"), systemImage:"point.3.connected.trianglepath.dotted").font(.system(size:13,weight:.semibold))
      Text(t("先选择独立授权的输入、输出目录。仅本地 stdio，不向公网开放。注册时不启动转码。","Choose separate authorized input and output directories. Local stdio only; registration does not start encoding.")).font(.system(size:11)).foregroundStyle(.secondary)
      HStack { Text(t("输入目录","Input folder")).font(.system(size:13,weight:.semibold)).frame(width:132,alignment:.leading);Text(s.mcpInput.isEmpty ? "—":s.mcpInput).lineLimit(1).truncationMode(.middle).textSelection(.enabled).font(.system(size:11));Spacer();Button(t("选择…","Choose…")){pick(true)}.frame(width:80,alignment:.trailing) }
      HStack { Text(t("输出目录","Output folder")).font(.system(size:13,weight:.semibold)).frame(width:132,alignment:.leading);Text(s.mcpOutput.isEmpty ? "—":s.mcpOutput).lineLimit(1).truncationMode(.middle).textSelection(.enabled).font(.system(size:11));Spacer();Button(t("选择…","Choose…")){pick(false)}.frame(width:80,alignment:.trailing) }
      ParameterRow(title:t("MCP 客户端","MCP client"),english:english,labelWidth:132) {
        ParameterMenu(value:client=="codex" ? "Codex":client=="dsh" ? "DeepSeek Harness":t("通用 stdio","Generic stdio"),name:t("MCP 客户端","MCP client")) {
          ParameterOption("Codex"){s.mcpClient="codex"}; ParameterOption("DeepSeek Harness"){s.mcpClient="dsh"};ParameterOption(t("通用 stdio","Generic stdio")){s.mcpClient="generic"}
        }
      }
      HStack {
        Spacer(minLength:0)
        Button(t("复制配置","Copy config")) { setup(false) }
        if client != "generic" { Button(t("一键注册","Register")) { s.mcpConfirm = true }.buttonStyle(.borderedProminent) }
      }.disabled(s.mcpPerforming || s.mcpInput.isEmpty || s.mcpOutput.isEmpty)
      if s.mcpPerforming { ProgressView().controlSize(.small) }
      if !s.mcpMessage.isEmpty { Text(s.mcpMessage).font(.system(size:11)).textSelection(.enabled) }
    }.confirmationDialog(t("确认注册此本机 MCP 连接？","Register this local MCP connection?"), isPresented:$s.mcpConfirm, titleVisibility:.visible) {
      Button(t("注册限定目录","Register scoped connection")) { setup(true) }
      Button(t("取消","Cancel"), role: .cancel) {}
    } message: {
      Text(t("仅新增不冲突的 MCP 配置。DeepSeek Harness 会先备份原配置，不自动重启。输入：","Adds non-conflicting MCP config; DeepSeek Harness is backed up, not restarted. Input: ") + s.mcpInput + "\n" + t("输出：","Output: ") + s.mcpOutput)
    }
  }
}
