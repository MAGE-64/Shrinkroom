import Foundation
import AVFoundation
import CoreVideo
import CoreMedia
import AudioToolbox

enum ProbeFailure: Error { case usage, source, track, reader, pixel, sample, timing, audio, truncated }
func fourcc(_ n: UInt32) -> String {
    String(bytes:[UInt8(n >> 24),UInt8((n >> 16) & 255),UInt8((n >> 8) & 255),UInt8(n & 255)],encoding:.ascii) ?? String(n)
}
func t(_ v: CMTime) -> [String:Any] { ["value":v.value,"scale":v.timescale,"valid":v.isValid && v.isNumeric] }
func json(_ d: [String:Any]) throws {
    let data=try JSONSerialization.data(withJSONObject:d,options:[.sortedKeys])
    FileHandle.standardOutput.write(data); FileHandle.standardOutput.write(Data([10]))
}
@main struct SystemDecodeProbe {
  static func main() async {
    do { try await run() }
    catch { FileHandle.standardError.write(Data("SYSTEM_DECODE_HOLD: \(error)\n".utf8)); exit(2) }
  }
  static func run() async throws {
    let a=CommandLine.arguments
    guard a.count==5,["video","audio"].contains(a[2]),let index=Int(a[3]),index>=0 else{throw ProbeFailure.usage}
    let url=URL(fileURLWithPath:a[1])
    guard url.isFileURL,url.standardizedFileURL.path==url.path,url.resolvingSymlinksInPath().path==url.path,
          try url.resourceValues(forKeys:[.isRegularFileKey,.volumeIsLocalKey]).isRegularFile==true,
          try url.resourceValues(forKeys:[.volumeIsLocalKey]).volumeIsLocal==true else{throw ProbeFailure.source}
    let asset=AVURLAsset(url:url)
    let video=a[2]=="video"
    let tracks=try await asset.loadTracks(withMediaType:video ? .video:.audio)
    guard tracks.indices.contains(index) else{throw ProbeFailure.track}
    let track=tracks[index]
    let desc=try await track.load(.formatDescriptions)
    guard let format=desc.first else{throw ProbeFailure.track}
    let requested:OSType?=["nv12":kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,"p010":kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange,"p210":kCVPixelFormatType_422YpCbCr10BiPlanarVideoRange,"nv12full":kCVPixelFormatType_420YpCbCr8BiPlanarFullRange,"p010full":kCVPixelFormatType_420YpCbCr10BiPlanarFullRange,"p210full":kCVPixelFormatType_422YpCbCr10BiPlanarFullRange][a[4]]
    if video && requested==nil {throw ProbeFailure.pixel}
    let r=try AVAssetReader(asset:asset)
    let settings:[String:Any]=video ? [kCVPixelBufferPixelFormatTypeKey as String:requested!] : [AVFormatIDKey:kAudioFormatLinearPCM,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false,AVLinearPCMIsBigEndianKey:false,AVLinearPCMIsNonInterleaved:false]
    let out=AVAssetReaderTrackOutput(track:track,outputSettings:settings)
    out.alwaysCopiesSampleData=false
    guard r.canAdd(out) else{throw ProbeFailure.reader}; r.add(out)
    guard r.startReading() else{throw r.error ?? ProbeFailure.reader}
    defer{ if r.status == .reading {r.cancelReading()} }
    var frames=0
    var samples:Int64=0
    var last=CMTime.invalid
    let expectedSize=video ? CMVideoFormatDescriptionGetDimensions(format):CMVideoDimensions(width:0,height:0)
    while try autoreleasepool(invoking:{
      guard let s=out.copyNextSampleBuffer() else{return false}
      let pts=s.presentationTimeStamp,dur=s.duration
      guard pts.isValid,pts.isNumeric,(!last.isValid || CMTimeCompare(pts,last)>=0) else{throw ProbeFailure.timing}
      last=pts
      if video {
        guard let buffer=CMSampleBufferGetImageBuffer(s),CVPixelBufferGetPixelFormatType(buffer)==requested!,
              CVPixelBufferGetWidth(buffer)==Int(expectedSize.width),CVPixelBufferGetHeight(buffer)==Int(expectedSize.height) else{throw ProbeFailure.pixel}
        var row:[String:Any]=["kind":"video","index":frames,"pts":t(pts),"duration":t(dur),"width":CVPixelBufferGetWidth(buffer),"height":CVPixelBufferGetHeight(buffer),"pixel":fourcc(CVPixelBufferGetPixelFormatType(buffer))]
        for (name,key) in [("primaries",kCVImageBufferColorPrimariesKey),("transfer",kCVImageBufferTransferFunctionKey),("matrix",kCVImageBufferYCbCrMatrixKey)] {
          if let v=CVBufferCopyAttachment(buffer,key,nil) {row[name]="\(v)"}
        }
        try json(row)
      } else {
        guard let d=s.formatDescription,let q=CMAudioFormatDescriptionGetStreamBasicDescription(d),
              q.pointee.mFormatID==kAudioFormatLinearPCM else{throw ProbeFailure.audio}
        try json(["kind":"audio","index":frames,"pts":t(pts),"duration":t(dur),"samples":s.numSamples,"channels":q.pointee.mChannelsPerFrame,"sampleRate":q.pointee.mSampleRate])
        samples += Int64(s.numSamples)
      }
      frames+=1;return true
    }) {}
    guard r.status == .completed,frames>0 else {throw r.error ?? ProbeFailure.truncated}
    try json(["kind":"summary","systemAPI":"AVFoundation","trackSubtype":fourcc(format.mediaSubType.rawValue),"video":video,"buffers":frames,"audioSamples":samples])
  }
}
