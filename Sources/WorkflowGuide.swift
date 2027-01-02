import SwiftUI

struct WorkflowGuide: View {
  @ObservedObject var s: Studio
  var t: (String,String)->String { s.t }
  func step(_ number:String,_ icon:String,_ title:String,_ detail:String,_ page:Int) -> some View {
    VStack(alignment:.leading,spacing:UIGrid.group) {
      HStack { Text(number).font(.system(size:11,weight:.semibold)).padding(6).background(.teal.opacity(0.16),in:Circle())
        Spacer();Image(systemName:icon).font(.system(size:34,weight:.medium)).foregroundStyle(.teal) }
      Text(title).font(.system(size:13,weight:.semibold))
      Text(detail).font(.system(size:13)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
      Button(t("打开此页面","Open page")) { s.page=page }.buttonStyle(.bordered)
    }.frame(maxWidth:.infinity,alignment:.leading).padding(20)
      .background(.background,in:RoundedRectangle(cornerRadius:14)).overlay(RoundedRectangle(cornerRadius:14).stroke(.quaternary))
  }
  var body: some View {
    ScrollView {
      VStack(alignment:.leading,spacing:UIGrid.page) {
        Text(t("缩印室工作流程","Shrinkroom workflow")).font(.system(size:18,weight:.semibold))
        Text(t("先生成缩印待确认成品，再检查并决定是否归档。原片不会因编码而删除。","Create a pending review output, then review before archival. Encoding never deletes the original.")).font(.system(size:13,weight:.semibold)).foregroundStyle(.secondary)
        HStack(alignment:.top,spacing:12) {
          step("01","film.stack",t("添加素材队列","Add media queue"),t("按相机或项目建立队列，添加视频。LRF、XML、CPF 跟随主片。","Create queues by camera or project. Add video; LRF/XML/CPF follow the clip."),0)
          Image(systemName:"arrow.right").foregroundStyle(.secondary).padding(.top,50)
          step("02","slider.horizontal.3",t("设置压缩参数","Set encode settings"),t("选择预设，检查源尺寸与目标码率。H.264 10-bit 4:2:2 自动使用 H.265 10-bit 4:2:2，默认保持原始尺寸。","Choose a preset; H.264 10-bit 4:2:2 uses H.265 10-bit 4:2:2, retaining source dimensions by default."),5)
          Image(systemName:"arrow.right").foregroundStyle(.secondary).padding(.top,50)
          step("03","play.fill",t("开始压缩","Start encoding"),t("点击开始压缩当前队列，底部查看总进度和当前片段进度。","Start the selected queue and follow both progress bars."),5)
          Image(systemName:"arrow.right").foregroundStyle(.secondary).padding(.top,50)
          step("04","archivebox",t("导出与归档","Deliver and archive"),t("待确认成品输出到原目录同级的 _PendingReview，或指定目录。先人工播放检查，再决定后续。","Export candidates beside source or into chosen output. Review manually."),1)
        }
        Divider()
        Text(t("导出后如何处理？","What happens after export?")).font(.system(size:18,weight:.semibold))
        HStack(alignment:.top,spacing:14) {
          VStack(alignment:.leading,spacing:UIGrid.row) {
            Label(t("保留独立成品","Keep separate export"),systemImage:"folder")
            Text(t("原片保持不变，成品可单独用于剪辑或备份。","Keep the source unchanged; use the candidate for editing or backup.")).font(.system(size:13)).foregroundStyle(.secondary)
          }.panel()
          VStack(alignment:.leading,spacing:UIGrid.row) {
            Label(t("封回原路径","Seal at original path"),systemImage:"arrow.left.arrow.right")
            Text(t("首次确认后成品接回原路径，原片进入备份。可以恢复原片。","First confirmation swaps the candidate into the original path and retains a recoverable backup.")).font(.system(size:13)).foregroundStyle(.secondary)
          }.panel()
          VStack(alignment:.leading,spacing:UIGrid.row) {
            Label(t("单独确认清退","Confirm retirement"),systemImage:"checkmark.shield")
            Text(t("确认封回成品正常后，才允许删除原片备份。软件不会自动清退。","Only after your separate confirmation can the original backup be removed. Never automatic.")).font(.system(size:13)).foregroundStyle(.secondary)
          }.panel()
        }
        Text(t("异常处理：取消或未通过只影响当前主片。重新排队只重做对应任务，已经完成的素材不再重复处理。多个队列可独立启动，同一时刻只处理一个视频。","If cancelled or failed, retry only that clip. Completed tasks are not repeated. Queues start independently; one video runs at a time.")).font(.system(size:13)).foregroundStyle(.secondary)
        Button(t("开始使用：添加素材","Get started: add media")) { s.page=0; s.choose() }.buttonStyle(.borderedProminent).controlSize(.large)
      }.padding(26)
    }
  }
}
