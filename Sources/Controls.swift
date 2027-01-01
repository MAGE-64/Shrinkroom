import SwiftUI
import AppKit

struct StageBar:View {
  @ObservedObject var s:Studio
  private func stage(_ id:Int,_ zh:String,_ en:String,_ icon:String)->some View {
    let active=id==3 ? !s.active.isEmpty : s.page==id && s.active.isEmpty
    return Button {
      if id==3 {s.startCurrentQueue()} else {s.page=id}
    } label:{
      HStack(spacing:7) {
        Image(systemName:icon).font(.system(size:15,weight:.medium)).frame(width:19)
        Text(s.t(zh,en)).font(.system(size:13,weight:.semibold)).lineLimit(1).minimumScaleFactor(0.86)
      }.frame(width:150,height:36)
        .foregroundStyle(active ? Color.accentColor : Color.primary)
        .background(active ? Color.accentColor.opacity(0.10) : Color.secondary.opacity(0.055),in:RoundedRectangle(cornerRadius:10))
        .overlay(RoundedRectangle(cornerRadius:10).stroke(active ? Color.accentColor : Color.secondary.opacity(0.22),lineWidth:active ? 1.8:0.7))
        .contentShape(Rectangle())
    }.buttonStyle(.plain).disabled(id==3 && !s.canStart)
      .opacity(id==3 && !s.canStart && !active ? 0.48:1)
  }
  private func utility(_ id:Int,_ name:String,_ icon:String)->some View {
    Button {s.page=id} label:{
      Image(systemName:icon).font(.system(size:15)).frame(width:30,height:30)
        .foregroundStyle(s.page==id ? Color.accentColor : Color.secondary)
        .background(s.page==id ? Color.accentColor.opacity(0.12):.clear,in:RoundedRectangle(cornerRadius:8))
        .contentShape(Rectangle())
    }.buttonStyle(.plain).help(name).accessibilityLabel(name)
  }
  var body:some View {
    ZStack {
      HStack(spacing:10) {
        stage(0,"添加素材队列","Media queues","film.stack")
        stage(5,"设置压缩参数","Encode settings","slider.horizontal.3")
        stage(3,"开始压缩","Start encoding","play.fill")
        stage(1,"导出与归档","Export & archive","tray.and.arrow.up")
      }.fixedSize()
      HStack(spacing:5) {
        utility(4,s.t("流程","Guide"),"questionmark.circle")
        utility(3,s.t("设置","Settings"),"gearshape")
        Spacer()
        utility(2,s.t("历史","History"),"clock")
      }.padding(.horizontal,18)
    }.frame(maxWidth:.infinity).padding(.vertical,12)
  }
}

struct QueuePicker: View {
  @ObservedObject var s:Studio
  var body:some View {
    Button { s.choosing.toggle() } label:{
      HStack(spacing:7) {
        Text(s.currentQueueName).lineLimit(1).truncationMode(.middle)
        Spacer(minLength:2)
        Image(systemName:"chevron.up.chevron.down").font(.system(size:11)).foregroundStyle(.secondary)
      }.padding(.horizontal,10).frame(maxWidth:.infinity,minHeight:UIGrid.queueControl,alignment:.leading)
        .background(.background,in:RoundedRectangle(cornerRadius:8))
        .overlay(RoundedRectangle(cornerRadius:8).stroke(.secondary.opacity(0.35)))
        .contentShape(Rectangle())
    }.buttonStyle(.plain).frame(maxWidth:.infinity,alignment:.leading)
      .popover(isPresented:$s.choosing,arrowEdge:.bottom) {
        ScrollView {
          VStack(spacing:UIGrid.tight) {
            ForEach(s.groups) { q in
              Button { s.choosing=false;s.selectQueue(q.id) } label:{
                HStack {
                  Image(systemName:"checkmark").opacity(s.currentQueueID==q.id ? 1:0)
                  Text(s.queueName(q.id)).lineLimit(2)
                  Spacer()
                }.padding(7).background(.secondary.opacity(s.currentQueueID==q.id ? 0.12:0.04),in:RoundedRectangle(cornerRadius:7)).contentShape(Rectangle())
              }.buttonStyle(.plain)
            }
          }.padding(8)
        }.frame(width:248,height:min(CGFloat(s.groups.count)*49+16,330))
      }
  }
}
struct QueueIcon:View {
  let icon:String
  let name:String
  let action:()->Void
  var body:some View {
    Button(action:action) {
      Image(systemName:icon).font(.system(size:14,weight:.medium)).frame(width:32,height:UIGrid.queueControl)
        .background(.secondary.opacity(0.10),in:RoundedRectangle(cornerRadius:8))
        .overlay(RoundedRectangle(cornerRadius:8).stroke(.secondary.opacity(0.23)))
        .contentShape(Rectangle())
    }.buttonStyle(.plain).help(name).accessibilityLabel(name)
  }
}

