# Working on Free Bird

This is both a production record and a guide to rebuilding the sequence. The immutable source for an exact re-export is the set of **11,023 saved drawings**. The reference footage is needed to trace new paths or to compare the artwork with the camera images. Editing the SVGs never patches an existing MP4.

## Find the right file

| Path under the project root | Purpose |
| --- | --- |
| `media/Free Bird - SVG/Frames/NNNNN.svg` | One complete, independently editable picture per presentation time |
| `media/Free Bird - SVG/Free Bird.svg` | Interactive offline viewer with the shapes of frame 02780 as its cover |
| `media/Free Bird - SVG/Playback.mp4` | 1920 × 804 H.264 playback proxy with the original stereo track |
| `media/Free Bird - SVG/Stereo.m4a`, `Surround.m4a` | AAC inputs used during final assembly |
| `media/Movies/` | 4K, 8K and 16K landscape masters and the 4K and 8K portrait films |
| `media/Proof/` | Offline SVG proof ZIP and the separate silent rebuild of the 4K master |
| `media/Web/` | Download-sized landscape editions for the site |
| `media/Comparisons/` | Labeled evidence with the original at left and the vector redraw at right |
| `media/Source/` | Local-only reference MP4. See the [edit history](render/reference/README.md) |
| `render/trace.cpp`, `render/tone.h` | Original vectorizer, comparison logic and calibrated color transform |
| `render/render_svg.cpp` and `render/draw.py` | Strict SVG reader and process coordinator for full-size renders |
| `checks/frame-index.csv` | One row per SVG with timing, layer counts, path measurements, refinement history and file hash |
| `checks/surfaces.csv` | Per-frame fingerprints of the uncompressed artwork at five sizes |
| `docs/` | Static web player and release URL catalog deployed from the main branch |
| `Watch Free Bird.html` | Optional offline player generated from the same interface with local paths |
| `Inspect SVG frames.html` | Offline inspector with six built-in examples and the hash of every drawing |
| `docs/proof/` | Inspector, sample data and an animated breakdown of the doorway layers |
| `checks/rebuild/` | Independent XML audit and a separate test of the 4K video track |
| `work/`, `build/` | Local scratch space, resumable production segments and executables |

The [offline viewer](media/Free%20Bird%20-%20SVG/Read%20Me.txt) uses local file references. Keep its folder intact. The camera master is outside that player. For the supplied reference, check the SHA-256 in `checks/reference.sha256`.

## Recreate the workspace

Python 3.11 or newer is sufficient for the standard library packaging and retrieval scripts. The renderer was built on an Apple silicon Mac using Clang, macOS Core Graphics and Swift. The media commands need FFmpeg and FFprobe with libx264, libx265 and VideoToolbox. The original review utilities use NumPy, Pillow, Playwright, Google Chrome and Apple's Helvetica Neue. Open the project root in a shell.

```sh
python3 scripts/restore.py player
bash render/build.sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-review.txt
```

Download all GitHub release files with `python3 scripts/restore.py all`. The 16K movie is a separate offline extra. The restore script checks its digest if present. When working from a public clone, omit `16k` from the movie verification commands unless you have installed the offline file. The rendering section below explains how to produce it from the same drawings. An existing Downloads copy already has its assets. Use `python3 scripts/restore.py --check all` to verify it without downloading. With an offline set of release assets, run `python3 scripts/restore.py --from-directory /path/to/assets all`. The release is versioned. Install the matching Git tree and manifest together.

## How the original drawings were generated

