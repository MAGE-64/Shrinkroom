import Foundation
import AVFoundation
import CoreImage
import Metal
import Darwin

// A stdio-only child of the isolated export engine. No input can select an executable.
enum RenderError:Error {case source, layout, pixels, timing, color, decode, truncated}
func note(_ text:String) {FileHandle.standardError.write(Data((text+"\n").utf8))}
// Matrix: ITU-R BT.2020 linear RGB → XYZ → DJI D-Gamut RGB (DJI X9 D-Log/D-Gamut White Paper, pp. 3,7).
// No creative LUT, exposure change or knee. Public X9 native curve only. Actual camera EI is not inferred.
let clipKernelSource = """
kernel vec4 rangeMask(__sample p) {
  float n = (min(p.r,min(p.g,p.b)) < 0.0) ? 1.0 : 0.0;
  float h = (max(p.r,max(p.g,p.b)) > 1.0) ? 1.0 : 0.0;
  return vec4(n,h,max(n,h),1.0);
}
"""
let logKernelSource = """
float dlog(float x) {
  if (x <= 0.0078) { return 6.025*x+0.0929; }
  return (log2(x*0.9892+0.0108)/3.321928095)*0.256663+0.584555;
}
kernel vec4 x9Log(__sample p) {
  vec3 q = vec3(dot(p.rgb,vec3(0.985869632,-0.048304513,0.062464303)),
                dot(p.rgb,vec3(-0.018456309,0.860383381,0.158004783)),
                dot(p.rgb,vec3(0.013837824,0.082933711,0.903402478)));
  return vec4(dlog(q.r),dlog(q.g),dlog(q.b),1.0);
}
"""
@main struct RawRenderWide {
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
    guard r.canAdd(o),let gpu=MTLCreateSystemDefaultDevice(),let kernel=CIColorKernel(source:logKernelSource),let clippingKernel=CIColorKernel(source:clipKernelSource) else {throw RenderError.pixels}
    r.add(o)
    guard r.startReading() else {throw RenderError.decode}
    defer {r.cancelReading()}
    let ctx=CIContext(mtlDevice:gpu,options:[.workingColorSpace:NSNull(),.outputColorSpace:NSNull(),.cacheIntermediates:false,.outputPremultiplied:false])
    let bounds=CGRect(x:0,y:0,width:width,height:height)
    let row=width*8
    let buffer=UnsafeMutableRawPointer.allocate(byteCount:row*height,alignment:64)
    defer {buffer.deallocate()}
    var count=0
    var low:Float=Float.infinity,high:Float = -Float.infinity
    var outside=0
    var clippedFractions:Double=0,negativeFractions:Double=0,highlightFractions:Double=0,worstFrame:Double=0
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
      let image=CIImage(cvPixelBuffer:im,options:[.colorSpace:NSNull()]).transformed(by:CGAffineTransform(translationX:0,y:CGFloat(height)).scaledBy(x:1,y:-1))
      guard let transformed=kernel.apply(extent:bounds,arguments:[image]) else {throw RenderError.color}
      let mn=transformed.applyingFilter("CIAreaMinimum",parameters:[kCIInputExtentKey:CIVector(cgRect:bounds)])
      let mx=transformed.applyingFilter("CIAreaMaximum",parameters:[kCIInputExtentKey:CIVector(cgRect:bounds)])
      var a=[Float](repeating:0,count:4),b=[Float](repeating:0,count:4)
      a.withUnsafeMutableBytes { ctx.render(mn,toBitmap:$0.baseAddress!,rowBytes:16,bounds:CGRect(x:0,y:0,width:1,height:1),format:.RGBAf,colorSpace:nil) }
      b.withUnsafeMutableBytes { ctx.render(mx,toBitmap:$0.baseAddress!,rowBytes:16,bounds:CGRect(x:0,y:0,width:1,height:1),format:.RGBAf,colorSpace:nil) }
      guard a.prefix(3).allSatisfy({$0.isFinite}),b.prefix(3).allSatisfy({$0.isFinite}) else {throw RenderError.color}
      low=min(low,a.prefix(3).min()!);high=max(high,b.prefix(3).max()!)
      if a.prefix(3).min()! < 0 || b.prefix(3).max()! > 1 {
        outside+=1
        guard let mask=clippingKernel.apply(extent:bounds,arguments:[transformed]) else {throw RenderError.color}
        let avg=mask.applyingFilter("CIAreaAverage",parameters:[kCIInputExtentKey:CIVector(cgRect:bounds)])
        var fractions=[Float](repeating:0,count:4)
        fractions.withUnsafeMutableBytes {ctx.render(avg,toBitmap:$0.baseAddress!,rowBytes:16,bounds:CGRect(x:0,y:0,width:1,height:1),format:.RGBAf,colorSpace:nil)}
        guard fractions.prefix(3).allSatisfy({$0.isFinite && $0 >= 0 && $0 <= 1}) else {throw RenderError.color}
        negativeFractions+=Double(fractions[0]);highlightFractions+=Double(fractions[1]);clippedFractions+=Double(fractions[2]);worstFrame=max(worstFrame,Double(fractions[2]))
      }
      ctx.render(transformed,toBitmap:buffer,rowBytes:row,bounds:bounds,format:.RGBA16,colorSpace:nil)
      if count==0 {note("AVFoundation RGBAHalf linear BT.2020 → DJI D-Gamut / native D-Log mathematical transform, no LUT; RGB16 full range") }
      try FileHandle.standardOutput.write(contentsOf:Data(bytesNoCopy:buffer,count:row*height,deallocator:.none))
      count+=1
      return true
    }) {}
    guard count==frames,r.status == .completed else {throw RenderError.truncated}
    note("DLOG_UNCLAMPED_EXTREMA min=\(low) max=\(high) outOfRangeFrames=\(outside) averageClippedPixelFraction=\(clippedFractions/Double(count)) negativeFraction=\(negativeFractions/Double(count)) highlightFraction=\(highlightFractions/Double(count)) worstFrameFraction=\(worstFrame)")
    note("AVFoundation COMPLETE frames=\(count) width=\(width) height=\(height) PTS checked, duration from packet table")
  }
}