struct PresetToolbar:View {
  @ObservedObject var s:Studio
  @Binding var p:Preset
  var osv:Bool
  var compact:Bool = false
  var t:(String,String)->String {s.t}
  private func rename(){
    let alert=NSAlert();alert.messageText=t("编辑编码预设","Edit encoding preset")
    alert.informativeText=t("这里只修改预设名称，不改变任何压缩参数","This changes the preset name only, not encoding parameters.")
    let field=NSTextField(string:p.name);field.placeholderString=t("预设名称","Preset name");field.frame.size=NSSize(width:280,height:24)
    alert.accessoryView=field
    alert.addButton(withTitle:t("应用","Apply"));alert.addButton(withTitle:t("取消","Cancel"))
    alert.window.initialFirstResponder=field
    if alert.runModal() == .alertFirstButtonReturn {
      let value=field.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
      if !value.isEmpty && value.count<=100 {p.name=value}
    }
  }
  private func remove(){
    let id=p.id
    guard let stored=s.library.presets.first(where:{$0.id==id}),!Preset.initial.contains(where:{$0.id==id}) else{return}
    let alert=NSAlert();alert.alertStyle = .warning
    alert.messageText=t("删除预设？","Delete preset?")
    alert.informativeText=stored.displayName(s.en)+"\n"+t("已入队任务保留原参数。","Queued jobs retain their settings.")
    alert.addButton(withTitle:t("取消","Cancel"))
    alert.addButton(withTitle:t("删除","Delete")).hasDestructiveAction=true
    if alert.runModal() == .alertSecondButtonReturn {
      s.library.presets.removeAll{$0.id==id}
      if s.library.preferred==id {s.library.preferred="auto"}
      if s.index==nil || s.page==3 {p=s.library.presets.first ?? Preset.initial[0]}
      s.save()
    }
  }
  @ViewBuilder private var actions: some View {
    HStack(spacing:6) {
      Button(t("编辑","Edit"),action:rename)
      Button(t("保存","Save")){s.store(p)}.buttonStyle(.borderedProminent).disabled(!p.valid)
      Button(t("新建","New")) {
        var item=Preset(name:t("新预设","New preset"),rate:osv ? 40:50,custom:true)
        if osv {item.codec="hevc"}
        p=item
      }
      Button(t("复制","Duplicate")){
        var copy=p;copy.id=UUID().uuidString;copy.name+=" · "+t("副本","Copy");copy.custom=true
        if copy.valid {p=copy;s.store(copy)}
      }.disabled(!p.valid)
      Menu(t("更多","More")){
        Button(t("设为默认","Set as default")){s.store(p);s.library.preferred=p.id;s.save()}.disabled(osv || !p.valid)
        Button(t("导入预设","Import")){s.exchangePresets(importing:true)}
        Button(t("导出预设","Export")){s.exchangePresets(importing:false)}
      }.fixedSize()
      Button(role:.destructive,action:remove){Image(systemName:"trash").accessibilityLabel(t("删除预设","Delete preset"))}
        .disabled(Preset.initial.contains{$0.id==p.id} || !s.library.presets.contains{$0.id==p.id})
    }.controlSize(.regular)
  }
  var body: some View {
    if compact {
      VStack(alignment:.leading,spacing:UIGrid.row) {
        Text(t("编辑编码预设","Edit encoding presets")).font(.system(size:13,weight:.semibold))
        HStack {Spacer(minLength:0);actions}
      }
    } else {
      HStack(spacing:8) {
        Text(t("编辑编码预设","Edit encoding presets")).font(.system(size:13,weight:.semibold))
        Spacer(minLength:6)
        actions
      }
    }
  }
}