1. **Establish the clock.** The supplied reference has 11,023 video samples at 24,000/1,001 fps. Frame `i` starts at exactly `i × 1001` ticks on a 24,000 Hz clock. Index 0 is `00000.svg` and index 11022 is `11022.svg`. The end of the last picture is tick 11,034,023. Different AAC packet durations account for a few milliseconds of additional container duration.
2. **Isolate the active picture.** FFmpeg decodes the 3840 × 2160 PQ reference. Remove 276 rows above and below the image. Reduce the 3840 × 1608 picture to 1536 × 644 with area filtering and retain the 10-bit Y, Cb and Cr planes. One tracing cell corresponds to four units in each direction of the SVG viewBox.
3. **Calibrate the SDR interpretation.** The original calibration used the 28 exact sample numbers in `render/calibration/samples.py`. `stills.swift` asks AVFoundation for displays of those frames, verifies the returned times and saves reference stills. The fit uses 1152 × 482 active images. `fit.py` pairs local samples of those colors with source luma and chroma, fits robust local polynomial regressions, then interpolates the coefficients. The committed `TONE[1024][6][3]` table supplies an offset and coefficients for U, V, U², UV and V² for each input luma code. Upper values use the coefficients at code 640. The output is bounded before building the luma target. This transform is specific to the assembled clip.
4. **Stabilize quiet areas.** The tracer keeps the previous, present and following samples. At the ends it repeats the nearest frame. Luma differences `d` from the center contribute `0.275 × d × max(0, 1 − 0.001d²)` per neighbor. Chroma uses 0.28 and 0.006. Large differences stop contributing, reducing trails across fast movement. The color transform indexes the center luma, while the stabilized luma contributes fine and broad local contrast. The source is never used as a paint layer.
5. **Separate tone and color.** Chroma is smoothed and interpolated. The color transform produces RGB estimates and luminance. Differences between the strongest, middle and weakest channels become six color masks. The engine estimates the gray underpainting needed beneath them. Fine contrast is limited to ±28 and blended at 0.26. The broader contrast term is also bounded. The mapping `0.982 × value + 3` reserves headroom before thresholding. Adjacent shades and extra high-end levels preserve gradual highlights across the white doors.
6. **Trace boundaries.** A padded scalar field supplies each threshold. Marching squares finds crossings with linear interpolation. Diagonal ambiguities use the cell average. The code follows connected edge pairs until they form a closed ring, removes very small areas and recursively simplifies the two arcs between an initial point and its farthest point. Tone contours use tolerance 0.46 and minimum area 2.35 tracing cells squared. Tint contours use 0.96 and 32. Correction contours have tighter tolerances and smaller minimum areas.
7. **Write and paint the same paths.** The path builder rounds coordinates to quarters of a tracing cell. It uses straight segments for corners and quadratic Bézier segments for smoother stretches, placing curve endpoints at neighboring midpoints. Sharp turns and excessive perpendicular deviation keep corners from bowing. The same integer coordinates, RGB fills and thousandth-precision opacities are written to SVG and submitted to a Core Graphics context. The full drawing uses even-odd fill so closed interior rings create holes.
8. **Compare, correct, then emit.** Each worker checks its own drawing against that same frame before returning it. Workers can run concurrently. An ordered queue prevents rendering speed from changing the presentation order. The details below describe the correction decisions. The first 4K output was encoded from the painted surfaces while the SVG files were being saved. The published exports use a second drawing stage.

## How the export changed

The [original 4K comparison](checks/original-4k.json) records the earlier movie by its SHA-256. A comparison with a separately encoded 4K version exposed occasional bright lines along dark contours. Drawing the same SVG repeatedly reproduced the intermittent difference when several threads painted at once. The saved drawings were consistent. To remove that source of variation, the export reader now paints in separate worker processes. In the tracer, color, opacity and fill changes are serialized together for future runs. No new tracing is needed to export the saved artwork.

The [shadow comparison](media/Comparisons/Shadow%20Review.png) shows frames 00461, 02798 and 04504 from top to bottom. The left column uses the first 4K master in the top row and an early web encode below. The right column shows the replacement 4K master. Look at the pew backs, the dark lapel and the hairline. Both columns show renders of vector drawings.

`render/draw.py` assigns interleaved frame numbers to `build/svg_worker` processes. A worker reads just one drawing at a time, checks its title and syntax, sets the scale from the viewBox, fills the background, then paints each layer in file order. The worker writes rows of blue, green, red and an unused byte set to 255. It records SHA-256 values for the original SVG and for all four bytes of every active picture pixel. The parent reads one complete frame from each pipe in presentation order and sends those bytes directly to FFmpeg. The reader has no camera input. The AAC streams are copied when the container is assembled.

`python3 tests/rendering.py -v` checks the pixel order and digest with a two-color drawing, compares single-worker and four-worker output on actual frames, and tests the rejection of images, scripts and open contours. Restore the drawings first to include the real-frame test.

## Anatomy of a standalone frame

Each SVG is a single-line XML document. Its declared size is 3840 × 1608. The viewBox is `0 0 6144 2576`. `preserveAspectRatio="none"` maps the integer grid exactly to the intended active picture. Keep that mapping when opening the file in a vector editor. The title records the zero-based frame number. The base rectangle is `#07090e`.

