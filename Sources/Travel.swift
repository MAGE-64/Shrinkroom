import SwiftUI
import Foundation

final class CheckState:ObservableObject {
  @Published var metadata=false
  @Published var decode=false
  @Published var message=""
  @Published var worker:Bridge?
}
struct TechnicalPanel:View {
  let product:Product
  let en:Bool
  @StateObject private var check=CheckState()
  func t(_ zh:String,_ us:String)->String {en ? us:zh}
  var body:some View {
    VStack(alignment:.leading,spacing:UIGrid.tight) {
      HStack {
        Toggle(t("完整解码","Full decode"),isOn:$check.decode).disabled(check.worker != nil)
        Toggle(t("元数据核对","Metadata"),isOn:$check.metadata).disabled(check.worker != nil || product.state=="retired")
        Spacer()
        if let b=check.worker {
          ProgressView().controlSize(.small)
          Button(t("停止","Stop")){b.stop()}
        } else {
          Button(t("技术检查","Run checks")){
            check.message=""
            let bridge=Bridge()
            check.worker=bridge
            bridge.call(["op":"technical","id":product.id,"decode":check.decode,"metadata":check.metadata]) { value,error in
              check.worker=nil
              guard let result=value as? Dict else {check.message=error ?? "HOLD";return}
              var notes=[String]()
              if let n=result["videoTracks"] as? Int {notes.append(t("完整解码通过 · \(n) 路视频","Decoded · \(n) video tracks"))}
              if result["rawBridge"] as? Bool == true {notes.append(t("仅核对时间轴、时间码、色彩标记与音频","Timeline, timecode, color tags and audio only"))}
              else if let n=result["tracks"] as? Int {notes.append(t("元数据核对通过 · \(n) 条轨","Metadata verified · \(n) tracks"))}
              if result["retimed"] as? Bool == true {notes.append(t("已改帧率，未比较视频逐帧时间轴","Retimed video timeline excluded"))}
              check.message=notes.joined(separator:"  /  ")
            }
          }.disabled(!check.decode && !check.metadata)
        }
      }.controlSize(.small)
      if !check.message.isEmpty {Text(check.message).font(.system(size:11)).textSelection(.enabled)}
    }.onDisappear{check.worker?.stop()}.onChange(of:check.decode){_,_ in check.message=""}.onChange(of:check.metadata){_,_ in check.message=""}
  }
}