enum NumberKind:Equatable {
  case integer,decimal,fps
  func accepts(_ s:String)->Bool {
    let pattern:String
    switch self {
    case .integer:pattern="^[0-9]{0,5}$"
    case .decimal:pattern="^[0-9]{0,4}([.][0-9]{0,3})?$"
    case .fps:pattern="^[0-9]{0,9}([./][0-9]{0,9})?$"
    }
    return s.range(of:pattern,options:.regularExpression) != nil
  }
}
final class StrictNumericDraft:ObservableObject { @Published var value:String = "" }
struct StrictNumberField:View {
  @Binding var text:String
  var kind:NumberKind
  var placeholder:String
  var label:String
  @StateObject private var draft=StrictNumericDraft()
  var body:some View {
    TextField(placeholder,text:$draft.value)
      .accessibilityLabel(label)
      .monospacedDigit()
      .onAppear {draft.value=text}
      .onChange(of:draft.value) {_,v in
        if kind.accepts(v) {if text != v {text=v}}
        else {draft.value=text} 
      }
      .onChange(of:text) {_,v in
        if draft.value != v && !(kind == .decimal && Double(draft.value) != nil && Double(draft.value) == Double(v)) {
          draft.value=v
        }
      }
  }
}
struct SettingsHeightKey:PreferenceKey {
  static var defaultValue:[String:CGFloat]=[:]
  static func reduce(value:inout [String:CGFloat],nextValue:()->[String:CGFloat]) {value.merge(nextValue(),uniquingKeysWith:{_,new in new})}
}
extension View {
  func reportSettingsHeight(_ key:String)->some View {
    background(GeometryReader{geo in Color.clear.preference(key:SettingsHeightKey.self,value:[key:geo.size.height])})
  }
}
struct ParameterRow<Content:View>: View {
  let title:String
  let english:Bool
  var labelWidth:CGFloat?=nil
  @ViewBuilder let content:()->Content
  var body:some View {
    HStack(spacing:8) {
      Text(title).font(.system(size:13,weight:.semibold))
        .lineLimit(1).minimumScaleFactor(0.85)
        .frame(width:labelWidth ?? (english ? 110:82),alignment:.leading)
      content().frame(maxWidth:.infinity,alignment:.leading)
    }.frame(maxWidth:.infinity,minHeight:UIGrid.rowHeight,alignment:.leading)
  }
}
final class ParameterMenuState:ObservableObject { @Published var open=false }
struct ParameterOption:View {
  let title:String
  let action:()->Void
  @EnvironmentObject private var menu:ParameterMenuState
  init(_ title:String,action:@escaping ()->Void){self.title=title;self.action=action}
  var body:some View {
    Button {action();menu.open=false} label:{
      Text(title).frame(maxWidth:.infinity,alignment:.leading).padding(.vertical,3).contentShape(Rectangle())
    }.buttonStyle(.plain)
  }
}
struct ParameterMenu<Content:View>:View {
  let value:String
  let name:String
  var minHeight:CGFloat=UIGrid.rowHeight
  @ViewBuilder let content:()->Content
  @StateObject private var state=ParameterMenuState()
  var body:some View {
    Button {state.open.toggle()} label:{
      HStack(spacing:6) {
        Text(value).lineLimit(1).minimumScaleFactor(0.8)
        Spacer(minLength:2)
        Image(systemName:"chevron.up.chevron.down").font(.system(size:11)).foregroundStyle(.secondary)
      }.padding(.horizontal,9).frame(maxWidth:.infinity,minHeight:minHeight,alignment:.leading)
        .background(Color.secondary.opacity(0.13),in:RoundedRectangle(cornerRadius:6))
        .overlay(RoundedRectangle(cornerRadius:6).stroke(Color.secondary.opacity(0.24)))
        .contentShape(Rectangle())
    }.buttonStyle(.plain).frame(maxWidth:.infinity,alignment:.leading)
      .accessibilityLabel(name+", "+value)
      .popover(isPresented:$state.open,arrowEdge:.bottom) {
        ScrollView {
          VStack(alignment:.leading,spacing:UIGrid.tight) {
            content().environmentObject(state)
          }.frame(maxWidth:.infinity,alignment:.leading).padding(12)

        }.frame(width:240).frame(maxHeight:320)
      }
  }
}
struct ParameterNumeric:View {
  @Binding var text:String
  let kind:NumberKind
  let placeholder:String
  let name:String
  let unit:String
  var body:some View {
    HStack(spacing:6) {
      StrictNumberField(text:$text,kind:kind,placeholder:placeholder,label:name).textFieldStyle(.plain)
      Text(unit).font(.system(size:11)).foregroundStyle(.secondary)
    }.padding(.horizontal,9).frame(maxWidth:.infinity,minHeight:UIGrid.rowHeight)
      .background(.background,in:RoundedRectangle(cornerRadius:6))
      .overlay(RoundedRectangle(cornerRadius:6).stroke(Color.secondary.opacity(0.35)))
  }
}
struct GeometryControls:View {
  @Binding var p:Preset
  var english:Bool
  var locked:Bool
  var showSize=true
  var showFPS=true
  let sizes=["1280x720","1920x1080","2048x1080","2560x1440","3840x2160","4096x2160","6144x3456","7680x4320","1080x1920","2160x3840"]
  let rates=["24000/1001","24","25","30000/1001","30","48","50","60000/1001","60","100","120"]
  func t(_ zh:String,_ en:String)->String {english ? en:zh}
  func rateLabel(_ text:String)->String {["24000/1001":"23.976","30000/1001":"29.97","60000/1001":"59.94"][text] ?? text}
  func dim(_ index:Int)->Binding<String> {
    Binding(get:{
      let parts=p.size.components(separatedBy:"x");return parts.count==2 ? parts[index]:""
    },set:{ value in
      guard NumberKind.integer.accepts(value) else{return}
      var parts=p.size.components(separatedBy:"x")
      if parts.count != 2 {parts=["",""]}
      parts[index]=value
      p.size=parts.joined(separator:"x")
    })
  }
  var body:some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      if showSize {
        ParameterRow(title:t("输出分辨率","Resolution"),english:english) {
          ParameterMenu(value:p.size.isEmpty ? t("跟随源","Source") : sizes.contains(p.size) ? p.size.replacingOccurrences(of:"x",with:" × ") : t("自定义","Custom"),name:t("输出分辨率","Resolution")) {
            ParameterOption(t("保持原尺寸","Keep source")){p.size=""}
            Divider()
            ForEach(sizes,id:\.self){v in ParameterOption(v.replacingOccurrences(of:"x",with:" × ")){p.size=v}}
            Divider()
            ParameterOption(t("自定义尺寸","Custom size")){p.size="x"}
          }
        }
        if !p.size.isEmpty {
          ParameterRow(title:t("宽 × 高","W × H"),english:english) {
            HStack(spacing:5) {
              StrictNumberField(text:dim(0),kind:.integer,placeholder:t("宽","W"),label:t("宽度","Width")).frame(minWidth:30,maxWidth:.infinity)
              Text("×").foregroundStyle(.secondary)
              StrictNumberField(text:dim(1),kind:.integer,placeholder:t("高","H"),label:t("高度","Height")).frame(minWidth:30,maxWidth:.infinity)
              Text("px").font(.system(size:11)).foregroundStyle(.secondary)
            }
          }
        }
      }
      if showFPS {
        ParameterRow(title:t("目标帧率","Frame rate"),english:english) {
          ParameterMenu(value:p.fps.isEmpty ? t("跟随源","Source") : (p.manualFPS==true || !rates.contains(p.fps)) ? t("自定义","Custom") : rateLabel(p.fps)+" fps",name:t("目标帧率","Frame rate")) {
            ParameterOption(t("跟随源","Source")){p.fps="";p.manualFPS=false}
            Divider()
            ForEach(rates,id:\.self){v in ParameterOption(rateLabel(v)+" fps"){p.fps=v;p.manualFPS=false}}
            Divider()
            ParameterOption(t("自定义帧率","Custom FPS")){p.fps=" ";p.manualFPS=true}
          }
        }
        if p.manualFPS==true || (!p.fps.isEmpty && !rates.contains(p.fps)) {
          ParameterRow(title:t("数值","Value"),english:english) {
            ParameterNumeric(text:Binding(get:{p.fps==" " ? "":p.fps},set:{p.fps=$0.isEmpty ? " ":$0}),kind:.fps,placeholder:"29.97",name:t("自定义帧率","Custom FPS"),unit:"fps")
          }
        }
      }
    }.disabled(!p.custom || locked)
  }

}

