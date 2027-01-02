import Foundation
@main struct TestSourceCodecPolicy { static func main() {
  for policy in ["preserve","hevc","h264"] {
    precondition(SourceCodecPolicy.target("h264","yuv422p10le",policy)=="hevc")
    precondition(SourceCodecPolicy.conflict("h264","yuv422p10le",policy,"")==((policy=="h264") ? "H264_CONFLICT":nil))
    for pix in ["yuv420p","yuv420p10le","yuv422p","yuv444p10le",""] {precondition(SourceCodecPolicy.target("h264",pix,policy)==(policy=="preserve" ? "h264" : policy));precondition(SourceCodecPolicy.conflict("h264",pix,policy,"")==nil)}
    precondition(SourceCodecPolicy.target("hevc","yuv422p10le",policy)==(policy=="preserve" ? "hevc" : policy))
  }
  precondition(SourceCodecPolicy.conflict("h264","yuv422p10le","preserve","yuv420p10le")=="PIXEL_CONFLICT")
  precondition(SourceCodecPolicy.conflict("h264","yuv422p10le","hevc","yuv422p10le")==nil)
  for policy in ["preserve","hevc","h264"] {
    precondition(SourceCodecPolicy.target("hevc","yuv422p10le",policy,sonyNative:true)=="hevc")
    precondition(SourceCodecPolicy.conflict("hevc","yuv422p10le",policy,"",sonyNative:true)==((policy=="h264") ? "H264_CONFLICT":nil))
  }
  precondition(SourceCodecPolicy.conflict("hevc","yuv422p10le","preserve","yuv420p10le",sonyNative:true)=="PIXEL_CONFLICT")
  print("PASS Swift exact codec policy parity")
}}