| Layer ID | Meaning |
| --- | --- |
| `tone-NNN` | Nested opaque contours. The 20 thresholds including the base reference level are 9, 19, 31, 44, 58, 72, 87, 102, 117, 132, 147, 162, 177, 192, 206, 218, 228, 236, 244 and 250. Boundaries use the midpoint of adjacent levels. Up to 19 paths are present. |
| `tint-k-n` | Channel family `k` is red, green, blue, cyan, magenta or yellow in order from 0 to 5. Level `n` increases accumulated opacity. Each nested layer uses `(high − low) / (1 − low)`. A frame omits empty masks. |
| `refine-light` and `refine-shade` | First local correction for missing highlights and shade. The opacity is 0.095. A corresponding `-deep` layer uses 0.16 where discrepancies are larger. |
| `restore-light` and `restore-shade` | A second localized correction where the first comparison still missed enough contrast or tone. The optional `-deep` variants serve the same role as in the first pass. |
| `fine-light` and `fine-dark` | Final correction at residual magnitude greater than 33 with opacity 0.20, used on the most challenging drawings. |

`M` moves to an absolute start. Lowercase `l` adds relative straight segments. Lowercase `q` supplies a relative quadratic control point and endpoint. Repeated coordinate pairs can reuse the preceding command. `Z` closes each ring. A single filled path can group thousands of separate contours, so counting path elements does not measure the number of shapes. The native reader validates the title, dimensions, colors, path syntax and closure. It accepts no bitmap, image resource, script, filter or video layer inside a drawing.

Frame [02780](docs/assets/02780.svg) has 19 tone paths, 16 tint paths and four correction paths. Its 6,713 contours form the aisle, figures and windows. Frame 09100 has 19 tone paths, 18 tint paths and four corrections. Its 9,867 contours retain door scratches, wood joints and window detail. Frame 04742 includes all three correction passes. The camera feed in that shot has a fine screen pattern. On that frame the independent edge check matched 39,704 of 76,326 source samples. The screen pattern is visibly simplified. The [frame index](checks/frame-index.csv) gives the corresponding information for every drawing.

## The frame-by-frame feedback loop

The grid comparison averages four rendered samples around each grid center and measures absolute luma error on a 0–255 scale. It also records extra bright cells where the drawing exceeds 232 and the target is below 205. A separate contrast check looks two cells right and down. A combined target contrast of 32 or more counts as strong. A strong feature is missed at that location when the drawing retains under 48% of the target contrast.

Every frame receives a first correction from the difference between target and drawing, weighted 90% locally and 10% by a small neighborhood. Light and shade correction masks account for remaining headroom. The second pass runs if the extra-bright fraction exceeds 0.0045, missed contrast exceeds 0.097, or mean absolute luma error exceeds 5.1. The third runs if missed contrast remains above 0.305 or mean absolute error exceeds 8. The process has a three-pass cap. It does not promise photographic equality or manual inspection of every frame.

| Final pass reached | Drawings |
| --- | ---: |
| First | 10,596 |
| Second | 267 |
| Third | 160 |

The per-frame mean absolute luma error averaged 3.8545 before refinement and 3.6294 afterwards. Separately, `edges.cpp` remeasures the encoded 4K result using supported Sobel maxima. The nearest match must fall within a 3 × 3 neighborhood, agree in direction within about 33 degrees and preserve at least half the projected contrast. Source edge matches were 310,480,824 of 314,921,482 overall and 3,832,590 of 3,843,304 on frames 09004–09117. The original and rendered pictures deliberately differ in texture, grain and fine shading.

The [checks folder](media/Free%20Bird%20-%20SVG/Checks) includes each result and the metric definitions. Preview the labeled [comparison sheet](media/Comparisons/Free%20Bird%20-%20Frame%20Comparisons.jpg). Use the doorway video to inspect stability over 114 frames.

The [doorway still](media/Comparisons/09100%20-%20Doorway%20Review.png) compares a preliminary color test above with a fresh render of drawing 09100 below. The camera image is on the left in each row. The fine diagonal rails, upright panel joints and worn paint were reviewed together. `scripts/doorway.py` measures 60,959 pixels on both doors and below the window at the original comparison size. These measurements use the camera half of the supplied JPEG as the baseline. Run `python3 scripts/doorway.py /path/to/s24.jpg --all` with the matching JPEG and the installed films to reproduce the [paint measurements](checks/doorway.json). This check describes selected highlights in a single picture. The whole-film check uses the supplied MP4.

## Re-exporting saved SVGs

Run the build once. Each command below uses the saved standalone drawings. The offline viewer, its proxy and the reference MP4 are never used as source pictures in these exports.