struct RAWExport:View {
  @ObservedObject var s:Studio
  var codec:String {s.rawCodec}
  var bitrate:String {s.rawBitrate}
  var t:(String,String)->String {s.t}
  func pick(_ text:String,folder:Bool=false)->URL? {
    let p=NSOpenPanel()
    p.message=text;p.canChooseDirectories=folder;p.canChooseFiles = !folder
    p.allowsMultipleSelection=false;p.resolvesAliases=false
    return p.runModal() == .OK ? p.url:nil
  }
  func start(){
    guard !scoped,s.paused,s.active.isEmpty,!s.transaction else {return}
    let rate=Double(bitrate)
    if codec=="hevc" && (rate == nil || !rate!.isFinite || rate! < 20 || rate! > 1000) {s.alert=t("请输入 20–1000 Mbps 的目标码率","Enter target bitrate 20–1000 Mbps");return}
    guard let original=pick(t("选择 RAW 原件（支持达芬奇官方 RAW 视频格式）","Choose RAW original (Resolve-listed video RAW formats)")),
      let output=pick(t("选择独立输出目录","Choose a separate export directory"),folder:true) else{return}
    let alert=NSAlert()
    alert.messageText=t("确认 RAW 归档 · 仅导出","Confirm RAW archive · Export only")
    let encoder=codec=="lt" ? "ProRes 422 LT" : "H.265 10-bit 4:2:2 · "+bitrate+" Mbps"
    alert.informativeText=[original.path,output.path,encoder,t("保留已验证的广色域和 Log，不套用 LUT。必要时使用本机达芬奇进行无头解码。转码后不再是 RAW，体积可能不减反增。成品不得替换原片，原片不可清退。","Preserve the qualified wide gamut and Log. No creative LUT. Uses installed headless Resolve only when needed. Output is no longer RAW and may be larger. No sealing or retirement.")].joined(separator:"\n\n")
    alert.addButton(withTitle:t("取消","Cancel"));alert.addButton(withTitle:t("确认导出","Export"))
    guard alert.runModal() == .alertSecondButtonReturn else{return}
    let bridge=Bridge()
    s.rawTask=bridge;s.transaction=true;s.rawProgress=0
    s.record("RAW · Wide gamut / Log · "+original.lastPathComponent)
    bridge.call(["op":"rawAuto","path":original.path,"output":output.path,"codec":codec,"bitrate":rate ?? 120],progress:{ row in
      s.rawProgress=max(s.rawProgress,row["progress"] as? Double ?? 0)
    }) { value,error in
      s.transaction=false;s.rawTask=nil
      if let j=value as? Dict,let path=j["candidate"] as? String {
        s.record("REVIEW ONLY · "+path);s.refresh();s.playCompletionSound()
        let proof=j["verified"] as? Dict
        let saving=proof?["savingsBytes"] as? Int64 ?? 0
        let message=saving <= 0 ? t("输出体积未减少。建议保留 RAW 原件。","No storage savings. Keep the RAW original.") : t("已导出宽色域 Log 成品。请保留 RAW 原件。","Wide-gamut Log export ready. Keep the RAW original.")
        s.alert=message+"\n"+path
      } else {s.alert=error ?? "HOLD";s.record("RAW · HOLD · "+s.alert)}
    }
  }
  var body:some View {
    VStack(alignment:.leading,spacing:UIGrid.tight) {
      HStack {
        if let task=s.rawTask {
          Text(t("RAW · 解码、硬编与复核","RAW · Decode, encode and verify"))
          ProgressView(value:s.rawProgress).frame(width:145)
          Button(t("停止","Stop")){task.stop()}
        } else {
          Picker(t("RAW 输出","RAW output"),selection:$s.rawCodec){
            Text("ProRes 422 LT").tag("lt")
            Text("H.265 10-bit 4:2:2").tag("hevc")
          }.frame(width:255)
          if codec=="hevc" {StrictNumberField(text:$s.rawBitrate,kind:.decimal,placeholder:"120",label:t("目标码率","Target bitrate")).frame(width:75);Text("Mbps")}
          Button(t("RAW 自动转码","RAW auto export"),action:start).disabled(!s.paused || !s.active.isEmpty || s.transaction || s.checking)
        }
      }
      Text(t("广色域 / Log · 仅导出 · 原片保留 · 必要时后台调用达芬奇","Wide gamut / Log · Export only · Original retained · Headless Resolve if needed")).font(.system(size:11)).foregroundStyle(.secondary)
    }
  }
}


