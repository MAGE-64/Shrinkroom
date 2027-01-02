import SwiftUI
import UniformTypeIdentifiers

extension View {
  func panel() -> some View {
    padding(UIGrid.section).frame(maxWidth: .infinity, alignment: .leading)
      .background(.background, in: RoundedRectangle(cornerRadius: 14))
      .overlay(RoundedRectangle(cornerRadius: 14).stroke(.quaternary))
  }
}
func pixelName(_ s: String) -> String {
  switch s {
  case "yuv420p": return "8-bit 4:2:0"
  case "yuv420p10le": return "10-bit 4:2:0"
  case "yuv422p10le": return "10-bit 4:2:2"
  case "yuv444p10le": return "10-bit 4:4:4"
  default: return s
  }
}
struct Editor: View {
  @ObservedObject var s: Studio
  @Binding var p: Preset
  var osv: Bool
  var source: String
  var sourceCodec: String = ""
  var requires422HEVC=false
  var locked=false
  var wide=false
  var t: (String, String) -> String { s.t }
  var options: [Cap] { s.caps.filter { $0.codec == p.codec && (!requires422HEVC || $0.pixel == SourceCodecPolicy.requiredPixel) } }
  var cap: Cap? {
    options.first { $0.pixel == (p.pixel.isEmpty ? source : p.pixel) }
      ?? (source.isEmpty ? options.first : nil)
  }
  var rateText:Binding<String> {
    Binding(get:{p.rate>0 ? String(format:"%g",p.rate):""},
            set:{p.rate=Double($0) ?? 0})
  }
  var body: some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      Label(t("编码预设","Preset"),systemImage:"slider.horizontal.3").font(.system(size:13,weight:.semibold))
      HStack {
      Menu {
        ForEach(s.library.presets) { item in
          Button(item.displayName(s.en)) { p = s.sourceCodecPreset(item, nil); if ["h264","hevc"].contains(sourceCodec) && p.codec != sourceCodec { p.codec=sourceCodec;p.mode="ABR";p.pixel="";p.proresProfile=nil } }
        }
        Divider()
        Button(t("新建自定义", "New custom")) {
          p = Preset(name: t("新预设", "New preset"), rate: osv ? 40 : 50, custom: true)
        }
      } label: {
        Text(p.displayName(s.en))
      }

        Spacer(minLength:8)
        Toggle(t("自定义处理","Custom processing"),isOn:Binding(
          get:{p.custom},set:{v in p.custom=v;if !v {p.size="";p.fps="";p.manualFPS=false}}))
          .disabled(osv || locked)
      }
      if !p.custom {
        Text(t("低码率与特殊格式默认受保护，航拍按所选参数处理","Low-bitrate and special formats are protected; drone footage uses selected settings"))
          .font(.system(size:13)).foregroundStyle(.secondary)
      }
      Divider()
      if osv {
        VStack(alignment:.leading,spacing:UIGrid.row) {
          Label(t("输出参数","Output parameters"),systemImage:"slider.horizontal.3").font(.system(size:13,weight:.semibold))
          Text("HEVC · Main 10 · 4:2:0 · VideoToolbox")
          Text(t("仅调整单路码率，其余参数保持源规格","Only per-lens bitrate can change; keep source settings")).font(.system(size:13)).foregroundStyle(.secondary)
          rateControl
          Text(t("双路合计","Combined") + String(format:" %.2f Mbps + ",p.rate*2) + t("音轨和数据","audio & data")).font(.system(size:13))
        }
      } else if wide {
        HStack(alignment:.top,spacing:18) {
          outputControls.frame(minWidth:235,maxWidth:.infinity,alignment:.topLeading)
          Divider()
          codecControls.frame(minWidth:235,maxWidth:.infinity,alignment:.topLeading)
        }
      } else {
        outputControls
        Divider()
        codecControls
      }
      if !p.size.isEmpty || !p.fps.isEmpty || !p.pixel.isEmpty || !p.container.isEmpty {
        Text(t("已指定输出规格，封装变化时不可封回","Output overrides set; changed containers cannot be sealed"))
          .font(.system(size:13)).foregroundStyle(.orange)
      }
    }.textFieldStyle(.roundedBorder)
  }
  var rateControl:some View {
    ParameterRow(title:osv ? t("单路目标码率","Per-lens bitrate"):t("目标码率","Target bitrate"),english:s.en) {
      ParameterNumeric(text:rateText,kind:.decimal,placeholder:"50",name:t("目标码率","Target bitrate"),unit:"Mbps")
    }
  }
  var outputControls:some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      Label(t("输出参数","Output parameters"),systemImage:"slider.horizontal.3").font(.system(size:13,weight:.semibold))
      GeometryControls(p:$p,english:s.en,locked:locked,showSize:true,showFPS:false)
      if ["ABR","CBR"].contains(p.mode) {rateControl}
      else if p.mode=="Quality" {
        Stepper(t("目标质量","Target quality")+" \(p.quality)",value:$p.quality,in:1...100)
      } else {
        Text(t("ProRes 由档次决定码率","ProRes bitrate depends on profile")).font(.system(size:13)).foregroundStyle(.secondary)
      }
      GeometryControls(p:$p,english:s.en,locked:locked,showSize:false,showFPS:true)
      if locked {Text(t("专用格式必须保留源尺寸和时间轴","Protected format: keep source geometry and timing")).font(.system(size:13)).foregroundStyle(.orange)}
      else if !p.custom {Text(t("开启自定义后可更改分辨率和帧率","Enable custom processing to change dimensions and frame rate")).font(.system(size:11)).foregroundStyle(.secondary)}
      if !p.valid {Text(t("请检查宽高、码率和帧率","Check dimensions, bitrate and frame rate")).foregroundStyle(.orange).font(.system(size:11))}
    }
  }
  var codecControls:some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      HStack(spacing:6) {
        Label(t("编码与封装","Codec & container"),systemImage:"film").font(.system(size:13,weight:.semibold)).lineLimit(1).minimumScaleFactor(0.8)
        Spacer(minLength:4)
        if p.codec != "prores", cap?.fast == true {
          Toggle(t("优先速度","Prefer speed"),isOn:$p.speed)
            .toggleStyle(.switch).controlSize(.small).font(.system(size:11))
            .help(t("优先编码速度，可能降低压缩效率或画质余量；归档建议关闭","Prioritize encoding speed; may trade off efficiency or quality. Leave off for archiving."))
        }
      }.frame(maxWidth:.infinity,alignment:.leading)
      ParameterRow(title:t("编码","Codec"),english:s.en) {
        ParameterMenu(value:p.codec.uppercased(),name:t("编码","Codec")) {
          ForEach(Array(Set(s.caps.map(\.codec))).filter { !["h264","hevc"].contains(sourceCodec) || $0 == sourceCodec }.sorted(),id:\.self) { v in
            ParameterOption(v.uppercased()) {
              p.codec=v;p.mode=v=="prores" ? "Profile":"ABR";p.pixel="";p.speed=false
              if v=="prores" {p.container="mov";p.gop=0}
            }
          }
        }
      }
      ParameterRow(title:t("采样","Pixel"),english:s.en) {
        ParameterMenu(value:p.pixel.isEmpty ? t("跟随源","Source"):pixelName(p.pixel),name:t("采样","Pixel")) {
          ParameterOption(t("跟随源","Source")) {p.pixel=""}
          ForEach(options,id:\.pixel) { c in ParameterOption(pixelName(c.pixel)){p.pixel=c.pixel} }
        }
      }
      if cap == nil && !s.checking {
        Text(t("该组合未通过硬件试写","Hardware combination unavailable")).foregroundStyle(.orange).font(.system(size:11))
      }
      ParameterRow(title:t("控制","Mode"),english:s.en) {
        ParameterMenu(value:p.mode,name:t("控制","Mode")) {
          ForEach(cap?.modes ?? [],id:\.self) { v in ParameterOption(v){p.mode=v} }
        }
      }
      if p.codec=="prores" {
        let profile=p.proresProfile ?? (p.pixel.contains("444") ? "4444":"standard")
        let profiles=p.pixel.contains("444") ? ["4444","xq"]:["proxy","lt","standard","hq"]
        let names=["4444":"4444","xq":"4444 XQ","proxy":"422 Proxy","lt":"422 LT","standard":"422","hq":"422 HQ"]
        ParameterRow(title:t("ProRes 档次","ProRes profile"),english:s.en) {
          ParameterMenu(value:names[profile] ?? profile,name:t("ProRes 档次","ProRes profile")) {
            ForEach(profiles,id:\.self) { v in ParameterOption(names[v] ?? v){p.proresProfile=v} }
          }
        }
      }
      ParameterRow(title:t("封装","Container"),english:s.en) {
        ParameterMenu(value:p.container.isEmpty ? t("跟随源","Source"):p.container.uppercased(),name:t("封装","Container")) {
          ParameterOption(t("跟随源","Source")) {p.container=""}
          ParameterOption("MOV"){p.container="mov"}
          if p.codec != "prores" {ParameterOption("MP4"){p.container="mp4"}}
        }
      }
    }
  }

}

