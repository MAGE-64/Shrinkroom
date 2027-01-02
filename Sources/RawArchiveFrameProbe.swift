import Foundation
import AVFoundation
import CoreMedia
import CoreVideo
// Bounded deterministic QA export; Sony mode seeks exact PTS instead of re-decoding a whole clip.
struct SeekTick: Decodable {let index:Int;let pts:Int64;let duration:Int64;let scale:Int32}
@main struct RawArchiveFrameProbe {
 static func main() async {
  do {
   let a=CommandLine.arguments;guard (a.count==4 || (a.count==5 || a.count==6) && a[4]=="full") else{exit(2)}
   let src=URL(fileURLWithPath:a[1]);let dst=URL(fileURLWithPath:a[2]);let ids=a[3].split(separator:",").compactMap{Int($0)}
   guard !ids.isEmpty,ids.count<=5,ids==Array(Set(ids)).sorted(),ids.first!>=0,src.resolvingSymlinksInPath().path==src.path,!FileManager.default.fileExists(atPath:dst.path) else{exit(2)}
   let asset=AVURLAsset(url:src);guard let track=try await asset.loadTracks(withMediaType:.video).first,let fmt=try await track.load(.formatDescriptions).first else{exit(3)}
   let size=CMVideoFormatDescriptionGetDimensions(fmt);let w=Int(size.width),h=Int(size.height);guard w>0,h>0,w%2==0,w*h<=40_000_000 else{exit(3)}
   let p=a.count>=5 ? kCVPixelFormatType_422YpCbCr10BiPlanarFullRange : kCVPixelFormatType_422YpCbCr10BiPlanarVideoRange
   let fd=open(dst.path,O_WRONLY|O_CREAT|O_EXCL,0o600);guard fd>=0 else{exit(3)}
   let file=FileHandle(fileDescriptor:fd,closeOnDealloc:true);defer{try? file.close()}
   var found=[Int]();let expected=Set(ids)
   func writeFrame(_ sample:CMSampleBuffer,_ frame:Int) throws {
     guard let im=sample.imageBuffer,CVPixelBufferGetPixelFormatType(im)==p,CVPixelBufferGetWidth(im)==w,CVPixelBufferGetHeight(im)==h else{exit(3)}
     CVPixelBufferLockBaseAddress(im,.readOnly)
     defer {CVPixelBufferUnlockBaseAddress(im,.readOnly)}
     guard CVPixelBufferGetPlaneCount(im)==2,let ybase=CVPixelBufferGetBaseAddressOfPlane(im,0),let uvbase=CVPixelBufferGetBaseAddressOfPlane(im,1) else{exit(4)}
     let ystride=CVPixelBufferGetBytesPerRowOfPlane(im,0),uvstride=CVPixelBufferGetBytesPerRowOfPlane(im,1)
     var y=[UInt16](repeating:0,count:w*h),u=[UInt16](repeating:0,count:w*h/2),v=[UInt16](repeating:0,count:w*h/2)
     for row in 0..<h {
      let yy=ybase.advanced(by:row*ystride).assumingMemoryBound(to:UInt16.self),uv=uvbase.advanced(by:row*uvstride).assumingMemoryBound(to:UInt16.self)
      for col in 0..<w {y[row*w+col]=UInt16(littleEndian:yy[col])>>6}
      for col in 0..<(w/2) {u[row*w/2+col]=UInt16(littleEndian:uv[col*2])>>6;v[row*w/2+col]=UInt16(littleEndian:uv[col*2+1])>>6}
     }
     for plane in [y,u,v] {try plane.withUnsafeBytes{try file.write(contentsOf:Data($0))}}
     found.append(frame)
     if a.count>=5 {print("QA_PTS \(frame) \(sample.presentationTimeStamp.value) \(sample.presentationTimeStamp.timescale)")}
   }
   func configured(_ range:CMTimeRange?) throws -> (AVAssetReader,AVAssetReaderTrackOutput) {
     let reader=try AVAssetReader(asset:asset)
     if let range {reader.timeRange=range}
     let out=AVAssetReaderTrackOutput(track:track,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:p])
     out.alwaysCopiesSampleData=false
     guard reader.canAdd(out) else{exit(3)};reader.add(out)
     guard reader.startReading() else{exit(3)}
     return (reader,out)
   }
   if a.count==6 {
     let spec=try JSONDecoder().decode([SeekTick].self,from:Data(contentsOf:URL(fileURLWithPath:a[5])))
     guard spec.map({$0.index})==ids,spec.allSatisfy({$0.scale>0 && $0.duration>0}) else{exit(2)}
     for tick in spec {
       let wanted=CMTime(value:tick.pts,timescale:tick.scale)
       let range=CMTimeRange(start:wanted,duration:CMTime(value:tick.duration,timescale:tick.scale))
       let (reader,out)=try configured(range)
       var matched=false;var count=0
       while let sample=out.copyNextSampleBuffer() {
         count+=1;guard count<=8 else{reader.cancelReading();exit(4)}
         let actual=sample.presentationTimeStamp
         if actual==wanted {try writeFrame(sample,tick.index);matched=true;break}
         if CMTimeCompare(actual,wanted)>0 {break}
       }
       reader.cancelReading()
       guard matched else{print("QA exact seek failed index=\(tick.index)");exit(4)}
     }
     print("QA_EXACT_SEEK_PASS")
   } else {
     let (reader,out)=try configured(nil)
     var frame=0
     while let sample=out.copyNextSampleBuffer() {
       guard let im=sample.imageBuffer,CVPixelBufferGetPixelFormatType(im)==p,CVPixelBufferGetWidth(im)==w,CVPixelBufferGetHeight(im)==h else{exit(3)}
       if expected.contains(frame) {try writeFrame(sample,frame)}
       frame+=1
       if frame>ids.last! {break}
     }
     reader.cancelReading()
   }
   try file.synchronize();guard found==ids else{exit(4)}
   print("RAW_QA_FRAME_PASS \(w)x\(h) \(found)")
  }catch{print("RAW_QA_HOLD \(error)");exit(1)}
 }
}