struct ThirdPartyLicensesPanel:View {
  var english:Bool
  func t(_ zh:String,_ en:String)->String {english ? en:zh}
  var body:some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      Label(t("第三方组件与许可","Third-party components & licenses"),systemImage:"doc.text.magnifyingglass").font(.system(size:13,weight:.semibold))
      Text(t("免费发行版 · 不授予额外编解码权利","Free release · no additional codec rights granted"))
        .font(.system(size:13)).foregroundStyle(.secondary)
      DisclosureGroup(t("查看组件、许可证与授权边界","Components, licenses and distribution boundaries")) {
        VStack(alignment:.leading,spacing:UIGrid.group) {
          Text(t("FFmpeg 与 FFprobe 9.0.2","FFmpeg & FFprobe 9.0.2")).font(.system(size:13,weight:.semibold))
          Text(t("内置独立命令行工具，LGPL 2.1 或更高版本。完整对应源码、构建脚本及许可随包提供。0.7.5 移除七项原生解码器和依赖 IMM5，仍保留其他 483 项。","Bundled standalone tools, LGPL 2.1 or later. Corresponding source, build script and license are included. 0.7.5 removes seven native decoders and dependent IMM5; 483 other entries remain."))
          Link(t("FFmpeg 官方许可","FFmpeg license"),destination:URL(string:"https://ffmpeg.org/legal.html")!)
          Divider()
          Text("OSV2MKV 0.2.0").font(.system(size:13,weight:.semibold))
          Text(t("内置固定版本独立工具，MIT 许可，保留作者及第三方署名。","Bundled fixed-version standalone tool, MIT licensed; upstream and dependency notices included."))
          Link(t("OSV2MKV 官方许可","OSV2MKV license"),destination:URL(string:"https://github.com/djkcyl/osv2mkv/blob/v0.2.0/LICENSE")!)
          Divider()
          Text(t("苹果系统框架","Apple system frameworks")).font(.system(size:13,weight:.semibold))
          Text(t("调用 macOS 自带的 VideoToolbox 和 AVFoundation 等公开接口，不复制系统编解码器。系统解码不等于全部硬件解码；视频仅硬编。项目不授额外许可，不转嫁发行方义务。","Uses public macOS VideoToolbox and AVFoundation APIs; no system codecs are copied. System decoding may use software; video encoding is hardware only. No additional license is granted, and distributor obligations are not shifted."))
          Link(t("Apple ProRes 授权产品","Apple ProRes authorized products"),destination:URL(string:"https://support.apple.com/en-us/118584")!)
          Link(t("H.265 专利许可说明","HEVC patent licensing FAQ"),destination:URL(string:"https://accessadvance.com/faq/")!)
          Divider()
          Text("DaVinci Resolve").font(.system(size:13,weight:.semibold))
          Text(t("专有软件。仅在用户本机安装并许可使用时，通过官方无头接口解码部分 RAW。缩印室不分发其程序、解码器或授权，不绕过限制。","Proprietary software. Certain RAW formats use its documented headless interface only on a locally installed, licensed copy. Shrinkroom does not distribute Resolve, its decoders or licenses, or bypass restrictions."))
          Link(t("Blackmagic 官方开发集成说明","Blackmagic integrations"),destination:URL(string:"https://www.blackmagicdesign.com/products/davinciresolve/studio")!)
          Divider()
          Text("GPAC / MP4Box 26.07")
          Text(t("内置独立封装工具，LGPL 2.1 或更高版本。对应源码及构建说明随包提供。","Bundled standalone remux tool, LGPL-2.1-or-later; corresponding source and build instructions included."))
          Link(t("GPAC 官方许可","GPAC license"),destination:URL(string:"https://gpac.io" )!)
          Divider()
          Text("Python / PyYAML").font(.system(size:13,weight:.semibold))
          Text(t("内置运行时，Python 为 PSF 许可及相关条款，PyYAML 为 MIT 许可。","Bundled runtime: Python under PSF and related terms; PyYAML under MIT."))
          Link(t("Python 许可","Python license"),destination:URL(string:"https://docs.python.org/3/license.html")!)
          Link(t("PyYAML 许可","PyYAML license"),destination:URL(string:"https://github.com/yaml/pyyaml/blob/main/LICENSE")!)
        }.font(.system(size:13)).padding(.vertical,8).frame(maxWidth:.infinity,alignment:.leading)
      }
      Button(t("打开完整许可声明","Open full license notices")) {
        if let u=Bundle.main.resourceURL?.appendingPathComponent("THIRD_PARTY_NOTICES.txt") {NSWorkspace.shared.open(u)}
      }
    }
  }
}
