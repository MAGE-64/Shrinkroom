import SwiftUI
import AppKit
import AVFoundation

// SwiftUI VideoPlayer crashes on this Mac when the AVKit overlay initializes.
// Host the native AVFoundation layer directly and keep a single player for A/B.
final class PlayerSurface:NSView {
  let video=AVPlayerLayer()
  override init(frame:NSRect) {
    super.init(frame:frame)
    wantsLayer=true
    video.videoGravity = .resizeAspect
    layer?.addSublayer(video)
  }
  required init?(coder:NSCoder){return nil}
  override func layout(){
    super.layout()
    CATransaction.begin();CATransaction.setDisableActions(true)
    video.frame=bounds;CATransaction.commit()
  }
}
struct PlayerCanvas:NSViewRepresentable {
  let player:AVPlayer
  func makeNSView(context:Context)->PlayerSurface {
    let v=PlayerSurface(frame:.zero)
    v.video.player=player
    return v
  }
  func updateNSView(_ v:PlayerSurface,context:Context){if v.video.player !== player {v.video.player=player}}
  static func dismantleNSView(_ v:PlayerSurface,coordinator:()){v.video.player=nil}
}

final class ReviewPlayer: ObservableObject {
  @Published var player=AVPlayer()
  @Published var source=false
  @Published var problem=""
  @Published var loaded=false
  private var generation=0
  func clear() { loaded=false;generation += 1; player.pause();player.replaceCurrentItem(with:nil);problem="";source=false }
  func load(_ path: String, source: Bool, keepPosition: Bool, english: Bool) {
    let time=keepPosition ? player.currentTime() : CMTime.zero
    clear();let id=generation;self.source=source
    let u=URL(fileURLWithPath:path)
    if u.pathExtension.lowercased()=="osv" {return}
    guard ["mov","mp4"].contains(u.pathExtension.lowercased()), FileManager.default.isReadableFile(atPath:path) else {
      problem=english ? "Preview unavailable; open the original application." : "此文件无法在内置预览播放，请打开原厂应用。";return
    }
    let asset=AVURLAsset(url:u)
    Task { @MainActor [weak self] in
      guard let self else{return}
      do {
        let playable=try await asset.load(.isPlayable)
        guard self.generation==id else{return}
        guard playable else {self.problem=english ? "This codec cannot be previewed by macOS." : "macOS 无法预览此编码格式。";return}
        let item=AVPlayerItem(asset:asset);self.player.replaceCurrentItem(with:item);self.loaded=true
        if time.isNumeric && CMTimeGetSeconds(time)>0 {await self.player.seek(to:time,toleranceBefore:.zero,toleranceAfter:.zero)}
      } catch {if self.generation==id {self.problem=english ? "Cannot preview this clip." : "无法读取该片段的预览。"}}
    }
  }
}
struct ReviewPreview: View {
  var product: Product?
  var english: Bool
  @StateObject private var model=ReviewPlayer()
  func t(_ zh:String,_ en:String)->String {english ? en:zh}
  var sourcePath: String? {
    guard let p=product else{return nil}
    if p.state=="sealed" {return p.backup.isEmpty ? nil:p.backup}
    if ["ready","restored"].contains(p.state){return p.source}
    return nil
  }
  var key:String { (product?.id ?? "none") + ":" + (product?.state ?? "") }
  var body: some View {
    VStack(alignment:.leading,spacing:UIGrid.group) {
      Label(t("成品预览","Output preview"),systemImage:"play.rectangle").font(.system(size:13,weight:.semibold))
      if let p=product {
        Text(URL(fileURLWithPath:p.candidate).lastPathComponent).font(.system(size:13,weight:.semibold)).lineLimit(2)
        if p.candidate.lowercased().hasSuffix(".osv") {
          ContentUnavailableView(t("原生 OSV 请在 DJI Studio 查看","Review native OSV in DJI Studio"),systemImage:"viewfinder",description:Text(t("保留双镜头文件和 LRF，不强行用普通单路播放器。","The dual-lens file and its LRF remain unchanged.")))
          if let app=NSWorkspace.shared.urlForApplication(withBundleIdentifier:"com.light.studio") {
            Button(t("使用 DJI Studio 打开","Open in DJI Studio")){
              NSWorkspace.shared.open([URL(fileURLWithPath:p.candidate)],withApplicationAt:app,configuration:.init()){_,err in
                if let err { DispatchQueue.main.async {model.problem=err.localizedDescription} }
              }
            }
            if !model.problem.isEmpty {Text(model.problem).font(.system(size:11))}
          } else {Text(t("未检测到 DJI Studio","DJI Studio not detected"))}
        } else {
          HStack {
            Button(t("压缩成品","Compressed output")) {model.load(p.candidate,source:false,keepPosition:true,english:english)}.buttonStyle(.borderedProminent).tint(model.source ? .gray:.teal)
            Button(t("原片","Original")) {if let path=sourcePath {model.load(path,source:true,keepPosition:true,english:english)}}.buttonStyle(.bordered).disabled(sourcePath==nil || !FileManager.default.isReadableFile(atPath:sourcePath ?? ""))
            Spacer()
            Text(model.source ? t("原片","Original"):t("成品","Output")).font(.system(size:11,weight:.semibold)).foregroundStyle(.secondary)
          }
          if model.problem.isEmpty {
            PlayerCanvas(player:model.player).frame(minHeight:165).background(.black)
            TimelineView(.periodic(from:.now,by:0.1)) { _ in
              let sec=model.player.currentTime().seconds
              let end=model.player.currentItem?.duration.seconds ?? 0
              if sec.isFinite && end.isFinite && end>0 {
                HStack {
                  Slider(value:Binding(get:{min(max(sec,0),end)},set:{v in
                    model.player.pause()
                    model.player.seek(to:CMTime(seconds:v,preferredTimescale:60000),toleranceBefore:.zero,toleranceAfter:.zero)
                  }),in:0...end).accessibilityLabel(t("预览位置","Preview position"))
                  Text(String(format:"%.3f / %.3f s",sec,end)).monospacedDigit().font(.system(size:11))
                }
              }
            }
            HStack {
              Button(t("播放","Play")) {
                if let end=model.player.currentItem?.duration, end.isNumeric && model.player.currentTime()>=end {model.player.seek(to:.zero)}
                model.player.play()
              }
              Button(t("暂停","Pause")) {model.player.pause()}
              Button {model.player.pause(); model.player.currentItem?.step(byCount:-1)} label:{Label(t("上一帧","Previous frame"),systemImage:"backward.frame.fill")}
              Button {model.player.pause(); model.player.currentItem?.step(byCount:1)} label:{Label(t("下一帧","Next frame"),systemImage:"forward.frame.fill")}
              Spacer()
            }.controlSize(.small).disabled(!model.loaded)
          } else {ContentUnavailableView(model.problem,systemImage:"exclamationmark.triangle")}
          Text(t("拖动播放器进度条定位画面。切换原片与成品时保持当前时间点。预览仅供人工检查，不代表画质验收通过。","Scrub using the player controls. A/B switching keeps the current time; preview is not automated acceptance.")).font(.system(size:11)).foregroundStyle(.secondary)
        }
        TechnicalPanel(product:p,en:english).id(key)
      } else {ContentUnavailableView(t("选择一条待确认成品","Select one output"),systemImage:"film.stack")}
      Spacer(minLength:0)
    }.padding(15)
    .onAppear {if let p=product{model.load(p.candidate,source:false,keepPosition:false,english:english)}}
    .onChange(of:key) {_,_ in if let p=product {model.load(p.candidate,source:false,keepPosition:false,english:english)} else {model.clear()}}
    .onDisappear {model.clear()}
  }
}
