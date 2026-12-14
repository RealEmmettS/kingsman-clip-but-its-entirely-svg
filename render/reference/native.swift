import Foundation
import AVFoundation
import AppKit
@main struct AssetCheck {
 static func main() async throws {
  let movie = AVURLAsset(url:URL(fileURLWithPath: CommandLine.arguments[1]))
  let (playable,duration) = try await movie.load(.isPlayable,.duration)
  let videos = try await movie.loadTracks(withMediaType:.video)
  let audios = try await movie.loadTracks(withMediaType:.audio)
  print("Apple playback",playable,"length",duration.seconds,"video",videos.count,"audio",audios.count)
  guard playable,videos.count==1,audios.count==2 else {exit(5)}
  let v = videos[0]
  let (size,rate) = try await v.load(.naturalSize,.nominalFrameRate)
  print("Video",size,rate)
  let generator=AVAssetImageGenerator(asset: movie)
  generator.maximumSize = CGSize(width:560,height:315)
  generator.requestedTimeToleranceBefore = .zero
  generator.requestedTimeToleranceAfter = .zero
  for frame in [0,65,2550,4000,7765,7962,7985,7990,8080,8765,8766,8775,8782,8783,9100,10800,11022] {
    let (image, actual)=try await generator.image(at:CMTime(value:Int64(frame*1001+100),timescale:24000))
    let j = NSBitmapImageRep(cgImage:image)
    let data=j.representation(using:.jpeg,properties:[.compressionFactor:0.92])!
    try data.write(to:URL(fileURLWithPath:"qa-\(frame).jpg"))
    print(frame,actual.seconds)
  }
 }
}
