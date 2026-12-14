# Can the 4K movie be rebuilt from the SVGs alone?

**Yes.** A fresh encode produced exactly the same 11,023 compressed pictures, in the same order and with the same timing, as the current 4K master. The test compared every byte in the video samples. Both movies carry the same H.264 configuration. The isolated rebuild is silent, so the two MP4 files as a whole have different hashes.

## Compare your own copies

Open [Check the movies](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/check/) or the matching HTML file in the [offline proof package](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Free-Bird-SVG-Proof.zip). Select the **4K landscape master** and **silent rebuild** together. In a project checkout, get the pair with `python3 scripts/restore.py 4k silent`. They appear in `media/Movies` and `media/Proof`. The browser compares the two sets of pictures directly at the offsets in the release index. With either file alone, it checks each picture against the independent render’s hash. All supported files also undergo a separate check that includes sound and container bytes. The smaller web files have different encodes.

## Try a drawing

Open the [inspector](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/) or the standalone `Inspect SVG frames.html`. Choose **Outlines**, then **Hide paths**. A single dark rectangle remains. Drag the slider to add each path back. Open the drawing in a text editor to see its path commands. For an example without any JavaScript, open the [layer animation](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/09100-layers.svg) in a browser.

| Drawing | Start in seconds | Paths | Closed contours |
| --- | ---: | ---: | ---: |
| 09099.svg | 379.504125 | 41 | 9,815 |
| 09100.svg | 379.545833 | 41 | 9,867 |
| 09101.svg | 379.587542 | 41 | 9,845 |

These are consecutive frames. [Watch the motion sample](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/doorway-motion.svg) for a quarter-speed loop of 24 such drawings. A single SVG path can contain thousands of separately closed shapes. The doorway frame has 83,042 line segments and 80,323 quadratic Bézier segments. The 41 paths stack from dark to light, add color and correct local errors.

## What was checked

1. **Inspect all the source drawings.** A [Python XML parser](../../scripts/audit_svg.py) read every file in the installed Frames folder. It accepted a root SVG, a title, a solid background rectangle and filled paths. It rejected other elements, references, external resources, event handlers and markup outside that subset. The [audit](xml.json) counted 435,257 paths and 124,291,774 pairs of move and close commands. All 11,023 content hashes differed even when the changing title was excluded. [The table](xml.csv) records the full-file and artwork-only hashes separately.
2. **Make a silent film.** The [rebuild script](../../scripts/rebuild_video.py) copied exactly the 11,023 drawing files to a fresh working directory. It checked their hashes and compiled the [drawing reader](../../render/render_svg.cpp) again. The reader accepts a narrow SVG grammar, checks that each contour ends at its starting coordinate, and paints solid fills with macOS Core Graphics. The [coordinator](../../render/draw.py) puts drawings in order. The encoder had a single input, a pipe of raw BGRA pictures. It received no audio, masks, images or reference video.
3. **Restrict access.** The macOS sandbox blocked network access and reads of movie and still-image files during drawing and encoding. It also blocked reading the user's home directory outside the isolated workspace. A control process could read the doorway SVG. Attempts to read dummy MP4 data and the external project README failed. The [receipt](recipe.json) includes the profile, encoder arguments, checksums and control results. All uncompressed picture hashes in [drawings.csv](drawings.csv) matched the original 4K surfaces.
4. **Open the two movies only for comparison.** [The comparator](../../scripts/compare_packets.py) asks FFprobe for H.264 sample positions and sizes. It reads the encoded bytes at each file's own offset and compares them directly. It also checks presentation time, decode time, duration, flags and decoder configuration. [The packet table](packets.csv) is ordered by presentation frame. The decode order can differ because H.264 may store a future reference picture before an earlier picture.

## Will an ordinary browser draw the same picture?

The [Chrome test](../../tests/browser_art.py) gives a separate SVG implementation all 11,023 standalone files. It loads a local page with networking disabled. That page checks each SVG against the frame index, sends its exact bytes to Chrome’s SVG decoder and paints it at its original 3840 × 1608 size. Every canvas is cleared before drawing. The test checks opacity and hashes the full RGBA pixels before calculating any averages.

Only after the browser closes does FFmpeg read the 4K MP4. The test compares average RGB values for each 8 × 8 block of the active picture. The [summary](chrome.json) and [frame table](chrome.csv) measure visual agreement across the two renderers and video compression. Block averages can hide smaller differences. The silent rebuild above uses the original renderer and compares exact encoded bytes.

## Results

| Test | Result |
| --- | ---: |
| Distinct drawings, excluding titles | 11,023 |
| Unrecognized XML elements | 0 |
| Bitmap or video elements | 0 |
| Equal uncompressed 4K pictures | 11,023 / 11,023 |
| Identical H.264 picture payloads | 11,023 / 11,023 |
| Matching times and flags | 11,023 / 11,023 |
| Bytes compared in the H.264 payloads | 2,666,060,151 |

The [comparison record](result.json) has both container hashes and both video hashes. The SHA-256 below covers the concatenated compressed picture payloads in decode order.

```text
4fffcc7ad27737e33d330885e5e34bfcf48f20bacd75d62559a0c16847413767
```

The specific 4K MP4 tested has this SHA-256.

```text
760836b30f00b3179f38c770e37e4b9102461768e9401f0426e200e66ca8cb94
```

This answers a narrow question about the finished picture. The original film guided the automated tracing, and the original sound is in the released MP4. The MP4 is a compressed raster video. The source SVGs remain editable. The separate `Free Bird.svg` player can load a preview movie for smooth playback. The comparisons show camera material on the left. Neither the preview nor the comparisons are drawing inputs. The website's smaller download, the earlier 4K test, the portrait exports and the HEVC editions are separate encodes. See [the complete verification record](../README.md) for their checks.

## Repeat the tests

From a checkout of the matching release, use Python 3.11 or newer. The first command restores the artwork with its hashes. The XML audit needs only Python's standard library and a folder containing the SVGs.

```sh
python3 scripts/restore.py frames
python3 scripts/audit_svg.py "media/Free Bird - SVG/Frames" --index checks/frame-index.csv
python3 scripts/check_rebuild.py
python3 tests/evidence.py
```

The last two commands check the published records against one another and exercise rejection of modified inputs. They do not perform a new video encode.

To rebuild the video, use macOS with the command line developer tools, Core Graphics, `sandbox-exec`, FFmpeg with libx264 and FFprobe. Keep the project in your home directory. Use the same tool versions for exact video bytes. The run used **ffmpeg version 9.1**. Differences in encoder or rasterizer versions can affect reproducibility.

```sh
python3 scripts/rebuild_video.py --workers 2
```

The first printed line is a new working directory. You can run the rebuild before downloading any MP4. For the following command, substitute the actual path to the silent result.

```sh
python3 scripts/restore.py 4k
python3 scripts/compare_packets.py \
  "media/Movies/Kingsman - Free Bird - Rotoscope 4K.mp4" \
  "work/only-svg.EXAMPLE/silent.mp4" \
  --table work/my-pictures.csv --summary work/my-result.json
```

For a separate visual comparison, `bash scripts/proof.sh` compares a fresh rasterization with the decoded 4K video before and after compression. That measurement allows compression differences. The exact encoded-byte test above compares two encodes made with the same settings.