```sh
bash scripts/reproduce.sh redraw
python3 scripts/render.py 8K
python3 scripts/render.py 16K --output work/initial-16k.mp4
python3 scripts/refine_16k.py work/initial-16k.mp4 work/final-16k.mp4
python3 scripts/portrait.py 4K
python3 scripts/portrait.py 8K
bash scripts/web-4k.sh
bash scripts/web-8k.sh
```

Run large jobs sequentially to limit memory use. Keep enough space for the output and a second copy in segments. The redraw command writes the full 4K master to a fresh directory under `work`. The high-resolution commands refuse to replace existing finished files. A separate run can write elsewhere with `--run review --output work/review.mp4`. The released 4K master uses H.264 High, CRF 13, veryfast, six encode threads and a 72-frame keyframe limit. Encoder builds, threading, antialiasing, container metadata and re-tracing near a correction threshold can change file bytes.

* **8K and 16K masters** use the dedicated SVG reader with a direct scale of 2 or 4. The painted regions are 7680 × 3216 and 15360 × 6432. The output adds 552 or 1,104 black rows above and below. The encodes use libx265, CRF 14, 10-bit 4:2:0, BT.709 limited range, `hvc1`, closed GOPs, and the faster or superfast preset respectively. Ten-bit storage does not turn the SDR artwork back into HDR.
* **Chunking** divides the input at every 480 drawings. The final group contains 463. Each group has a drawing audit, a video packet/timestamp check and a SHA-256 completion stamp. Concatenation uses explicit durations followed by a stream-copy mux of the surround and stereo files and `render/chapters.ffmeta`. A completed run can resume verified segments after an interruption.
* **4K web download** uses two x264 passes, both painted from the saved drawings. The first pass analyzes motion and complexity at 35 Mb/s. The second targets 36.4 Mb/s, with extra capacity for frames 04543 through 04815. The screen pattern in that passage lost detail in an earlier test. The extra capacity raised the lowest frame similarity to the 4K master from 0.9585 to 0.9723 on the SSIM scale. Adding sound preserved the encoded video packets and H.264 decoder configuration byte for byte.
* **8K web download** starts with a full render of the 7680 × 3216 drawing area at a 34.5 Mb/s HEVC target. A comparison with the higher-bitrate master showed visible block patterns in several shots. A second encode gives those passages more bits. The [section record](checks/web/8k-sections.json) gives the exact rates, ranges and hashes.
* **Web playback** uses MP4 files with the stereo track first and the six-channel track second. Both landscape downloads put the MP4 index at the front for quick startup. BT.709 primaries, transfer and matrix are set during encoding and in the MP4 container.
* **Portrait** draws at the target width and uses the nearest aligned picture heights of 904 and 1,808 pixels. A single rasterization of `render/portrait-matte.svg` supplies the quiet top and bottom bands. The composition is centered without panning or cropping. Encoding is H.264 for 4K and Main 10 HEVC for 8K.
* **The live player** calculates the frame number from the playback clock and requests a five-digit SVG filename. Motion comes from advancing those complete drawings at the original timestamps. There is no interpolation or vector morphing. The smooth mode uses a downsample of the rendered 4K movie for consistent playback. `bash scripts/reproduce.sh player` rebuilds the cover and script from `render/player.template`. `bash scripts/reproduce.sh preview` rebuilds the proxy.

### Preserving detail in the 8K download

After the full encode, [the refinement script](scripts/refine_web8.py) redraws 648 pictures from the same SVGs. The five inclusive ranges are 00000–00143, 00144–00215, 02592–02735, 04536–04751 and 08784–08855. The [drawing audit](checks/web/8k-detail.csv) records the vector and raw BGRA hashes of each extra draw. Compare them with the 8K column in [the full table](checks/surfaces.csv). A mismatch stops the assembly.

Each replacement begins at an independently decodable HEVC picture, called an IDR. The encoder receives a temporary 72-frame lead-in to let its bitrate control settle. For sections starting at 02592 and 08784 the first four drawings repeat 18 times. For the other three sections the first drawing repeats 72 times. The script removes those 72 frames at the next IDR and compares every retained packet with its position in the longer file. It checks the decoder configuration, sample count and 1,001-tick frame spacing before joining the sections.

