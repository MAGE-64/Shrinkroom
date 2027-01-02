import Foundation
// Mirrors source_codec_policy.py; only exact ordinary AVC 10-bit 4:2:2 is exceptional.
enum SourceCodecPolicy {
  static let requiredPixel = "yuv422p10le"
  static func requiresHEVC(_ codec: String, _ pixel: String) -> Bool { codec == "h264" && pixel == requiredPixel }
  static func target(_ codec: String, _ pixel: String, _ policy: String, sonyNative: Bool = false) -> String {
    guard ["h264","hevc"].contains(codec) else { return "" }
    if requiresHEVC(codec,pixel) || (sonyNative && codec=="hevc" && pixel==requiredPixel) { return "hevc" }
    return ["h264","hevc"].contains(policy) ? policy : codec
  }
  static func conflict(_ codec: String, _ pixel: String, _ policy: String, _ outputPixel: String, sonyNative: Bool = false) -> String? {
    guard requiresHEVC(codec,pixel) || (sonyNative && codec=="hevc" && pixel==requiredPixel) else { return nil }
    if policy == "h264" { return "H264_CONFLICT" }
    if !outputPixel.isEmpty && outputPixel != requiredPixel { return "PIXEL_CONFLICT" }
    return nil
  }
}
