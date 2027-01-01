import Foundation
import AVFoundation
import CoreImage
import Metal
import Darwin

// A stdio-only child of the isolated export engine. No input can select an executable.
enum RenderError:Error {case source, layout, pixels, timing, color, decode, truncated}
func note(_ text:String) {FileHandle.standardError.write(Data((text+"\n").utf8))}
@main struct RawRender {
  static func main() async {
    do {try await run()} catch {note("HOLD · "+String(describing:error));exit(1)}
  }
  static func run() async throws {
    let args=CommandLine.arguments
    guard args.count==7,let width=Int(args[2]),let height=Int(args[3]),let frames=Int(args[4]),
          let timescale=Int32(args[5]),let duration=Int64(args[6]),width>0,height>0,frames>0,duration>0,timescale>0 else {throw RenderError.layout}
    let url=URL(fileURLWithPath:args[1])
    guard url.resolvingSymlinksInPath().path==url.path,try url.resourceValues(forKeys:[.volumeIsLocalKey]).volumeIsLocal==true else {throw RenderError.source}
    let asset=AVURLAsset(url:url)
    let tracks=try await asset.loadTracks(withMediaType:.video)
    guard tracks.count==1,let t=tracks.first,try await t.load(.preferredTransform) == .identity,
          let f=try await t.load(.formatDescriptions).first, [0x61707268,0x6170726e].contains(f.mediaSubType.rawValue) else {throw RenderError.layout}
    let r=try AVAssetReader(asset:asset)
    let o=AVAssetReaderTrackOutput(track:t,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_64RGBAHalf])
    o.alwaysCopiesSampleData=false
    guard r.canAdd(o),let gpu=MTLCreateSystemDefaultDevice(),let linear=CGColorSpace(name:CGColorSpace.extendedLinearITUR_2020),let display=CGColorSpace(name:CGColorSpace.itur_709) else {throw RenderError.pixels}
    r.add(o)
    guard r.startReading() else {throw RenderError.decode}
    defer {r.cancelReading()}
    let ctx=CIContext(mtlDevice:gpu,options:[.workingColorSpace:linear,.cacheIntermediates:false,.outputPremultiplied:false])
    let bounds=CGRect(x:0,y:0,width:width,height:height)
    let row=width*8
    let buffer=UnsafeMutableRawPointer.allocate(byteCount:row*height,alignment:64)
    defer {buffer.deallocate()}
    var count=0
    while try autoreleasepool(invoking:{ () throws ->Bool in
      guard let sample=o.copyNextSampleBuffer() else{return false}
      guard let im=CMSampleBufferGetImageBuffer(sample),CVPixelBufferGetWidth(im)==width,CVPixelBufferGetHeight(im)==height,
            CVPixelBufferGetPixelFormatType(im)==kCVPixelFormatType_64RGBAHalf else {throw RenderError.pixels}
      let att=CVBufferCopyAttachments(im,.shouldPropagate) as? [String:Any] ?? [:]
      guard att[kCVImageBufferColorPrimariesKey as String] as? String == kCVImageBufferColorPrimaries_ITU_R_2020 as String,
            att[kCVImageBufferTransferFunctionKey as String] as? String == kCVImageBufferTransferFunction_Linear as String else {throw RenderError.color}
      if count==0 { note("sample PTS=\(sample.presentationTimeStamp) duration=\(sample.duration)") }
      guard sample.presentationTimeStamp==CMTime(value:Int64(count)*duration,timescale:timescale),
            (!sample.duration.isValid || sample.duration==CMTime(value:duration,timescale:timescale)),count<frames else {throw RenderError.timing}
      let image=CIImage(cvPixelBuffer:im,options:[.colorSpace:linear]).transformed(by:CGAffineTransform(translationX:0,y:CGFloat(height)).scaledBy(x:1,y:-1))
      ctx.render(image,toBitmap:buffer,rowBytes:row,bounds:bounds,format:.RGBA16,colorSpace:display)
      if count==0 {note("AVFoundation / RGBAHalf linear ITU-R 2020 → Core Image Metal / RGBA16 ITU-R 709 SDR, full raster")}
      try FileHandle.standardOutput.write(contentsOf:Data(bytesNoCopy:buffer,count:row*height,deallocator:.none))
      count+=1
      return true
    }) {}
    guard count==frames,r.status == .completed else {throw RenderError.truncated}
    note("AVFoundation COMPLETE frames=\(count) width=\(width) height=\(height) PTS checked, duration from packet table")
  }
}