The other 10,375 pictures come straight from the initial 8K web encode. The final mux adds both AAC tracks and the four chapter markers. The script checks all 11,023 compressed picture hashes in presentation order. The final timeline contains no lead-ins, crossfades or interpolated frames. Run `bash scripts/web-8k.sh` for the entire process. Its working files stay in `work/web-8k/`. Use an empty work directory for a new revision.

### Checking local detail in the 16K master

The first 16K encode had a dark patch on the right wall in frame `05497`. The same drawing was clean when rendered directly from the SVG. An independently encoded version of that picture also came out clean. A whole-frame average could hide smaller patches, so we checked local differences throughout the film.

[The comparison script](scripts/compare_detail.py) removes the bars, area-averages both decoded movies onto the 1536 × 644 tracing grid and takes the absolute difference of the 8-bit limited-range luma samples. Its `b4` and `b8` columns give the largest block averages in each frame. The blocks are aligned at the upper left. The 8 × 8 grid leaves out the last four rows, which the 4 × 4 grid covers. The coordinates mark the top left of the worst 4 × 4 block.

[The selection script](scripts/detail_16k.py) flags a frame if any of these conditions hold.

* A 4 × 4 average exceeds 13 or an 8 × 8 average exceeds 8.
* A sample differs by at least 38 or more than ten samples differ by over 32.
* The camera comparison finds over 150 more unsupported edge samples at 16K than at 8K, or the largest unsupported group spans at least 20 more tracing cells.

These are project-specific review thresholds. Compare [the initial local measurements](checks/detail16/before.csv) and [the initial edge measurements](checks/detail16/initial-camera.csv) with [the final measurements](checks/detail16/after.csv) and [the final edge measurements](checks/camera/16k.csv). The [selection record](checks/detail16/sections.json) gives the reasons for each flag. The first number in a range is included and the second is excluded.

The 16K review uses the original full decode for the 10,467 pictures whose payloads, timing, flags and dependencies stayed the same. For the other 556, the local grid measurements come from the freshly decoded independent pictures. The assembly verified every sample in the resulting MP4 against the selected bytes. We then decoded all 13 corrected passages directly from the final file, including one adjacent frame on each side, for the camera and motion checks. We also decoded the final audio in full. These are combined measurements. The commands below can repeat the comparison in a single pass.

The 16K command in `render.py` paints an initial movie. The refinement command uses the published ranges. Each edit starts at a clean decode boundary. The unchanged stream resumes at the next independent picture. The two test groups beginning at 03312 and 05496 were kept in full. For each replacement frame the renderer opens the SVG again and checks the [raw pixel hash](checks/detail16/drawings.csv) against [the complete inventory](checks/surfaces.csv). The encoder keeps the same HEVC configuration and makes every replacement an independent picture, so it needs no prediction from other frames. The assembly checks the bytes, flags and timing of all selected samples after the final mux.

With the 4K master restored, the following commands repeat the local measurements in a fresh work directory. The middle command uses the original camera measurements stored with the project. A new trace or a different initial encode may need new measurements and different ranges. Use `--initial-camera` and `--eight-camera` with matching CSVs in that case. On macOS, the optional `--hardware` flag accelerates 4K and 8K decoding. The 16K decode runs in software.

```sh
python3 scripts/compare_detail.py work/detail-8k.csv --size 8 --hardware
python3 scripts/compare_detail.py work/initial.csv --movie work/initial-16k.mp4 --hardware
python3 scripts/detail_16k.py work/initial-16k.mp4 work/initial.csv work/selected.json
python3 scripts/compare_detail.py work/final.csv --movie work/final-16k.mp4 --hardware
```

To use a new selection, supply `--ranges work/selected.json` and an unused `--work` directory to the refinement command. The released 16K movie stays in `media/Movies/`. Run `python3 tests/sections.py -v` to exercise the threshold comparisons, block coordinates, decoding order and independent frame checks on controlled inputs.

## Retracing the reference

Set `REFERENCE` to the matching assembled HDR file if it is outside `media/Source/`. The following tasks each create a fresh output directory under `work`. They leave the released drawings intact.

```sh
bash scripts/reproduce.sh calibrate
bash scripts/reproduce.sh trace 24
bash scripts/reproduce.sh trace
bash scripts/reproduce.sh review
bash scripts/reproduce.sh comparisons
```

Calibration produces a candidate `tone.h`. The shipped table stays active unless you deliberately replace it and rebuild. The shortened trace repeats the last frame for look-ahead, so its final drawing can differ from the same frame in the full sequence. A fresh trace may also move fine correction boundaries slightly. On a short rerun, the base tone and tint layers matched while some residual correction paths differed. Restore the manifest-verified originals when exact files matter. The full trace writes the SVGs, 4K movie, preview and per-frame measurements. Review and comparison commands use the installed release drawings and movie, so use those to repeat the published measurements.