struct Main: View {
  @ObservedObject var s: Studio
  var t: (String, String) -> String { s.t }
  var body: some View {
    VStack(spacing: 0) {
      StageBar(s:s)
      Divider()
      Group {
        switch s.page {
        case 1: products
        case 2: historyView
        case 3: settings
        case 4: WorkflowGuide(s: s)
        default: workspace
        }
      }.frame(maxWidth: .infinity, maxHeight: .infinity)
      Divider()
      footer
    }.frame(minWidth: 1030, minHeight: 670)
      .overlay(
        RoundedRectangle(cornerRadius: 16).stroke(.teal, lineWidth: s.hover ? 3 : 0)
          .allowsHitTesting(false)
      )
      .dropDestination(for: URL.self) { urls, _ in
        s.add(urls)
        return true
      } isTargeted: {
        s.hover = $0
      }
      .onOpenURL { s.add([$0]) }
      .onChange(of: s.library.english) { s.save() }
      .alert(
        t("请检查", "Check details"),
        isPresented: Binding(get: { !s.alert.isEmpty }, set: { if !$0 { s.alert = "" } })
      ) {
        Button("OK") { s.alert = "" }
      } message: {
        Text(s.alert)
      }
  }
  var workspace: some View {
    GeometryReader { geo in
      let maxSidebar = max(220,min(500,geo.size.width-610-8))
      let width = min(maxSidebar,max(220,s.dragWidth ?? CGFloat(s.library.sidebarWidth ?? 270)))
      HStack(spacing:0) {
      VStack(alignment: .leading, spacing: UIGrid.group) {
        VStack(alignment:.leading,spacing:UIGrid.group) {
          VStack(alignment:.leading,spacing:UIGrid.tight) {
          Text(t("素材队列", "Media queues")).font(.system(size:13,weight:.semibold))
          HStack(spacing:8) {
            QueuePicker(s:s)
            QueueIcon(icon:"plus",name:t("新建队列","New queue")) {s.askCreateQueue()}
          }
          }
          VStack(alignment:.leading,spacing:UIGrid.tight) {
            HStack(spacing:UIGrid.row) {
              Text(t("输出位置","Output location")).font(.system(size:13,weight:.semibold))
              Spacer()
              if s.currentQueueOverride != nil { Button(t("恢复默认","Reset")) { s.setQueueOutput(nil) }.controlSize(.small) }
              QueueIcon(icon:"folder",name:t("选择队列输出目录","Choose output folder")) {s.chooseQueueOutput()}
            }.disabled(scoped || !s.active.isEmpty || !s.paused || s.transaction)
            Text(scoped ? s.library.output : (s.currentQueueOverride ?? t("默认 · 原目录旁 _PendingReview","Default · beside source _PendingReview"))).font(.system(size:11)).lineLimit(2).truncationMode(.middle).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true).help(s.currentQueueOverride ?? t("按默认规则","Default rule"))
          }
          VStack(alignment:.leading,spacing:UIGrid.tight) {
            Text(t("编码策略","Codec policy")).font(.system(size:13,weight:.semibold))
            ParameterMenu(value:s.currentCodecPolicy == "hevc" ? t("统一输出 H.265","All H.265") : s.currentCodecPolicy == "h264" ? t("统一输出 H.264","All H.264") : t("保持源 H.264 / H.265","Preserve H.264 / H.265"),name:t("编码策略","Codec policy"),minHeight:UIGrid.queueControl) {
              ParameterOption(t("保持源 H.264 / H.265","Preserve H.264 / H.265")){s.setCodecPolicy("preserve")}
              ParameterOption(t("统一输出 H.265","All H.265")){s.setCodecPolicy("hevc")}
              ParameterOption(t("统一输出 H.264","All H.264")){s.setCodecPolicy("h264")}
            }.frame(maxWidth:.infinity,alignment:.leading)
              .disabled(scoped || !s.active.isEmpty || !s.paused || s.transaction)
            Text(t("普通 H.264 10-bit 4:2:2 自动输出 H.265 10-bit 4:2:2；强制 H.264 冲突则拒绝。OSV 保持原生格式。","Ordinary H.264 10-bit 4:2:2 uses H.265 10-bit 4:2:2; forced H.264 conflicts are rejected. OSV stays native."))
              .font(.system(size:11)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
          }
          if s.currentIntraCount>0 {
            VStack(alignment:.leading,spacing:UIGrid.tight) {
              Label(t("已确认帧内素材 · \(s.currentIntraCount) 条","Confirmed intra-frame · \(s.currentIntraCount)"),systemImage:"exclamationmark.triangle").font(.system(size:13,weight:.semibold)).foregroundStyle(.orange)
              Text(t("普通 AVC/HEVC 重编码可能改为帧间。可移除 \(s.currentIntraRemovable.count) 条；不影响已完成或正在处理的素材。","Normal AVC/HEVC re-encoding may use inter-frame compression. \(s.currentIntraRemovable.count) eligible; active and completed jobs remain.")).font(.system(size:11)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
              Button(t("移除全部帧内素材","Remove all intra-frame media")) {
                s.intraQueue=s.currentQueueID;s.intraQueueName=s.currentQueueName;s.intraIDs=s.currentIntraRemovable;s.confirmIntraRemoval=true
              }.controlSize(.small).disabled(s.currentIntraRemovable.isEmpty || s.transaction)
                .confirmationDialog(t("仅从当前队列移除？","Remove from this queue only?"),isPresented:$s.confirmIntraRemoval,titleVisibility:.visible) {
                  Button(t("移除 \(s.intraIDs.count) 条","Remove \(s.intraIDs.count) items")) {s.removeConfirmedIntra(queue:s.intraQueue,planned:s.intraIDs)}
                  Button(t("取消","Cancel"),role:.cancel){}
                } message: {
                  Text(t("从“\(s.intraQueueName)”移除尚未处理的已确认帧内主片。原片及 CPF、XML、LRF 等关联文件均保留在磁盘；正在处理和已完成任务不变。","Remove eligible confirmed intra-frame clips from “\(s.intraQueueName)”. Source and CPF, XML, LRF companions stay on disk; active and completed jobs remain."))
                }
            }
          }
          Button { s.choose() } label: {
            Label(t("添加素材", "Add media"), systemImage:"plus").frame(maxWidth:.infinity)
          }.buttonStyle(.borderedProminent).keyboardShortcut("o")
        }.padding(.horizontal,UIGrid.sidebarInset).padding(.top,UIGrid.section)
        HStack {
          Text(t("主视频", "Primary clips") + " · \(s.visibleJobs.count)").font(.system(size:13,weight:.semibold)).lineLimit(1).minimumScaleFactor(0.85)
          Spacer()
          Button {
            if let i = s.index {
              s.library.jobs.remove(at: i)
              s.selected = s.visibleJobs.first?.id
              s.save()
            }
          } label: {
            Text(t("移出队列","Remove")).lineLimit(1).fixedSize()
          }
          .help(t("移出队列（保留源文件）","Remove from queue (keep source file)"))
          .disabled(s.index == nil || s.active == s.selected)
        }.padding(.horizontal,UIGrid.sidebarInset)
        List(s.visibleJobs, selection: $s.selected) { j in
          VStack(alignment: .leading, spacing: UIGrid.tight) {
            Text(j.url.lastPathComponent).font(.system(size:13,weight:.medium)).lineLimit(2).truncationMode(
              .middle)
            Text(s.label(j.status) + " · " + j.preset.displayName(s.en)).font(.system(size:11)).foregroundStyle(
              .secondary
            ).fixedSize(horizontal:false,vertical:true)
            if let m = j.media, m.sidecarBytes > 0 {
              let files = (m.lrfBytes ?? 0) > 0 ? ["LRF"] : []
              Text((j.status == "done" ? t("已随片输出：","Output with clip: ") : t("已附：","Attached: ")) + (files + (m.xmlFiles ?? []) + (m.cpfFiles ?? [])).joined(separator:s.en ? ", " : "、"))
                .font(.system(size:11)).foregroundStyle(j.status == "done" ? Color.teal : Color.secondary).fixedSize(horizontal:false,vertical:true)
            }
            if j.status == "running" { ProgressView(value: j.progress) }
          }.padding(.vertical,UIGrid.tight).tag(j.id)
        }.listStyle(.sidebar)
        Label(t("拖入文件或文件夹", "Drop files or folders"), systemImage: "tray.and.arrow.down")
          .font(.system(size:11)).foregroundStyle(.secondary).padding(.horizontal,UIGrid.sidebarInset).padding(.bottom,UIGrid.section)
      }.frame(width:width).frame(maxHeight:.infinity)
      ZStack {
        Rectangle().fill(Color.clear)
        Rectangle().fill(s.splitterHover || s.dragWidth != nil ? Color.accentColor : Color.secondary.opacity(0.22)).frame(width:s.splitterHover || s.dragWidth != nil ? 2:1)
      }.frame(width:8).frame(maxHeight:.infinity)
        .contentShape(Rectangle())
        .onHover { hovering in
          s.splitterHover=hovering
          if hovering { NSCursor.resizeLeftRight.set() } else { NSCursor.arrow.set() }
        }
        .gesture(DragGesture(minimumDistance:1,coordinateSpace:.named("queueResize")).onChanged { value in
          s.dragWidth=min(maxSidebar,max(220,value.location.x-4))
        }.onEnded { value in
          s.library.sidebarWidth=Double(min(maxSidebar,max(220,value.location.x-4)));s.dragWidth=nil;s.save()
        })
        .accessibilityLabel(t("调整队列宽度","Resize media queue"))
        .help(t("左右拖动调整队列宽度","Drag left or right to resize the queue"))
      Group {
        if s.page == 5 { parameterPage } else { mediaPage }
      }.frame(maxWidth:.infinity,maxHeight:.infinity)
      }.coordinateSpace(name:"queueResize")
    }
  }
  var mediaPage: some View {
    VStack(alignment: .leading, spacing: 0) {
      HStack {
        VStack(alignment:.leading, spacing:UIGrid.tight) {
          Label(t("整理待压缩素材", "Organize source media"), systemImage:"film.stack").font(.system(size:18,weight:.semibold))
          Text(t("按项目或相机分组，检查素材与附属文件。", "Group by project or camera; review source clips and sidecars.")).foregroundStyle(.secondary)
        }
        Spacer()
        Button(t("下一步：压缩参数", "Next: encode settings")) { s.page = 5 }.buttonStyle(.borderedProminent)
      }.padding(UIGrid.page)
      Divider()
      if let i=s.index {
        ScrollView { detail(s.library.jobs[i]).padding(22) }.frame(maxWidth:.infinity,maxHeight:.infinity)
      } else {
        VStack(spacing:UIGrid.section) {
          Image(systemName:"film.stack").font(.system(size:52)).foregroundStyle(.teal)
          Text(t("添加素材，选择压缩方案", "Add media, choose an encoding plan")).font(.system(size:18,weight:.semibold))
          Text(t("拖入文件或文件夹，也可创建多个队列分类管理。", "Drop files or folders, or create queues to organize your media.")).foregroundStyle(.secondary)
          Button(t("选择文件或文件夹", "Choose files or folders")) { s.choose() }.buttonStyle(.borderedProminent).controlSize(.large)
          Button(t("查看流程图", "View workflow")) { s.page = 4 }
        }.frame(maxWidth:.infinity,maxHeight:.infinity)
      }
    }.frame(maxWidth:.infinity,maxHeight:.infinity)
  }
  var toolbarPreset:Binding<Preset> {
    guard let index=s.index else{return $s.editing}
    let j=s.library.jobs[index]
    return Binding(get:{s.library.jobs.first{$0.id==j.id}?.preset ?? j.preset},set:{v in
      if let n=s.library.jobs.firstIndex(where:{$0.id==j.id}) {
        s.library.jobs[n].preset=j.osv ? v:s.sourceCodecPreset(v,s.library.jobs[n].media,queueID:j.queueID)
        s.save()
      }
    })
  }
  var parameterPage: some View {
    VStack(alignment: .leading, spacing:0) {
      HStack {
        VStack(alignment:.leading,spacing:UIGrid.tight) {
          Label(t("设置压缩方案", "Configure encoding"),systemImage:"slider.horizontal.3").font(.system(size:18,weight:.semibold))
          Text(t("选择预设与目标码率，默认保留原始画幅", "Choose a preset and target bitrate; retain source geometry by default.")).foregroundStyle(.secondary)
        }
        Spacer()
        Button(t("导出与归档", "Deliver and archive")) { s.page=1 }.buttonStyle(.borderedProminent)
      }.padding(UIGrid.page)
      Divider()
      ScrollView {
        VStack(alignment:.leading,spacing:UIGrid.section) {
          if let i=s.index {
            let j=s.library.jobs[i]
            if !j.osv, let m=j.media, SourceCodecPolicy.requiresHEVC(m.videoCodec,m.pixel) {
              let conflict=SourceCodecPolicy.conflict(m.videoCodec,m.pixel,s.codecPolicy(j.queueID ?? "default"),j.preset.pixel)
              Label(conflict == "H264_CONFLICT" ? t("强制 H.264 冲突：请选择保持或 H.265。","Forced H.264 conflicts: select Preserve or H.265.") : conflict == "PIXEL_CONFLICT" ? t("输出必须保持 10-bit 4:2:2。","Output must stay 10-bit 4:2:2.") : t("特殊规则：H.264 10-bit 4:2:2 → H.265 10-bit 4:2:2，保留位深和色度。","Special rule: H.264 10-bit 4:2:2 → H.265 10-bit 4:2:2, retaining depth and chroma."),systemImage:conflict == nil ? "checkmark.shield" : "exclamationmark.triangle").font(.system(size:13,weight:.semibold)).foregroundStyle(conflict == nil ? Color.secondary : Color.orange)
            }
            Editor(s:s,p:Binding(get:{s.library.jobs.first{$0.id==j.id}?.preset ?? j.preset},set:{v in
              if let n=s.library.jobs.firstIndex(where:{$0.id==j.id}) { s.library.jobs[n].preset=j.osv ? v : s.sourceCodecPreset(v,s.library.jobs[n].media,queueID:j.queueID); s.save() }
            }),osv:j.osv,source:j.media?.pixel ?? "",sourceCodec:j.osv ? "" : s.forcedCodec(j.media,j.queueID ?? "default"),requires422HEVC:!j.osv && (j.media.map{SourceCodecPolicy.requiresHEVC($0.videoCodec,$0.pixel)} ?? false),locked:!(j.media?.protection ?? "").isEmpty || !(j.media?.rawKind ?? "").isEmpty,wide:true).id(j.id).disabled(["running","done","inspect"].contains(j.status)).panel()
          } else {
            VStack(alignment:.leading,spacing:UIGrid.group) {
              Text(t("默认预设", "Default preset")).font(.system(size:13,weight:.semibold))
              Text(t("尚未选中素材。可先新建或编辑预设，添加素材后再调整单片参数。", "No clip selected. Create or edit a preset now, then adjust individual clips after adding media.")).foregroundStyle(.secondary)
              Editor(s:s,p:$s.editing,osv:s.editing.id=="osv",source:"",wide:true)
            }.panel()
          }
        VStack(alignment:.leading,spacing:UIGrid.group) {
          Label(t("方案预览", "Plan preview"),systemImage:"eye").font(.system(size:13,weight:.semibold))
          if let i=s.index {
            let j=s.library.jobs[i]
            Text(j.url.lastPathComponent).font(.system(size:13,weight:.semibold)).textSelection(.enabled)
            if let m=j.media {
              HStack(alignment:.top,spacing:18) {
                VStack(alignment:.leading,spacing:UIGrid.row) {
                  Text(t("源素材","Source media")).font(.system(size:13,weight:.semibold))
                  LabeledContent(t("原始尺寸","Source size"),value:"\(m.width) × \(m.height)")
                  LabeledContent(t("原始帧率","Source FPS"),value:String(format:"%.3f fps",m.fps))
                  LabeledContent(t("源编码","Source codec"),value:m.videoCodec.uppercased())
                  LabeledContent(t("源文件大小","Source file size"),value:bytes(m.size))
                }.frame(maxWidth:.infinity,alignment:.topLeading)
                Divider()
                VStack(alignment:.leading,spacing:UIGrid.row) {
                  Text(t("目标输出","Target output")).font(.system(size:13,weight:.semibold))
                  LabeledContent(t("输出尺寸","Output size"),value:j.preset.size.isEmpty ? "\(m.width) × \(m.height)" : j.preset.size.replacingOccurrences(of:"x",with:" × "))
                  LabeledContent(t("输出帧率","Output FPS"),value:(j.preset.fps.isEmpty ? String(format:"%.3f",m.fps):j.preset.fps)+" fps")
                  LabeledContent(t("输出编码","Output codec"),value:j.preset.codec.uppercased())
                  LabeledContent(t("预计视频大小","Estimated video size"),value:j.estimate.map(bytes) ?? "—")
                }.frame(maxWidth:.infinity,alignment:.topLeading)
              }.font(.system(size:13))
              Text(t("预估不含音轨和附属数据，实际大小以导出为准", "Estimate excludes audio and sidecars; final size may vary")).font(.system(size:11)).foregroundStyle(.secondary)
            }
            Divider()
            Text(t("缩印待确认成品", "Pending review output")).font(.system(size:13,weight:.semibold))
            Text(j.status == "done" && !j.folder.isEmpty ? j.folder : s.outputFor(j)).font(.system(size:13)).textSelection(.enabled)
            Text(t("导出后先人工查看，原片在封回及单独确认清退前保留。", "Review the output first. The original is retained until separately confirmed for retirement.")).font(.system(size:11)).foregroundStyle(.secondary)
          } else {
            Text(t("选择左侧素材后显示源尺寸、目标尺寸和预计输出容量。", "Select a clip to compare source dimensions, target dimensions and estimated size.")).foregroundStyle(.secondary)
          }
        }.panel()

        if !scoped {
          VStack(alignment:.leading,spacing:UIGrid.row) {
            if let i=s.index, !(s.library.jobs[i].media?.rawKind ?? "").isEmpty {
              Label(t("RAW 转码 · 独立输出","RAW conversion · export only"),systemImage:"film.stack").font(.system(size:13,weight:.semibold))
              RAWExport(s:s)
            } else {
              DisclosureGroup(t("RAW 素材转码 · 独立输出","RAW conversion · export only")) { RAWExport(s:s).padding(.top,8) }
            }
          }.panel()
        }
        }.padding(UIGrid.page)
      }.frame(maxWidth:.infinity,maxHeight:.infinity)
      Divider()
      PresetToolbar(s:s,p:toolbarPreset,osv:s.index.map{s.library.jobs[$0].osv} ?? (s.editing.id=="osv"))
        .padding(.horizontal,20).padding(.vertical,12).background(.bar)
        .disabled(s.index.map{["running","done","inspect"].contains(s.library.jobs[$0].status)} ?? false)
    }.frame(maxWidth:.infinity,maxHeight:.infinity)
  }
  func detail(_ j: Job) -> some View {
    VStack(alignment: .leading, spacing: UIGrid.section) {
      Text(j.url.lastPathComponent).font(.system(size:18,weight:.semibold))
      Text(j.url.path).font(.system(size:13)).foregroundStyle(.secondary).textSelection(.enabled)
      if let m = j.media {
        if let note=m.protection,!note.isEmpty {Label(note,systemImage:"lock.shield").font(.system(size:13)).foregroundStyle(.orange)}
        if let raw=m.rawKind, !raw.isEmpty {
          Label(t("RAW：请在压缩参数页使用 RAW 自动转码。仅独立导出并保留原件。","RAW: Use RAW auto export on the encode settings page. Export only; original retained."),systemImage:"exclamationmark.triangle").font(.system(size:13)).foregroundStyle(.orange)
        }
        VStack(alignment: .leading, spacing: UIGrid.row) {
          Text("\(m.width) × \(m.height)   ·   \(m.fps,specifier:"%.3f") fps").font(.system(size:18,weight:.semibold))
          Text("\(duration(m.seconds))    \(m.bitrate,specifier:"%.2f") Mbps    \(bytes(m.size))")
          Text(m.format + "  " + m.device).font(.system(size:11)).foregroundStyle(.secondary)
          Divider()
          DisclosureGroup(t("查看素材技术规格", "Show media technical details")) { Text(m.details).font(.system(size:13,design:.monospaced)).lineSpacing(UIGrid.tight).textSelection(.enabled) }
          if let xml=m.xmlFiles, !xml.isEmpty { Label((j.status=="done" ? t("已随片输出 XML：","XML output with clip: ") : t("已附 XML：","Attached XML: ")) + xml.joined(separator:", "),systemImage:"paperclip").font(.system(size:13)).foregroundStyle(j.status=="done" ? Color.teal : Color.secondary) }
          if let cpf=m.cpfFiles, !cpf.isEmpty { Label((j.status=="done" ? t("已随片输出 CPF：","CPF output with clip: ") : t("已附带 CPF：","Attached CPF: ")) + cpf.joined(separator:", "),systemImage:"paperclip").font(.system(size:13)).foregroundStyle(j.status=="done" ? Color.teal : Color.secondary) }
          if m.confirmedIntra {Label(t("已确认帧内编码","Confirmed intra-frame encoding"),systemImage:"exclamationmark.triangle").font(.system(size:13)).foregroundStyle(.orange)}
        }.panel()
        if let n = j.actual ?? j.estimate {
          HStack {
            Text(j.actual == nil ? t("目标视频估算", "Video estimate") : t("实际成品", "Actual output"))
            Spacer()
            Text(bytes(n)).bold()
            Text(String(format: "%+.1f%%", 100 * (Double(n) / Double(max(1, m.size)) - 1)))
              .foregroundStyle(n < m.size ? .green : .orange)
          }.panel()
        }
      }
      HStack {
        Text(s.label(j.status)).font(.system(size:13,weight:.semibold))
        Spacer()
        if ["failed", "cancelled", "discarded"].contains(j.status) { Button(t("重新排队此片", "Retry this clip")) { s.retry() } }
        if j.status == "done" { Button(t("查看成品", "Review")) { s.page = 1 } }
        if !j.folder.isEmpty {
          Button(t("日志目录", "Job folder")) {
            NSWorkspace.shared.open(URL(fileURLWithPath: j.folder))
          }
        }
      }
      if !j.reason.isEmpty {
        Text(j.reason).font(.system(size:13)).foregroundStyle(.orange).textSelection(.enabled)
      }
      if j.osv {
        if let m = j.media { companion(m) }
        gps
      }
    }
  }
  func companion(_ m: Media) -> some View {
    let n = m.lrfBytes ?? 0
    return Label(
      n > 0
        ? t("同名 LRF 原样保留 · ", "Original LRF retained · ") + bytes(n) + " · SHA-256"
        : t("未找到同名 LRF，仅处理 OSV，不生成替代文件", "No matching LRF. OSV only, no substitute created."),
      systemImage: n > 0 ? "paperclip" : "exclamationmark.triangle"
    ).font(.system(size:13)).foregroundStyle(n > 0 ? Color.teal : Color.orange)
  }
  var gps: some View {
    Label(
      t(
        "LRF 不单独转码或清退。GPS、速度和海拔需源文件有有效记录，并在 DJI Studio 对照。",
        "LRF is never encoded or retired separately. Check GPS, speed and altitude against valid source records in DJI Studio."
      ), systemImage: "location.slash"
    ).font(.system(size:13)).foregroundStyle(.secondary)
  }

  var footer: some View {
    let run = s.library.jobs.first { $0.id == s.active }
    let queueID=s.processingQueueID ?? s.currentQueueID
    let jobs = s.library.jobs.filter { ($0.queueID ?? "default") == queueID }
    let total = jobs.reduce(0.0) { $0 + ($1.status == "done" ? 1 : ($1.status == "running" ? $1.progress : 0)) } / Double(max(1, jobs.count))
    let source = jobs.compactMap { $0.media?.size }.reduce(0, +)
    let sourceLRF = jobs.compactMap { $0.media?.lrfBytes }.reduce(0, +)
    let outputLRF = jobs.filter { $0.actual != nil }.compactMap { $0.media?.lrfBytes }.reduce(0, +)
    let sourceXML = jobs.compactMap { $0.media?.xmlBytes }.reduce(0,+)
    let outputXML = jobs.filter { $0.actual != nil }.compactMap { $0.media?.xmlBytes }.reduce(0,+)
    let sourceCPF = jobs.compactMap { $0.media?.cpfBytes }.reduce(0,+)
    let outputCPF = jobs.filter { $0.actual != nil }.compactMap { $0.media?.cpfBytes }.reduce(0,+)
    let pendingVideo = jobs.filter { $0.actual == nil && ["waiting","running"].contains($0.status) }.compactMap { $0.estimate }.reduce(0,+)
    let held = s.products.map(\.heldBackupBytes).reduce(0,+)
    let retired = s.products.compactMap(\.retiredLogicalBytes).reduce(0,+)
    let saved = jobs.reduce(Int64(0)) { sum, j in
      sum + (j.actual == nil ? 0 : (j.media?.size ?? 0) - (j.actual ?? 0))
    }
    return HStack(alignment: .bottom, spacing: 14) {
      VStack(alignment: .leading, spacing: UIGrid.tight) {
        HStack {
          Text(
            s.checking
              ? t("正在检测本机硬件…", "Checking local hardware…")
              : s.transaction
                ? t("正在核对并交换文件…", "Verifying files…")
                : s.active.isEmpty
                  ? t("当前编码器：Apple 硬件编码", "Encoder: Apple hardware")
                  : t("当前：", "Current: ") + s.label(s.stage))
          if let j = run {
            Text(
              String(format: "%.2f×", j.speed) + "   ETA "
                + duration((j.media?.seconds ?? 0) * (1 - j.progress) / j.speed))
          }
          Spacer()
          Text(
            t("源视频", "Source media") + " " + bytes(source) + "    " + t("成品视频", "Output media") + " "
              + bytes(jobs.compactMap { $0.actual }.reduce(0, +)) + "    " + t("预计净差额", "Potential savings") + " "
              + bytes(saved))
          Text(t("总队列进度 · ", "Total queue · ") + s.queueName(queueID) + " · \(jobs.filter{$0.status == "done"}.count)/\(jobs.count) · \(Int(total*100))%")
        }.font(.system(size:11)).monospacedDigit()
        ProgressView(value:total)
        Text(t("剩余 ","Remaining ") + "\(jobs.filter{["waiting","running","inspect"].contains($0.status)}.count) · " + t("需处理 ","Needs attention ") + "\(jobs.filter{["failed","cancelled"].contains($0.status)}.count)").font(.system(size:11)).foregroundStyle(.secondary)
        HStack {
          Text(t("当前片段进度","Current clip progress")).font(.system(size:11,weight:.semibold))
          if let run { Text(run.url.lastPathComponent).lineLimit(1).truncationMode(.middle); Spacer(); Text("\(Int(run.progress*100))%") }
          else { Text(t("等待开始","Idle")).foregroundStyle(.secondary); Spacer(); Text("0%") }
        }.font(.system(size:13)).monospacedDigit()
        ProgressView(value:run?.progress ?? 0).tint(.teal)
        HStack {
          Text(t("附属文件 ", "Companions ") + bytes(sourceLRF+sourceXML+sourceCPF) + " → " + bytes(outputLRF+outputXML+outputCPF))
          Text(t("待编码估算", "Pending video est.") + " " + bytes(pendingVideo))
          Text(t("回退/恢复副本", "Transaction copies") + " " + bytes(held))
          Text(t("已清退原片(逻辑)", "Retired originals (logical)") + " " + bytes(retired))
          Spacer()
        }.font(.system(size:11)).monospacedDigit().foregroundStyle(.secondary)
        TimelineView(.periodic(from: .now, by: 10)) { _ in
          VolumeAvailability(path: s.displayedOutput, english: s.en)
        }
      }
      VStack(alignment:.trailing,spacing:UIGrid.row) {
        HStack(spacing:8) {
          Button(t("取消当前", "Cancel current")) {
            s.cancelCurrent()
          }.disabled(run == nil || s.stopping)
          Button(t("暂停后续", "Pause next")) { s.paused = true }.disabled(s.paused)
          Button(t("开始此队列", "Start this queue")) {
            s.startCurrentQueue()
          }.buttonStyle(.borderedProminent)
            .disabled(
              !s.canStart)
        }
        Toggle(isOn:Binding(get:{s.completionSound},set:{s.setCompletionSound($0)})) {
          Label(t("完成提示音","Completion sound"),systemImage:s.completionSound ? "speaker.wave.2" : "speaker.slash")
            .font(.system(size:11))
        }.toggleStyle(.switch).controlSize(.small)
          .help(t("每条素材成功生成后播放一次提示音","Play one sound after each successful output"))
      }
    }.padding(.horizontal, 20).padding(.vertical, 14)
  }
  var products: some View {
    VStack(alignment: .leading, spacing: UIGrid.section) {
      HStack {
        Text(t("缩印待确认成品 · 检查后再归档", "Deliver · review before sealing")).font(.system(size:18,weight:.semibold))
        Spacer()
        Button {
          s.refresh()
        } label: {
          Image(systemName: "arrow.clockwise")
        }
        Text(t("已选", "Selected") + " \(s.picked.count)")
        Button(s.label("seal")) { s.confirm("seal") }.disabled(
          s.picked.isEmpty || !s.targets.allSatisfy(\.canSeal))
        Button(s.label("restore")) { s.confirm("restore") }.disabled(
          s.picked.isEmpty || !s.targets.allSatisfy { $0.state == "sealed" })
        Button(s.label("purge"), role: .destructive) { s.confirm("purge") }.disabled(
          s.picked.isEmpty || !s.targets.allSatisfy { $0.state == "sealed" })
      }.disabled(s.transaction || !s.active.isEmpty || !s.paused)
      Text(
        t(
          "⌘ 多选。普通封装变化仅导出；合格 RAW 另走显式归档验证、替换与恢复。备份保留至单独确认清退。",
          "⌘ selects multiple items. Ordinary container changes are export-only; qualified RAW has a separate verified archive workflow. Backups remain until separately deleted."
        )
      ).foregroundStyle(.secondary)
      HStack(alignment:.top,spacing:12) {
      List(s.products, selection: $s.picked) { p in
        VStack(alignment: .leading, spacing: UIGrid.row) {
          HStack(alignment:.firstTextBaseline,spacing:7) {
            Text(URL(fileURLWithPath:p.source).lastPathComponent).font(.system(size:13,weight:.semibold)).lineLimit(2)
            Spacer(minLength:4)
            Text(s.label(p.state)).font(.system(size:13)).foregroundStyle(.teal)
          }
          HStack(spacing:6) {
            if let group=p.queueName {Text(group).foregroundStyle(.secondary)}
            Text(p.preset+" · "+bytes(p.verified.output.size))
            if p.rawArchiveEligible == true {Text(t("RAW 归档：需画质与真实重连","RAW archive: quality and real relink required")).foregroundStyle(.orange)} else if !p.compatible {Text(t("仅导出","Export only")).foregroundStyle(.orange)}
          }.font(.system(size:11))
          HStack(spacing:7) {
            Button(t("打开成品","Open output")) {NSWorkspace.shared.open(URL(fileURLWithPath:p.candidate))}
            Button("Finder") {NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:p.candidate)])}
            Spacer(minLength:4)
            if !scoped && p.state=="ready" && p.backup.isEmpty {
              Button(t("删除生成","Delete output"),role:.destructive){s.discard(p)}.help(t("仅删除尚未封回的本条成品及随行输出，保留原片","Delete only this unsealed output and its exported companions; keep original"))
                .disabled(s.transaction || !s.active.isEmpty || !s.paused)
            }
            if ["sealed","raw-sealed","raw-verified"].contains(p.state) {
              Button(t("定位备份","Find backup")){NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:p.backup)])}
            }
          }.controlSize(.small)
          if !scoped && p.rawArchiveEligible == true {
            HStack {
              if p.state=="ready",p.rawArchiveProof == nil { Button(t("RAW 归档验证","Verify RAW archive")){s.rawArchiveAction(p,"rawArchivePrepare")} }
              if ["ready","raw-prepared"].contains(p.state),p.rawArchiveProof != nil { Button(t("RAW 归档替换","Install archival MOV")){s.rawArchiveAction(p,"rawArchiveSeal")} }
              if p.state=="raw-sealed" { Button(t("验证落地 MOV 重连","Verify installed MOV")){s.rawArchiveAction(p,"rawArchiveVerify")} }
              if ["raw-sealed","raw-verified"].contains(p.state) {Button(t("恢复 RAW","Restore RAW")){s.rawArchiveAction(p,"rawArchiveRestore")} }
              if p.state=="raw-verified" {Button(t("清退 RAW 原片","Permanently delete RAW"),role:.destructive){s.rawArchiveAction(p,"rawArchivePurge")} }
            }.controlSize(.small).disabled(s.transaction || !s.active.isEmpty || !s.paused)
            Text(t("缩印室负责文件级替换，不会自动替你修改达芬奇工程中的 RAW 素材引用。","Shrinkroom handles file-level replacement but does not automatically change RAW clip references in your Resolve projects.")).font(.system(size:11)).foregroundStyle(.secondary)
            DisclosureGroup(t("如何在达芬奇中完成替换","How to replace in Resolve")) {
              VStack(alignment:.leading,spacing:5) {
                Text(t("1. 在缩印室完成 RAW 归档验证并确认替换。新 MOV 放在原目录、同主文件名；原 RAW 暂存在同卷备份。","1. Verify RAW archival and confirm installation in Shrinkroom. The new MOV is beside the original path with the same stem; RAW is protected on the same volume."))
                Text(t("2. 先备份正式工程，打开正确的达芬奇工程。媒体池中找到原 RAW 片段，右键选择 Replace Clip（替换片段），指定下方实际落地的 MOV；勿把 MOV 改成 RAW 扩展名。","2. Back up and open the correct production project. Find the original RAW clip in the Media Pool, right-click Replace Clip, then choose the installed MOV shown below. Never rename MOV as RAW."))
                Text(t("3. 检查帧数、起始时间码、剪辑点、音轨和色彩。RAW ISO、白平衡和显影控制不再可调。逐一完成所有引用该素材的正式工程；缩印室的隔离工程测试不代表已修改正式工程。","3. Check frame count, start timecode, edit points, audio and color. RAW ISO, white balance and development controls are no longer adjustable. Check every production project using the clip; Shrinkroom's isolated test does not modify any production project."))
                Text(t("4. 全部检查通过并完成落地 MOV 验证后，才自行确认清退。若有问题，点击恢复 RAW，再在达芬奇用 Replace Clip 选择恢复后的原路径。清退后不可恢复。","4. Only choose permanent deletion after every project check and installed MOV verification passes. If anything fails, restore RAW, then use Replace Clip to select the restored original path. Deletion cannot be undone."))
              }.font(.system(size:11)).textSelection(.enabled)
            }
            if let target=p.rawArchive?.target {Text(t("正式落地：","Installed target: ")+target).font(.system(size:11)).foregroundStyle(.secondary);if ["raw-sealed","raw-verified","raw-retired"].contains(p.state) {Button(t("打开落地 MOV","Open installed MOV")) {NSWorkspace.shared.open(URL(fileURLWithPath:target))}.controlSize(.small)}}
          }
          Text(p.source + "\n→ " + p.candidate).font(.system(size:11)).foregroundStyle(.secondary)
          if let original = p.originalBytes {
            Text(t("原视频 ", "Original media ") + bytes(original) + " · " + t("成品差额 ", "Potential saving ") + bytes(original - p.verified.output.size) + " · LRF " + bytes(p.verified.output.lrfBytes ?? 0) + " · " + t("事务副本 ", "Transaction copy ") + bytes(p.heldBackupBytes)).font(.system(size:11)).monospacedDigit()
          }
          if let n = p.retiredLogicalBytes {
            Text(t("已移除原片逻辑大小 ", "Removed original logical size ") + bytes(n) + " · " + t("清退时卷可用空间变化 ", "Observed free-space change ") + (p.observedFreeDeltaBytes.map(bytes) ?? t("未记录", "not recorded"))).font(.system(size:11)).foregroundStyle(.secondary)
          }
          DisclosureGroup(t("成品技术规格", "Output details")) {
            if p.source.lowercased().hasSuffix(".osv") { companion(p.verified.output) }
            if let xml=p.verified.output.xmlFiles, !xml.isEmpty { Label(t("已随片输出 XML：","XML output with clip: ") + xml.joined(separator:", "),systemImage:"paperclip").foregroundStyle(.teal) }
            if let cpf=p.verified.output.cpfFiles, !cpf.isEmpty { Label(t("已随片输出 CPF：","CPF output with clip: ") + cpf.joined(separator:", "),systemImage:"paperclip").foregroundStyle(.teal) }
            Text(p.verified.output.details).font(.system(size:11)).textSelection(.enabled)
          }
          if let w = p.warning { Text(w).foregroundStyle(.orange) }
        }.padding(.vertical,UIGrid.tight).tag(p.id)
      }.overlay {
        if s.products.isEmpty {
          ContentUnavailableView(t("暂无成品", "No products"), systemImage: "tray")
        }
      }.frame(minWidth:360,idealWidth:480,maxWidth:520)
      Divider()
      ReviewPreview(product:s.picked.count==1 ? s.targets.first : nil,english:s.en).frame(maxWidth:.infinity,maxHeight:.infinity)
      }
    }.padding(UIGrid.page)
  }
  var historyView: some View {
    VStack(alignment:.leading,spacing:UIGrid.group) {
      HStack {
        Text(t("本地历史", "Local history")).font(.system(size:18,weight:.semibold))
        Spacer()
        Button(t("显示日志目录", "Show logs")) { NSWorkspace.shared.open(base) }
      }
      ScrollView {
        Text(s.log).font(.system(size:13,design:.monospaced)).lineSpacing(UIGrid.tight).textSelection(.enabled).frame(
          maxWidth: .infinity, alignment: .leading)
      }
    }.padding(UIGrid.page)
  }
  var settings: some View {
    ScrollView {
      VStack(alignment:.leading,spacing:UIGrid.section) {
      HStack(alignment: .top, spacing: 16) {
        VStack(alignment: .leading, spacing: UIGrid.section) {
          VStack(alignment: .leading, spacing: UIGrid.row) {
            Label(t("通用与输出", "General & output"), systemImage:"gearshape").font(.system(size:13,weight:.semibold))
          ParameterRow(title:"语言 / Language",english:s.en,labelWidth:132) {
            ParameterMenu(value:s.en ? "English":"简体中文",name:"语言 / Language") {
              ParameterOption("简体中文"){s.library.english=false;s.save()}
              ParameterOption("English"){s.library.english=true;s.save()}
            }
          }
          ParameterRow(title:t("外观","Appearance"),english:s.en,labelWidth:132) {
            ParameterMenu(value:s.library.appearance=="light" ? t("浅色","Light"):s.library.appearance=="dark" ? t("深色","Dark"):t("跟随系统","System"),name:t("外观","Appearance")) {
              ParameterOption(t("跟随系统","System")){s.library.appearance="system";s.save()}
              ParameterOption(t("浅色","Light")){s.library.appearance="light";s.save()}
              ParameterOption(t("深色","Dark")){s.library.appearance="dark";s.save()}
            }
          }
          Divider()
          ParameterRow(title:t("完成提示音","Completion sound"),english:s.en,labelWidth:132) {
            ParameterMenu(value:s.selectedCompletionSound == "custom" ? (s.library.completionSoundFile.map{URL(fileURLWithPath:$0).lastPathComponent} ?? "Glass") : s.selectedCompletionSound == "Glass" ? t("Glass（默认）","Glass (default)") : s.selectedCompletionSound,name:t("完成提示音","Completion sound")) {
              ForEach(s.systemSounds,id:\.self) { name in
                ParameterOption(name == "Glass" ? t("Glass（默认）","Glass (default)") : name){s.setCompletionSoundName(name)}
              }
              if let path=s.library.completionSoundFile { ParameterOption(URL(fileURLWithPath:path).lastPathComponent){s.setCompletionSoundName("custom")} }
            }
          }
          HStack(spacing:8) {
            Text(t("右下角控制是否播放","Use the footer to toggle playback")).font(.system(size:11)).foregroundStyle(.secondary)
            Spacer(minLength:4)
            Button(t("试听","Preview")){s.playCompletionSound(preview:true)}
            Button(t("导入声音…","Choose sound…")){s.chooseCompletionSound()}
          }
          Divider()
          ParameterRow(title:t("默认预设","Default preset"),english:s.en,labelWidth:132) {
            ParameterMenu(value:s.library.preferred == "auto" ? t("按素材自动选择","Automatic") : (s.library.presets.first{$0.id==s.library.preferred}?.displayName(s.en) ?? t("按素材自动选择","Automatic")),name:t("默认预设","Default preset")) {
              ParameterOption(t("按素材自动选择","Automatic")){s.library.preferred="auto";s.save()}
              ForEach(s.library.presets.filter{$0.id != "osv"}) { p in ParameterOption(p.displayName(s.en)){s.library.preferred=p.id;s.save()} }
            }
          }
          Divider()
          HStack {
            Text(t("待确认成品输出目录","Output directory")).font(.system(size:13,weight:.semibold))
            Spacer()
            Button(t("更改…","Change…")) {
              let panel=NSOpenPanel();panel.canChooseDirectories=true;panel.canChooseFiles=false
              if panel.runModal() == .OK,let u=panel.url,(try? u.resourceValues(forKeys:[.volumeIsLocalKey]).volumeIsLocal)==true {
                s.library.directoryStamp=folderStamp(u.path);s.library.output=u.path;s.library.outputMode="custom";s.save()
              }
            }.disabled(scoped || !s.active.isEmpty)
          }
          if !scoped {
            ParameterRow(title:t("成品位置","Output location"),english:s.en,labelWidth:132) {
              ParameterMenu(value:s.sourceAdjacent ? t("与源目录同级（默认）","Beside source folder (default)") : t("指定输出目录","Selected output folder"),name:t("成品位置","Output location")) {
                ParameterOption(t("与源目录同级（默认）","Beside source folder (default)")){s.library.outputMode="adjacent";s.save()}
                ParameterOption(t("指定输出目录","Selected output folder")){s.library.outputMode="custom";s.save()}
              }
            }.disabled(!s.active.isEmpty)
          }
          Text(s.sourceAdjacent ? (s.displayedOutput.isEmpty ? t("导入素材后自动确定：原目录名_PendingReview", "Determined on import: source folder + _PendingReview") : s.displayedOutput) : s.library.output).textSelection(.enabled)
          TimelineView(.periodic(from: .now, by: 10)) { _ in
            VolumeAvailability(path: s.displayedOutput, english: s.en)
          }

          }.panel()
          MCPConnect(s:s).panel()
          VStack(alignment: .leading, spacing: UIGrid.row) {
            Label(t("RAW 解码后端", "RAW decoding backends"), systemImage: "film.stack").font(.system(size:13,weight:.semibold))
            Text(t("苹果原生解码：已验证的 ProRes RAW 素材可直接处理，无需达芬奇。", "Apple native decoding: verified ProRes RAW footage can be processed without Resolve."))
            Text(t("达芬奇后台解码：佳能 CRM、Sony X-OCN 等部分 RAW 使用本机已安装的 DaVinci Resolve 无头模式（-nogui）。无需打开达芬奇界面，所有操作和进度都留在缩印室。", "Resolve background decoding: some RAW formats, including Canon CRM and Sony X-OCN, use an installed DaVinci Resolve in headless (-nogui) mode. All controls and progress remain in Shrinkroom."))
            HStack {
              let resolve = "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents"
              let installed = FileManager.default.isExecutableFile(atPath: resolve + "/MacOS/Resolve") && FileManager.default.isExecutableFile(atPath: resolve + "/Applications/ResolveMCP")
              Image(systemName: installed ? "checkmark.circle" : "exclamationmark.circle").foregroundStyle(installed ? Color.green : Color.orange)
              Text(installed ? t("已检测到本机达芬奇及其接口（不代表所有格式已验收）", "Local Resolve and interface detected (not all formats verified)") : t("未检测到所需达芬奇及接口，相关 RAW 将暂停并提示", "Required Resolve/interface not detected; dependent RAW jobs will be held."))
            }.font(.system(size:13))
            Text(t("缩印室不内置达芬奇的专有解码器。相关格式、版本和许可取决于本机安装。使用中的达芬奇不会被强制退出。输出视频仍使用 VideoToolbox 硬件编码。RAW 默认仅导出；合格 RAW 可经独立验证与明确确认归档替换。", "Shrinkroom does not bundle Resolve's proprietary decoders. Format support depends on the installed version and license. An active Resolve session is never forcibly closed. Output is hardware-encoded with VideoToolbox. RAW exports by default; qualified RAW may enter separately verified and explicitly confirmed archival replacement.")).font(.system(size:11)).foregroundStyle(.secondary)
          }.frame(maxWidth: .infinity, alignment: .leading).panel()
        }.frame(maxWidth:.infinity,alignment:.topLeading).reportSettingsHeight("left")
        VStack(alignment:.leading, spacing:UIGrid.section) {
          VStack(alignment:.leading,spacing:UIGrid.group) {
            Editor(s:s,p:$s.editing,osv:s.editing.id=="osv",source:"")
            Divider()
            PresetToolbar(s:s,p:$s.editing,osv:s.editing.id=="osv",compact:true)
          }.panel().reportSettingsHeight("preset")
          let available = max(220,(s.settingsHeights["left"] ?? 660)-(s.settingsHeights["preset"] ?? 405)-UIGrid.section)
          VStack(alignment:.leading,spacing:UIGrid.row) {
            HStack(alignment:.top) {
              VStack(alignment:.leading,spacing:UIGrid.tight) {
                Text(t("当前编码器：VideoToolbox（仅硬件）","Encoder: VideoToolbox (hardware only)")).font(.system(size:13,weight:.semibold))
                Text(t("已验证 \(s.caps.count) 种编码与位深组合","\(s.caps.count) verified codec/pixel formats")).font(.system(size:11)).foregroundStyle(.secondary)
              }
              Spacer(minLength:4)
              Button(t("重新检测","Recheck")){s.probe()}.disabled(s.checking || !s.active.isEmpty)
            }
            Divider()
            ScrollView {
              VStack(alignment:.leading,spacing:UIGrid.group) {
                ForEach(s.caps.indices,id:\.self) { i in
                  let cap=s.caps[i]
                  Text(cap.codec.uppercased()+" · "+pixelName(cap.pixel)+" · "+cap.modes.joined(separator:" / ")).font(.system(size:13))
                    .frame(maxWidth:.infinity,alignment:.leading)
                }
                if s.checking {ProgressView().controlSize(.small)}
                else if s.caps.isEmpty {Text(t("未检测到可用的硬件编码组合","No hardware encoding combinations detected")).font(.system(size:11)).foregroundStyle(.secondary)}
              }.frame(maxWidth:.infinity,alignment:.leading)
            }.frame(maxWidth:.infinity,maxHeight:.infinity,alignment:.topLeading)
              .accessibilityLabel(t("已验证编码组合","Verified encoding combinations"))
            gps.font(.system(size:11))
          }.frame(maxHeight:.infinity,alignment:.topLeading).panel().frame(height:available)
        }.frame(maxWidth:.infinity,alignment:.topLeading)
      }
      if !scoped { UpdatePanel(model:s.updates,english:s.en).panel() }
      ThirdPartyLicensesPanel(english:s.en).panel()
      }.padding(UIGrid.page)
        .onPreferenceChange(SettingsHeightKey.self) { heights in
          if heights != s.settingsHeights {s.settingsHeights=heights}
        }
    }
  }
}
@main struct ArchiveStudio: App {
  @StateObject var studio = Studio()
  var body: some Scene {
    Window("缩印室 · Shrinkroom 0.7.11", id: "studio") {
      Main(s: studio)
        .preferredColorScheme(studio.library.appearance == "dark" ? .dark : studio.library.appearance == "light" ? .light : nil)
        .onAppear {
          if !pipeMode { NSApp.activate(ignoringOtherApps: true) }
          if !scoped && !demo && !pipeMode {studio.updates.checkIfDue()}
          if demo && CommandLine.arguments.contains("--compact-test") {
            DispatchQueue.main.async {
              if let w=NSApp.windows.first(where:{$0.title.contains("0.7.11")}) {
                w.setContentSize(NSSize(width:1030,height:670));w.center()
              }
            }
          }
          if demo && studio.library.jobs.isEmpty {
            let u = base.appendingPathComponent("UI.mov")
            if fm.fileExists(atPath: u.path) { studio.add([u]) }
          }
        }
    }.defaultSize(width: 1180, height: 760)
  }
}
