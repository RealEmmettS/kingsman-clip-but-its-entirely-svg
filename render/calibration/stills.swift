import Foundation
import AVFoundation
import AppKit
@main struct Stills {
 static func main() async throws {
  let movie=AVURLAsset(url:URL(fileURLWithPath: CommandLine.arguments[1]))
  let generator=AVAssetImageGenerator(asset:movie)
  generator.maximumSize = CGSize(width: CGFloat(Double(CommandLine.arguments[3])!),height:2160)
  generator.requestedTimeToleranceBefore = .zero
  generator.requestedTimeToleranceAfter = .zero
  let root=CommandLine.arguments[2]
  for arg in CommandLine.arguments[4...] {
    let frame=Int(arg)!
    let (image,actual)=try await generator.image(at: CMTime(value:Int64(frame*1001+50),timescale:24000))
    guard abs(actual.seconds-Double(frame)*1001.0/24000.0)<0.001 else {exit(4)}
    try autoreleasepool{
     let pic=NSBitmapImageRep(cgImage:image)
     let bytes=pic.representation(using:.jpeg,properties:[.compressionFactor:0.96])!
     try bytes.write(to:URL(fileURLWithPath:"\(root)/\(frame).jpg"))
    }
  }
 }
}