## Verification and editing

```sh
python3 scripts/restore.py --check player 4k
bash scripts/proof.sh
python3 scripts/verify.py --hardware 4k preview 8k 16k web-4k web-8k 4k-portrait 8k-portrait
```

To repeat the per-export reference comparisons, set `REFERENCE` to the assembled camera movie or put that file in `media/Source/`, then add `--camera` to the verification command. This requires the native `edges` program from `render/build.sh`. The checker verifies the reference SHA-256 before decoding either stream. It reads the two pictures at the same frame index and masks off the outer bands. For each timestamp it compares oriented gradients on a 1536 × 644 grid. It also compares luminance, correlation, extra highlights and change since the preceding frame on a 384 × 160 grid. The outputs are under [checks/camera](checks/camera). Each profile includes a separate summary of frames 09004 through 09117 and of the specific drawing 09100.

`proof.sh` redraws all the SVGs and compares the result with the decoded 4K movie at 3840 × 2160. The independent reader checks every file and path, including endpoint coincidence. It recorded 997,179,172 straight segments and 972,469,493 quadratic curves. The release comparison measured a pooled PSNR of 51.752 dB, with the lowest frame at 44.69 dB. The arithmetic mean of individual frame scores is 52.448 dB. These statistics compare a new rendering of the vectors with the compressed 4K video. They are distinct from the visual comparison with the original camera reference.

`verify.py` verifies the entire presentation timestamp list, codec, color, chapter boundaries and both SHA-256 audio payloads. `scripts/sound.py` checks the AAC decoder configuration and binds the data in each audio packet to its precise presentation and decode times. Run `python3 scripts/sound.py` to check the two loose tracks, or add `--reference "path/to/movie.mp4"` to regenerate [the sound record](checks/sound.json) from the verified camera file. The movie check decodes every picture and sound stream. Its per-frame cross-resolution comparison uses the active image at 384 × 160, omitting the matte areas. It checks luma error, correlation, highlight excursions, cuts and repeats. The 16K decode runs in software. See [the results](checks/movies).

To check native playback support on a Mac, run the following after building the review tools and restoring the movies.

```sh
build/check_apple --sample media/Movies/*.mp4 media/Web/*.mp4 \
  "media/Free Bird - SVG/Playback.mp4" "media/Proof/4K - Rebuilt from SVG without audio.mp4"
```

This uses AVFoundation to open each file and request full-size images at seven exact timestamps, including the first frame, the doorway and the last frame. It reports the number of audio tracks. Successful seeks confirm that the decoder can open the files. Playback speed at 16K still depends on hardware.

### Inspecting the drawings without movie playback

The [inspector](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/) uses SVG elements in the browser. Its content policy blocks image and media sources, frames, plugins and outbound data requests. The offline edition also inlines its scripts, styles and six examples as text. It verifies each file's SHA-256 before inserting its shapes. The JavaScript toggles path visibility, fills and the viewBox. The original bytes remain available for download. The separate SVG player in `media/Free Bird - SVG` can play the preview MP4. That viewer is outside the proof.

Run `python3 scripts/inspector.py` after restoring the drawings to regenerate the online samples and the standalone page. With a plain checkout, `python3 scripts/inspector.py --from-catalog` uses the committed examples. The [layer animation](docs/proof/09100-layers.svg) is a separate illustration of frame 09100. Its generator, `python3 scripts/layer_demo.py`, copies the original path attributes and adds SVG timing elements that change visibility and opacity. Its timeline demonstrates the stacking order over 18 seconds. The actual film advances to another complete drawing after approximately 41.7 ms.

To test, run `python3 tests/inspector.py`, then `python3 tests/inspector.py --engine webkit` and `python3 tests/layers.py`. The inspector tests turn off networking for file URLs, hide and recolor paths, export a drawing, compare its bytes, and try an invalid replacement. The layer test checks the actual path attributes, visible counts and first and last images in both engines.

The [rebuild guide](checks/rebuild/README.md) includes independent XML parsing, the silent 4K encode and the direct comparison of H.264 samples. This comparison checks the current higher-bitrate 4K master. The web editions, the earlier 4K experiment and the higher resolutions use separate encodes.

