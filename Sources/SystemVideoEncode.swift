import Foundation
import AVFoundation
import VideoToolbox
import CoreMedia
import CoreVideo

// Prototype: video-only system decode→hardware-only VT encode.
// No implicit format/rate/geometry conversion. Caller provides qualified exact timing table.
enum BridgeError:Error {case usage,source,track,pixel,timing,status(String,OSStatus),reader,writer,hardware,incomplete}
struct Tick:Decodable {let pts:Int64;let duration:Int64;let scale:Int32;let sourceIndex:Int?}
struct Plan:Decodable {let inputs:[Tick];let outputs:[Tick];let width:Int?;let height:Int?}
final class Sink {
    private let lock=NSLock()
    private var queue:[CMSampleBuffer]=[]
    private var failed:OSStatus=0
    func output(_ status:OSStatus,_ s:CMSampleBuffer?) {
        lock.lock(); defer{lock.unlock()}
        if status != noErr {failed=status;return}
        guard let s,CMSampleBufferDataIsReady(s) else{failed = -1;return}
        queue.append(s)
    }
    func take() throws->[CMSampleBuffer] {
        lock.lock();defer{lock.unlock()}
        if failed != noErr {throw BridgeError.status("encode callback",failed)}
        let x=queue;queue=[];return x
    }
}
let sinkCallback:VTCompressionOutputCallback={ ref,_,status,_,s in
    guard let ref else{return}
    Unmanaged<Sink>.fromOpaque(ref).takeUnretainedValue().output(status,s)
}
func ck(_ label:String,_ result:OSStatus) throws {if result != noErr {throw BridgeError.status(label,result)}}
@main struct SystemVideoEncode {
  static func main() async {
    do {try await run()}
    catch {FileHandle.standardError.write(Data("SYSTEM_VIDEO_HOLD: \(error)\n".utf8));exit(2)}
  }
  static func run() async throws {
    let a=CommandLine.arguments
    guard (a.count==8 || a.count==10),let index=Int(a[2]),index>=0,let rate=Int(a[5]),rate>0 else{throw BridgeError.usage}
    let mode=a.count==10 ? a[8]:"ABR";let speed=a.count==10 && a[9]=="1"
    guard ["ABR","CBR","Quality","Profile"].contains(mode),a.count==8 || ["0","1"].contains(a[9]) else{throw BridgeError.usage}
    let src=URL(fileURLWithPath:a[1]);let dst=URL(fileURLWithPath:a[6]);let ticksURL=URL(fileURLWithPath:a[7])
    guard src.standardizedFileURL.path==src.path,src.resolvingSymlinksInPath().path==src.path,
      try src.resourceValues(forKeys:[.isRegularFileKey]).isRegularFile==true,
      !FileManager.default.fileExists(atPath:dst.path),dst.pathExtension.lowercased()=="mov" else{throw BridgeError.source}
    let pixelByName:[String:OSType]=["nv12":kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,"p010":kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange,"p210":kCVPixelFormatType_422YpCbCr10BiPlanarVideoRange,"nv12full":kCVPixelFormatType_420YpCbCr8BiPlanarFullRange,"p010full":kCVPixelFormatType_420YpCbCr10BiPlanarFullRange,"p210full":kCVPixelFormatType_422YpCbCr10BiPlanarFullRange,"p410":kCVPixelFormatType_444YpCbCr10BiPlanarVideoRange]
    guard let pixel=pixelByName[a[3]] else{throw BridgeError.pixel}
    let codec:CMVideoCodecType
    let profile:CFString?
    switch (a[4],a[3]) {
    case ("h264","nv12"),("h264","nv12full"):codec=kCMVideoCodecType_H264;profile=kVTProfileLevel_H264_High_AutoLevel
    case ("hevc","nv12"),("hevc","nv12full"):codec=kCMVideoCodecType_HEVC;profile=kVTProfileLevel_HEVC_Main_AutoLevel
    case ("hevc","p010"),("hevc","p010full"):codec=kCMVideoCodecType_HEVC;profile=kVTProfileLevel_HEVC_Main10_AutoLevel
    case ("hevc","p210"),("hevc","p210full"):codec=kCMVideoCodecType_HEVC;profile=kVTProfileLevel_HEVC_Main42210_AutoLevel
    case ("proresLT","p210"):codec=kCMVideoCodecType_AppleProRes422LT;profile=nil
    case ("proresProxy","p210"):codec=kCMVideoCodecType_AppleProRes422Proxy;profile=nil
    case ("proresStandard","p210"):codec=kCMVideoCodecType_AppleProRes422;profile=nil
    case ("proresHQ","p210"):codec=kCMVideoCodecType_AppleProRes422HQ;profile=nil
    case ("prores4444","p410"):codec=kCMVideoCodecType_AppleProRes4444;profile=nil
    case ("proresXQ","p410"):codec=kCMVideoCodecType_AppleProRes4444XQ;profile=nil
    default:throw BridgeError.pixel
    }
    let planData=try Data(contentsOf:ticksURL)
    let inputTicks:[Tick],ticks:[Tick],targetWidth:Int?,targetHeight:Int?
    if let plan=try? JSONDecoder().decode(Plan.self,from:planData) {
      inputTicks=plan.inputs;ticks=plan.outputs;targetWidth=plan.width;targetHeight=plan.height
    } else {
      let old=try JSONDecoder().decode([Tick].self,from:planData)
      inputTicks=old;ticks=old.enumerated().map{Tick(pts:$0.element.pts,duration:$0.element.duration,scale:$0.element.scale,sourceIndex:$0.offset)};targetWidth=nil;targetHeight=nil
    }
    guard !ticks.isEmpty,!inputTicks.isEmpty,(ticks+inputTicks).allSatisfy({$0.scale>0 && $0.duration>0}),ticks.allSatisfy({$0.sourceIndex != nil && inputTicks.indices.contains($0.sourceIndex!)}) else{throw BridgeError.timing}
    let pts=ticks.map{CMTime(value:$0.pts,timescale:$0.scale)}
    let dur=ticks.map{CMTime(value:$0.duration,timescale:$0.scale)}
    let sourcePts=inputTicks.map{CMTime(value:$0.pts,timescale:$0.scale)}
    for i in 1..<ticks.count {guard CMTimeCompare(pts[i],pts[i-1])>0,ticks[i].sourceIndex!>=ticks[i-1].sourceIndex! else{throw BridgeError.timing}}
    for i in 1..<inputTicks.count {guard CMTimeCompare(sourcePts[i],sourcePts[i-1])>0 else{throw BridgeError.timing}}
    let asset=AVURLAsset(url:src);let tracks=try await asset.loadTracks(withMediaType:.video)
    guard tracks.indices.contains(index) else{throw BridgeError.track}
    let formats=try await tracks[index].load(.formatDescriptions)
    guard formats.count==1,let fmt=formats.first else{throw BridgeError.track}
    let size=CMVideoFormatDescriptionGetDimensions(fmt)
    let width=targetWidth ?? Int(size.width),height=targetHeight ?? Int(size.height)
    guard width>0,height>0,width<=16384,height<=16384,width%2==0,height%2==0 else{throw BridgeError.pixel}
    let scaling=width != Int(size.width) || height != Int(size.height)
    var transfer:VTPixelTransferSession?
    if scaling{try ck("pixel transfer create",VTPixelTransferSessionCreate(allocator:kCFAllocatorDefault,pixelTransferSessionOut:&transfer))}
    defer{if let transfer {VTPixelTransferSessionInvalidate(transfer)}}
    let r=try AVAssetReader(asset:asset);let o=AVAssetReaderTrackOutput(track:tracks[index],outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:pixel])
    guard r.canAdd(o) else{throw BridgeError.reader};r.add(o)
    guard r.startReading() else{throw r.error ?? BridgeError.reader}
    let sink=Sink();var ss:VTCompressionSession?
    let spec=[kVTVideoEncoderSpecification_RequireHardwareAcceleratedVideoEncoder as String:true] as CFDictionary
    try ck("create hardware",VTCompressionSessionCreate(allocator:kCFAllocatorDefault,width:Int32(width),height:Int32(height),codecType:codec,encoderSpecification:spec,imageBufferAttributes:nil,compressedDataAllocator:nil,outputCallback:sinkCallback,refcon:Unmanaged.passUnretained(sink).toOpaque(),compressionSessionOut:&ss))
    guard let session=ss else{throw BridgeError.hardware}
    defer{VTCompressionSessionInvalidate(session);if r.status == .reading {r.cancelReading()}}
    func prop(_ key:CFString,_ val:CFTypeRef) throws {try ck(key as String,VTSessionSetProperty(session,key:key,value:val))}
    if let profile {try prop(kVTCompressionPropertyKey_ProfileLevel,profile)}
    // Transfer declared system metadata verbatim; absence never invents a label.
    let colorKeys:[(CFString,CFString)]=[(kCMFormatDescriptionExtension_ColorPrimaries,kVTCompressionPropertyKey_ColorPrimaries),(kCMFormatDescriptionExtension_TransferFunction,kVTCompressionPropertyKey_TransferFunction),(kCMFormatDescriptionExtension_YCbCrMatrix,kVTCompressionPropertyKey_YCbCrMatrix),(kCMFormatDescriptionExtension_PixelAspectRatio,kVTCompressionPropertyKey_PixelAspectRatio)]
    for (from,to) in colorKeys {if let value=CMFormatDescriptionGetExtension(fmt,extensionKey:from){try prop(to,value)}}
    // ProRes LT is intra-frame by format; the ProRes hardware rejects the inter-frame reordering/bitrate properties.
    if profile != nil {
      try prop(kVTCompressionPropertyKey_AllowFrameReordering,kCFBooleanFalse)
      let fps=1/CMTimeGetSeconds(dur[0])
      guard fps.isFinite && fps>0 else{throw BridgeError.timing}
      if dur.allSatisfy({$0==dur[0]}) {try prop(kVTCompressionPropertyKey_ExpectedFrameRate,NSNumber(value:fps))}
      switch mode {
      case "ABR":try prop(kVTCompressionPropertyKey_AverageBitRate,NSNumber(value:rate))
      case "CBR":
        guard dur.allSatisfy({$0==dur[0]}) else{throw BridgeError.timing}
        try prop(kVTCompressionPropertyKey_ConstantBitRate,NSNumber(value:rate))
      case "Quality":
        guard rate<=100 else{throw BridgeError.usage};try prop(kVTCompressionPropertyKey_Quality,NSNumber(value:Double(rate)/100))
      default:throw BridgeError.usage
      }
      if speed {try prop(kVTCompressionPropertyKey_PrioritizeEncodingSpeedOverQuality,kCFBooleanTrue)}
    } else {guard mode=="Profile" || a.count==8 else{throw BridgeError.usage}}
    try ck("prepare",VTCompressionSessionPrepareToEncodeFrames(session))
    var hw:CFTypeRef?;try ck("using hardware",VTSessionCopyProperty(session,key:kVTCompressionPropertyKey_UsingHardwareAcceleratedVideoEncoder,allocator:kCFAllocatorDefault,valueOut:&hw))
    guard (hw as? NSNumber)?.boolValue==true else{throw BridgeError.hardware}
    let writer=try AVAssetWriter(outputURL:dst,fileType:.mov)
    var inp:AVAssetWriterInput?
    var written=0;var read=0;var submitted=0
    func drain() throws {
      for sample in try sink.take() {
        guard written<ticks.count,CMSampleBufferGetPresentationTimeStamp(sample)==pts[written],
          CMSampleBufferGetDuration(sample)==dur[written],let f=sample.formatDescription else{throw BridgeError.timing}
        if inp==nil {
          let i=AVAssetWriterInput(mediaType:.video,outputSettings:nil,sourceFormatHint:f)
          i.expectsMediaDataInRealTime=false;i.mediaTimeScale=ticks[0].scale
          guard writer.canAdd(i) else{throw BridgeError.writer};writer.add(i)
          guard writer.startWriting() else{throw writer.error ?? BridgeError.writer};writer.startSession(atSourceTime:pts[0]);inp=i
        }
        guard let i=inp else{throw BridgeError.writer}
        let until=Date().addingTimeInterval(30)
        while !i.isReadyForMoreMediaData && writer.status == .writing && Date()<until {Thread.sleep(forTimeInterval:0.001)}
        guard i.isReadyForMoreMediaData,i.append(sample) else{throw writer.error ?? BridgeError.writer}
        written+=1
      }
    }
    while try autoreleasepool(invoking:{
      guard let sample=o.copyNextSampleBuffer() else{return false}
      guard read<inputTicks.count,sample.presentationTimeStamp==sourcePts[read],let im=CMSampleBufferGetImageBuffer(sample),
        CVPixelBufferGetPixelFormatType(im)==pixel,CVPixelBufferGetWidth(im)==Int(size.width),CVPixelBufferGetHeight(im)==Int(size.height) else{throw BridgeError.pixel}
      if submitted<ticks.count && ticks[submitted].sourceIndex==read {
        var image=im
        if let transfer {
          var scaled:CVPixelBuffer?
          let attrs=[kCVPixelBufferIOSurfacePropertiesKey as String:[:]] as CFDictionary
          try ck("scaled pixel create",CVPixelBufferCreate(kCFAllocatorDefault,width,height,pixel,attrs,&scaled))
          guard let scaled else{throw BridgeError.pixel}
          CVBufferPropagateAttachments(im,scaled)
          try ck("pixel scaling",VTPixelTransferSessionTransferImage(transfer,from:im,to:scaled))
          guard CVPixelBufferGetPixelFormatType(scaled)==pixel,CVPixelBufferGetWidth(scaled)==width,CVPixelBufferGetHeight(scaled)==height else{throw BridgeError.pixel}
          image=scaled
        }
        while submitted<ticks.count && ticks[submitted].sourceIndex==read {
          try ck("encode",VTCompressionSessionEncodeFrame(session,imageBuffer:image,presentationTimeStamp:pts[submitted],duration:dur[submitted],frameProperties:nil,sourceFrameRefcon:nil,infoFlagsOut:nil))
          submitted+=1
          if submitted%8==0 {try ck("flush bounded",VTCompressionSessionCompleteFrames(session,untilPresentationTimeStamp:pts[submitted-1]));try drain()
            print("frame=\(written)");print("out_time_us=\(Int64(CMTimeGetSeconds(CMTimeAdd(pts[submitted-1],dur[submitted-1]))*1_000_000))");fflush(stdout)
          }
        }
      }
      read+=1
      return true
    }) {}
    try ck("finish frames",VTCompressionSessionCompleteFrames(session,untilPresentationTimeStamp:.invalid));try drain()
    guard r.status == .completed,read==inputTicks.count,submitted==ticks.count,written==ticks.count,let i=inp else{throw BridgeError.incomplete}
    i.markAsFinished();writer.endSession(atSourceTime:CMTimeAdd(pts.last!,dur.last!))
    await writer.finishWriting()
    guard writer.status == .completed else{throw writer.error ?? BridgeError.writer}
    print("SYSTEM_VT_HARDWARE_PASS read=\(read) encoded=\(written) duration supplied by exact packet table")
  }
}
