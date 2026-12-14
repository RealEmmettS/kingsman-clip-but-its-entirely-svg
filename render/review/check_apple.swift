import Foundation
import AVFoundation
import CoreGraphics

// This is a native Mac compatibility test. Continuous decoding and exact
// frame counts are checked separately with scripts/verify.py.
@main struct Check {
    enum Failure: Error {
        case unreadableVideo
        case wrongTimestamp(Int)
        case wrongSize(Int)
    }

    static func main() async {
        let options = CommandLine.arguments.dropFirst()
        let positions = options.contains("--sample") ? [0, 461, 2780, 4617, 6916, 9100, 11022] : [0]
        var failed = false
        for file in options where file != "--sample" {
            do {
                let asset = AVURLAsset(url: URL(fileURLWithPath: file))
                let playable = try await asset.load(.isPlayable)
                let tracks = try await asset.loadTracks(withMediaType: .video)
                let audio = try await asset.loadTracks(withMediaType: .audio)
                guard playable, let track = tracks.first else { throw Failure.unreadableVideo }
                let size = try await track.load(.naturalSize)
                let generator = AVAssetImageGenerator(asset: asset)
                generator.requestedTimeToleranceBefore = .zero
                generator.requestedTimeToleranceAfter = .zero
                for frame in positions {
                    let pts = CMTime(value: Int64(frame * 1001), timescale: 24000)
                    let (image, actual) = try await generator.image(at: pts)
                    guard CMTimeCompare(pts, actual) == 0 else { throw Failure.wrongTimestamp(frame) }
                    guard image.width == Int(size.width), image.height == Int(size.height) else {
                        throw Failure.wrongSize(frame)
                    }
                    print(file, "playable", playable, "audio", audio.count, "frame", frame,
                          "decoded", image.width, image.height, actual.seconds)
                }
            } catch {
                failed = true
                print(file, "decode failure", error)
            }
        }
        if failed { exit(1) }
    }
}