The [motion example](docs/proof/doorway-motion.svg) plays 24 consecutive drawings at quarter speed. The generator `python3 scripts/sequence_demo.py` copies the rectangle and filled paths from 09088 through 09111, prefixes IDs to keep them unique and makes one group visible at a time. Its 4.004-second loop represents 1.001 seconds in the film. Run `python3 tests/sequence.py` to compare all 24 visible frames and the loop boundary with the standalone drawings in Chrome and WebKit.

### Rendering every drawing in Chrome

Use `python3 tests/browser_art.py` with Chrome, FFmpeg and the packages in `requirements-review.txt`. Use `--library` to verify an installed folder that contains `media/`. The run recorded in [chrome.json](checks/rebuild/chrome.json) used the Downloads copy of the drawings and movie. A short run with `--limit 70` exercises the transition between 64-file batches. Results go in `work/browser-art`. A full run needs about 3.2 GB of temporary space for RGB block averages.

The page accepts the SVGs through a file input. It reads each file once, verifies its SHA-256 against the frame index and passes those same bytes to the browser’s built-in SVG decoder. The test provides no video to the page. It clears the canvas, draws the file at its intrinsic size of 3840 × 1608, checks every alpha value and hashes the full RGBA canvas. The browser is offline throughout. After Chrome closes, FFmpeg decodes the 4K master, removes the margins and converts the limited-range BT.709 picture to RGB. The [table](checks/rebuild/chrome.csv) records mean absolute and squared error, 99th-percentile error and peak error on a 480 × 201 grid of 8 × 8 block averages. Edge antialiasing, color conversion and the H.264 encode affect the comparison. The recorded pixel hashes describe this particular version of Chrome.

### Checking copies of the movies in a browser

Run `python3 scripts/movie_check.py --from-catalog` to build `Check the movies.html` from the committed verification data. The [online version](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/check/) runs the same code. It reads local files in sections with no network requests. File size selects a possible edition. Each section must then pass its own SHA-256 check, covering the entire file. For the 4K master and the silent rebuild, every compressed picture must also match its recorded hash. If you select both files together the page reads and compares the picture bytes directly at their respective offsets. No decoding or movie playback is involved.

Run `python3 scripts/restore.py 4k silent` to obtain this pair. The smaller web encodes, both portrait editions, HD preview and HEVC masters have separate file checks. To regenerate the index with all release files restored, run `python3 scripts/movie_check.py --silent "media/Proof/4K - Rebuilt from SVG without audio.mp4"`. The builder reads each complete file, checks its digest and obtains picture offsets from FFprobe. Run `python3 tests/movies.py --controls --all --silent "media/Proof/4K - Rebuilt from SVG without audio.mp4"` with Playwright and Chrome installed. The controls flip one byte in a copy of the doorway picture and one in the container to test detection.

For a shareable proof package, restore the drawings, create both standalone pages with `scripts/inspector.py` and `scripts/movie_check.py --from-catalog`, then run `python3 scripts/proof_zip.py "Free Bird - SVG Proof.zip"`. This produces six standalone examples, the two SVG demonstrations, the inspector, the movie checker, the full frame tables, the comparison code and the XML checker. The archive contains no MP4s. Verify it with the same command plus `--check`.

### Checking repeated renders

[The repeatability record](checks/surfaces.json) covers the active artwork before compression and before adding any margins. There are four draws at 4K landscape, from the master, the independent comparison and both web passes. The 8K master and web film also provide independent draws. The 16K and portrait films each use a second read that sends the pixels to a null device and keeps the hashes. This avoids storing terabytes of raw pictures.

`python3 scripts/surfaces.py check` checks the published inventory against the drawing manifest. To repaint from the restored artwork and compare with the recorded pixels, run `python3 scripts/surfaces.py redraw --compare 4k`. The other profiles are `8k`, `16k`, `4k-portrait` and `8k-portrait`. Each run resumes from 480-frame batches in `work/proof-extra`. Use a fresh cache after changing the software. Exact antialiasing can vary across Core Graphics versions.

To regenerate the production table, finish the landscape, web and portrait jobs, run `bash scripts/proof.sh` and then `python3 scripts/surfaces.py redraw 16k 4k-portrait 8k-portrait`. Finally use `python3 scripts/surfaces.py record work/redraw.XXXXXXXX/drawings.csv` with the actual 4K redraw directory. This command checks the identity of every source file and raw frame across each size's passes before it writes the combined table.

