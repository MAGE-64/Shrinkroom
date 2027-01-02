import Foundation
import AVFoundation
import VideoToolbox
import CoreMedia
import CoreVideo

// Prototype: video-only system decode→hardware-only VT encode.
// No implicit format/rate/geometry conversion. Caller provides qualified exact timing table.
enum BridgeError:Error {case usage,source,track,pixel,timing,status(String,OSStatus),reader,writer,hardware,incomplete}
struct Tick:Decodable {let pts:Int64;let duration:Int64;let scale:Int32;let sourceIndex:Int?}
struct CompressedTick:Decodable {let pts:Int64;let dts:Int64;let duration:Int64;let scale:Int32}
struct Plan:Decodable {let inputs:[Tick];let outputs:[Tick];let width:Int?;let height:Int?;let compressed:[CompressedTick]?}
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
struct DecodedFrame {
    let image:CVPixelBuffer
    let pts:CMTime
    let duration:CMTime
}
final class DecodeSink {
    private let lock=NSLock()
    private var frames:[DecodedFrame]=[]
    private var failed:OSStatus=0
    func output(_ status:OSStatus,_ flags:VTDecodeInfoFlags,_ image:CVImageBuffer?,_ pts:CMTime,_ duration:CMTime) {
        lock.lock();defer{lock.unlock()}
        guard status==noErr, !flags.contains(.frameDropped), let image else {failed=status != noErr ? status : -1;return}
        if frames.count>=24 {failed = -1;return}
        frames.append(DecodedFrame(image:image,pts:pts,duration:duration))
    }
    func take() throws->[DecodedFrame] {
        lock.lock();defer{lock.unlock()}
        guard failed==noErr else{throw BridgeError.status("decode callback",failed)}
        let out=frames;frames=[];return out
    }
}
let decodeCallback:VTDecompressionOutputCallback={ref,_,status,flags,image,pts,duration in
    guard let ref else{return}
    Unmanaged<DecodeSink>.fromOpaque(ref).takeUnretainedValue().output(status,flags,image,pts,duration)
}
func ck(_ label:String,_ result:OSStatus) throws {if result != noErr {throw BridgeError.status(label,result)}}
@main struct SystemVideoEncode {
  static func main() async {
    do {try await run()}
    catch {FileHandle.standardError.write(Data("SYSTEM_VIDEO_HOLD: \(error)\n".utf8));exit(2)}
  }
  static func run() async throws {
    let a=CommandLine.arguments
    guard (a.count==8 || a.count==10 || a.count==11),let index=Int(a[2]),index>=0,let rate=Int(a[5]),rate>0 else{throw BridgeError.usage}
    let mode=a.count>=10 ? a[8]:"ABR";let speed=a.count>=10 && a[9]=="1"
    let strict=a.count==11
    guard !strict || (["strict-hevc","strict-avc"].contains(a[10]) && a[3]=="p210full" && a[4]=="hevc") else{throw BridgeError.usage}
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
    let inputTicks:[Tick],ticks:[Tick],targetWidth:Int?,targetHeight:Int?,compressedTicks:[CompressedTick]?
    if let plan=try? JSONDecoder().decode(Plan.self,from:planData) {
      inputTicks=plan.inputs;ticks=plan.outputs;targetWidth=plan.width;targetHeight=plan.height;compressedTicks=plan.compressed
    } else {
      let old=try JSONDecoder().decode([Tick].self,from:planData)
      inputTicks=old;ticks=old.enumerated().map{Tick(pts:$0.element.pts,duration:$0.element.duration,scale:$0.element.scale,sourceIndex:$0.offset)};targetWidth=nil;targetHeight=nil;compressedTicks=nil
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
    guard !strict || (fmt.mediaSubType.rawValue==(a[10]=="strict-avc" ? kCMVideoCodecType_H264 : kCMVideoCodecType_HEVC) && !scaling && ticks.count==inputTicks.count) else{throw BridgeError.track}
    let r=try AVAssetReader(asset:asset);let o=AVAssetReaderTrackOutput(track:tracks[index],outputSettings:strict ? nil : [kCVPixelBufferPixelFormatTypeKey as String:pixel])
    o.alwaysCopiesSampleData=false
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
          CMSampleBufferGetDuration(sample)==dur[written],let f=sample.formatDescription else{print("ENCODER_TIMING_MISMATCH written=\(written) expected=\(written<pts.count ? pts[written] : .invalid) actual=\(CMSampleBufferGetPresentationTimeStamp(sample))");throw BridgeError.timing}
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
    func consume(_ im:CVPixelBuffer,_ time:CMTime) throws {
      guard read<inputTicks.count,time==sourcePts[read],CVPixelBufferGetPixelFormatType(im)==pixel,
        CVPixelBufferGetWidth(im)==Int(size.width),CVPixelBufferGetHeight(im)==Int(size.height) else{throw BridgeError.pixel}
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
    }
    if strict {
      let decoded=DecodeSink()
      var callback=VTDecompressionOutputCallbackRecord(decompressionOutputCallback:decodeCallback,decompressionOutputRefCon:Unmanaged.passUnretained(decoded).toOpaque())
      let decoderSpec=[kVTVideoDecoderSpecification_EnableHardwareAcceleratedVideoDecoder as String:true,kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder as String:true] as CFDictionary
      let attrs=[kCVPixelBufferPixelFormatTypeKey as String:pixel,kCVPixelBufferWidthKey as String:Int(size.width),kCVPixelBufferHeightKey as String:Int(size.height)] as CFDictionary
      var ds:VTDecompressionSession?
      try ck("create hardware decoder",VTDecompressionSessionCreate(allocator:kCFAllocatorDefault,formatDescription:fmt,decoderSpecification:decoderSpec,imageBufferAttributes:attrs,outputCallback:&callback,decompressionSessionOut:&ds))
      guard let decoder=ds else{throw BridgeError.hardware}
      defer{VTDecompressionSessionInvalidate(decoder)}
      func hardwareDecoder() throws {
        var value:CFTypeRef?
        try ck("actual hardware decoder",VTSessionCopyProperty(decoder,key:kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,allocator:kCFAllocatorDefault,valueOut:&value))
        guard (value as? NSNumber)?.boolValue==true else{throw BridgeError.hardware}
      }
      // Require the active hardware property both before and after actual decoding.
      try hardwareDecoder()
      let scale=inputTicks[0].scale
      guard inputTicks.allSatisfy({$0.scale==scale}) else{throw BridgeError.timing}
      let expected=Dictionary(uniqueKeysWithValues:inputTicks.enumerated().map{($0.element.pts,$0.offset)})
      var pending:[Int:DecodedFrame]=[:],seen=Set<Int>(),compressedSeen=Set<Int>()
      var compressedCount=0;var readerTimeShift:CMTime?
      guard let compressedTicks,compressedTicks.count==inputTicks.count,compressedTicks.allSatisfy({$0.scale==scale && $0.duration>0}) else{throw BridgeError.timing}
      func exactIndex(_ time:CMTime) throws->Int {
        guard time.isValid,time.isNumeric else{throw BridgeError.timing}
        let canonical=CMTimeConvertScale(time,timescale:scale,method:.default)
        guard canonical==time,let ii=expected[canonical.value] else{print("DECODER_PTS_MISMATCH value=\(time) canonical=\(canonical)");throw BridgeError.timing}
        return ii
      }
      func drainDecoder() throws {
        for frame in try decoded.take() {
          let i=try exactIndex(frame.pts)
          guard seen.insert(i).inserted, i>=read, CVPixelBufferGetPixelFormatType(frame.image)==pixel,
              CVPixelBufferGetWidth(frame.image)==Int(size.width),CVPixelBufferGetHeight(frame.image)==Int(size.height) else{throw BridgeError.pixel}
          if frame.duration.isValid && frame.duration.isNumeric && frame.duration.value>0 {
            guard frame.duration==CMTime(value:inputTicks[i].duration,timescale:inputTicks[i].scale) else{print("DECODER_DURATION_MISMATCH index=\(i) duration=\(frame.duration) expected=\(inputTicks[i].duration)/\(inputTicks[i].scale)");throw BridgeError.timing}
          }
          pending[i]=frame
          guard pending.count<=24 else{throw BridgeError.incomplete}
        }
        while let frame=pending.removeValue(forKey:read) {try consume(frame.image,frame.pts)}
      }
      while try autoreleasepool(invoking:{
        guard let sample=o.copyNextSampleBuffer() else{return false}
        if sample.numSamples==0 && CMSampleBufferGetTotalSampleSize(sample)==0{return true}
        guard sample.numSamples==1,CMSampleBufferGetDataBuffer(sample) != nil,CMSampleBufferDataIsReady(sample),
          let sd=sample.formatDescription,CMFormatDescriptionEqual(fmt,otherFormatDescription:sd) else{throw BridgeError.reader}
        guard compressedCount<compressedTicks.count else{throw BridgeError.timing}
        let ct=compressedTicks[compressedCount]
        let expectedPTS=CMTime(value:ct.pts,timescale:ct.scale),expectedDTS=CMTime(value:ct.dts,timescale:ct.scale)
        // AVAssetReader's compressed-track timing can use an edit-list offset
        // (measured +2 frames here), while VT callback returns media timeline PTS.
        // Require one exact constant offset in BOTH PTS/DTS across all packets.
        let shift=CMTimeSubtract(sample.presentationTimeStamp,expectedPTS)
        guard shift.isValid,shift.isNumeric,CMTimeSubtract(sample.decodeTimeStamp,expectedDTS)==shift else{throw BridgeError.timing}
        if let prior=readerTimeShift {guard prior==shift else{throw BridgeError.timing}}
        else {readerTimeShift=shift;print("SYSTEM_COMPRESSED_READER_TIME_SHIFT value=\(shift.value) scale=\(shift.timescale)")}
        let i=try exactIndex(expectedPTS)
        guard compressedSeen.insert(i).inserted else{print("DUPLICATE_COMPRESSED_PTS index=\(i)");throw BridgeError.timing}
        // Compressed sample decode order may be different from the presentation order.
        let sampleDur=sample.duration
        if sampleDur.isValid && sampleDur.isNumeric && sampleDur.value>0 {
          guard sampleDur==CMTime(value:inputTicks[i].duration,timescale:inputTicks[i].scale) else{print("COMPRESSED_DURATION_MISMATCH index=\(i) duration=\(sampleDur) expected=\(inputTicks[i].duration)/\(inputTicks[i].scale)");throw BridgeError.timing}
        }
        var flags=VTDecodeInfoFlags()
        try ck("hardware decode",VTDecompressionSessionDecodeFrame(decoder,sampleBuffer:sample,flags:[],frameRefcon:nil,infoFlagsOut:&flags))
        guard !flags.contains(.frameDropped) else{throw BridgeError.incomplete}
        compressedCount+=1
        try drainDecoder()
        guard compressedCount-read<=24 else{throw BridgeError.incomplete}
        return true
      }) {}
      guard r.status == .completed else{throw r.error ?? BridgeError.reader}
      try ck("decoder finish delayed",VTDecompressionSessionFinishDelayedFrames(decoder))
      try ck("decoder wait",VTDecompressionSessionWaitForAsynchronousFrames(decoder))
      try drainDecoder()
      try hardwareDecoder()
      guard compressedCount==inputTicks.count,compressedSeen.count==inputTicks.count,seen.count==inputTicks.count,read==inputTicks.count,pending.isEmpty else{throw BridgeError.incomplete}
      print("SYSTEM_VT_HARDWARE_DECODE_PASS compressed=\(compressedCount) decoded=\(read) no_fallback=true")
    } else {
      while try autoreleasepool(invoking:{
        guard let sample=o.copyNextSampleBuffer() else{return false}
        guard let im=CMSampleBufferGetImageBuffer(sample) else{throw BridgeError.pixel}
        try consume(im,sample.presentationTimeStamp)
        return true
      }) {}
    }
    try ck("finish frames",VTCompressionSessionCompleteFrames(session,untilPresentationTimeStamp:.invalid));try drain()
    guard r.status == .completed,read==inputTicks.count,submitted==ticks.count,written==ticks.count,let i=inp else{throw BridgeError.incomplete}
    i.markAsFinished();writer.endSession(atSourceTime:CMTimeAdd(pts.last!,dur.last!))
    await writer.finishWriting()
    guard writer.status == .completed else{throw writer.error ?? BridgeError.writer}
    print("SYSTEM_VT_HARDWARE_PASS read=\(read) encoded=\(written) duration supplied by exact packet table")
  }
}
