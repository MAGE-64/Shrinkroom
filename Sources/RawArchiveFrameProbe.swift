import Foundation
import AVFoundation
import CoreMedia
import CoreVideo
// Bounded deterministic QA export only: five selected decoded 10-bit 4:2:2 frames.
@main struct RawArchiveFrameProbe {
 static func main() async {
  do {
   let a=CommandLine.arguments;guard a.count==4 else{exit(2)}
   let src=URL(fileURLWithPath:a[1]);let dst=URL(fileURLWithPath:a[2]);let ids=a[3].split(separator:",").compactMap{Int($0)}
   guard !ids.isEmpty,ids.count<=5,ids==Array(Set(ids)).sorted(),ids.first!>=0,src.resolvingSymlinksInPath().path==src.path,!FileManager.default.fileExists(atPath:dst.path) else{exit(2)}
   let asset=AVURLAsset(url:src);guard let track=try await asset.loadTracks(withMediaType:.video).first,let fmt=try await track.load(.formatDescriptions).first else{exit(3)}
   let size=CMVideoFormatDescriptionGetDimensions(fmt);let w=Int(size.width),h=Int(size.height);guard w>0,h>0,w%2==0,w*h<=40_000_000 else{exit(3)}
   let reader=try AVAssetReader(asset:asset);let p=kCVPixelFormatType_422YpCbCr10BiPlanarVideoRange;let out=AVAssetReaderTrackOutput(track:track,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:p]);out.alwaysCopiesSampleData=false;guard reader.canAdd(out) else{exit(3)};reader.add(out);guard reader.startReading() else{exit(3)}
   let fd=open(dst.path,O_WRONLY|O_CREAT|O_EXCL,0o600);guard fd>=0 else{exit(3)};let file=FileHandle(fileDescriptor:fd,closeOnDealloc:true);defer{try? file.close()}
   var frame=0,found=[Int]();let expected=Set(ids)
   while let sample=out.copyNextSampleBuffer() {
    guard let im=sample.imageBuffer,CVPixelBufferGetPixelFormatType(im)==p,CVPixelBufferGetWidth(im)==w,CVPixelBufferGetHeight(im)==h else{exit(3)}
    if expected.contains(frame) {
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
    }
    frame+=1
    if frame>ids.last! {break}
   }
   reader.cancelReading();try file.synchronize();guard found==ids else{exit(4)}
   print("RAW_QA_FRAME_PASS \(w)x\(h) \(found)")
  }catch{print("RAW_QA_HOLD \(error)");exit(1)}
 }
}