For the 16K verification, a second pair of workers started at frame 08640 while the first pair worked through earlier batches. The optional command is `python3 scripts/surfaces.py redraw --workers 2 --start-at 8640 16k`. It produces the same per-frame evidence. A full run checks previously finished batches before reusing them. One process with the default settings also covers all 11,023 drawings.

Two more runs compare the landscape downloads with the higher-bitrate movies at native size. Use `python3 scripts/compare_web.py --hardware 4k` and `python3 scripts/compare_web.py --hardware 8k` after the movie checks. For each timestamp, FFmpeg measures PSNR and structural similarity on the decoded luma and chroma planes at 3840 × 1608 or 7680 × 3216. The [per-frame scores](checks/web) exclude the black margins. These numbers measure differences between encodes of the same art. The separate camera checks measure the relation to the original scene.

For an edit, save the original frame elsewhere first. Keep the filename, title and viewBox. For compatibility with the native reader, retain the precise XML subset used by the tracer. A general-purpose SVG editor may add transforms, expand paths or change attribute order. The offline browser viewer can still show a standard SVG that the strict export reader rejects. Never silently discard unsupported elements. Use a new cache name with `--edited`, for example `python3 scripts/render.py 8K --edited --run door-v2 --output work/door-v2.mp4`. An edit creates a new revision. Keep its checks separate.

## Website and release

The numbered delivery folder has its own copy of `Watch Free Bird.html`. Download and extract the folders together before opening the page locally. `01 - Movies` supplies the masters, `02 - Editable SVGs and audio` supplies the HD preview and `03 - Proof` supplies both checking tools. To reproduce that page after a complete restore, run `python3 scripts/offline.py` then `python3 scripts/folder_player.py`. The latter embeds the player stylesheet and the SVG cover, matte and site icon in the page. All video paths stay relative to the numbered folders.

`docs/index.html`, `docs/screen.css` and `docs/player.js` implement the single-purpose player. `scripts/site.py` writes the media catalog from the release manifests. Playback requests the chosen pre-rendered MP4 directly. The site does not render thousands of paths in real time. It keeps a frame number while the source changes. The web clock uses the displayed media timestamp where the browser provides it. A supported native audio-track selector can switch to 5.1. Other browsers play their default track.

The Downloads package has a separate, generated entry point. Run `python3 scripts/offline.py` after restoring the masters. This writes `Watch Free Bird.html` at the project root, puts the same player code inside the page for file-based browser access and uses relative paths to the movies. It needs the `docs` and `media` folders. Its **Files** dialog opens the local movies. The 16K file is listed for desktop use. It is excluded from normal in-browser quality switching. The file order for 5.1 and stereo reverses between the full-size landscape masters and the web editions.

```sh
python3 tests/serve.py
```

The local check uses two loopback origins to exercise ranged media requests and attachment headers. In a second shell, use `python3 tests/player.py --full` to run isolated Chrome tests. For WebKit install the compatible Playwright engine and use `python3 tests/player.py --engine webkit --full`. Check loading, chapter seeking, frame stepping, full screen, orientation changes and the actual downloads on production.

Use `python3 tests/serve.py --attachment` to simulate a generic binary attachment, then run `python3 tests/fallback.py` to simulate unavailable media and a retry. The `--url` option in `tests/player.py` accepts an absolute file URL for the offline page. That test disables networking. For the live deployment, use `python3 tests/playthrough.py --url SITE_URL` and `python3 tests/downloads.py --url SITE_URL`. The download check transfers all four MP4s, verifies their full SHA-256 values and removes its temporary copies. Its `--quick` option tests download initiation only.

Large assets live on the matching GitHub release. `scripts/package.py` verifies the source of each frame ZIP, splits the larger masters into sequential parts when needed and writes the JSON manifests. Its `--upload` flag sends missing assets to a draft and compares GitHub's SHA-256 with the local hash. `python3 scripts/report.py` builds the verification record and download checksums once all assets have been packaged.

Run `python3 tests/deployed.py` to check each player URL, file size, hash, resolution and codec against the release manifests and the verified movies. Add `--url SITE_URL` to compare the live page, scripts, styles and SVG assets with the local files. Run `python3 scripts/check_release.py --public` from the release commit while it is the tip of main to check the tag, SHA-256 receipts and leading and trailing HTTP byte ranges.

For a new release, use a new version and fresh manifests, and update the restoration script and website URLs together. Keep secrets, absolute machine paths, unmodified reference footage, caches and partial encodes out of the public tree. Vercel serves only `docs`.
