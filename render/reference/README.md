# Where the reference came from

This folder preserves the edit decisions used to prepare the **camera reference**. This step happened before drawing. None of these files supply pictures to the SVG reader or the player.

The assembled HDR reference was 1,778,416,112 bytes. Its SHA-256 is `0ad8b210955da9e748a0f7ab1a20eac80baab79961fc0a4b640fe92b80788083`. It is retained locally in `media/Source`. The public release includes the drawings, the rendered editions and both AAC tracks. The camera master and the separate raw downloads are excluded.

## Edit history

The original source logs identify four pieces. These links identify the uploads used at the time. Their availability and quality options can change.

| Purpose | Upload | Material used |
| --- | --- | --- |
| Opening, music and first part of the aftermath | [Sanjee Yogeswaran](https://www.youtube.com/watch?v=ogfC61Swy44) | 2160p HDR picture, stereo and 5.1 audio |
| Remainder of the interior | [Pafnuc](https://www.youtube.com/watch?v=dcSUNvYzdLQ) | HD picture and stereo |
| Short transition at the door | [Mathews Berchmans](https://www.youtube.com/watch?v=zjqUX-UBpLw) | SD picture and stereo |
| Exterior | [KING'S ACTION](https://www.youtube.com/watch?v=Y12BCyI4mBo) | HD picture and stereo |

`video.sh` takes the first 7,963 pictures of the main source, then blends the next 24 with 24 matching frames from the interior source. The remaining room material extends to frame 08765. A 17-frame door bridge follows. The exterior uses a five-frame decimation cycle to restore the target cadence. `lut.py` builds the color lookup used to bring SDR inserts into the HDR edit.

`polish.sh` adjusts the door insert, discards a duplicate and matches the border areas using the incoming shot. It writes a replacement group of 96 frames. `finish.sh` and `cuts.ffconcat` document that replacement at 365.615250 seconds. `muxpolished.sh` combines the resulting video, sound and chapter markers.

`audio.py` keeps the original AAC packets for the main portion, then builds a time-aligned closing mix from stereo sources with short crossfades, level adjustments and a 450 ms fade at the end. The edit switches to newly encoded audio at about 332.8 seconds. The stereo inserts feed the front left and right channels of the six-channel track. The 5.1 label describes the channel layout of the complete file. Surround information varies with the source. Both AAC streams in the assembled reference were subsequently copied into the high-resolution SVG renders.

## Scope of these files

These are archived production scripts. They expect the original editing directory layout, intermediate media and a fresh scratch directory. Some steps overwrite intermediate filenames. Do not run them in a folder containing material you want to keep. The reproducible workflows in [the build guide](../../agents.md) start from the saved SVGs or the assembled reference. They do not require reconstructing the earlier edit.
