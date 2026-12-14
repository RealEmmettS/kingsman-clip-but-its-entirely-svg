# Free Bird · Kingsman in SVG

[Watch the film](https://kingsman-clip-but-its-entirely-svg.vercel.app/) · [Inspect the SVGs](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/) · [Download the release](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/tag/v1.0.0) · [How the drawings were made](agents.md)

![Frame 02780, Harry in the aisle](docs/assets/02780.svg)

An automated, frame-by-frame rotoscope of the church sequence in *Kingsman: The Secret Service*, from the Kentucky establishing shot through the exterior ending. The film runs **7 minutes 39.75 seconds** at **24,000/1,001 frames per second**. Each of the **11,023 frames** has its own editable SVG.

## Watch or save a copy

**Already have the Downloads folder?** Open `Watch Free Bird.html` for the offline player. It reads the full-size files in `media/Movies`. Keep the folder together. For a standalone copy, take any of the MP4s in that folder.

The player starts in 4K. Click the picture or press Space to play. Change orientation at the top, or select playback quality next to the full-screen control. Open **Download** to choose a file independently of playback. These links save complete MP4s.

| Edition | Landscape | Portrait |
| --- | --- | --- |
| 4K · H.264 | [3840 × 2160](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Free-Bird-Web-4K.mp4) | [2160 × 3840](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Free-Bird-4K-Portrait.mp4) |
| 8K · HEVC Main 10 | [7680 × 4320](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Free-Bird-Web-8K.mp4) | [4320 × 7680](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Free-Bird-8K-Portrait.mp4) |

The portrait files keep the full width on a dark [SVG background](render/portrait-matte.svg). No action is cropped off at the sides. All four editions include the original stereo and 5.1 AAC streams from the supplied MP4. In the [closing footage](render/reference/README.md), the six-channel track carries the stereo inserts on the front left and right. The web files put stereo first. Playback of 8K HEVC depends on your browser and hardware. The landscape player offers an HD fallback with the same stereo soundtrack.

The higher-bitrate **4K and 8K landscape masters** are available in `media/Movies` after restoration. The 16K movie is an offline extra in the delivery folder. GitHub includes its renderer and checksums. For close viewing, try the 8K master first. The 16K file draws the same paths directly onto a 15360 × 8640 canvas. It preserves the curves at higher magnification, but there is no extra camera detail. Real-time decoding at 16K can be demanding. The [technical guide](agents.md#checking-local-detail-in-the-16k-master) explains how we detected and corrected compression artifacts in that version.

## Is every frame vector artwork?

Yes. The pictures are traced from live-action reference material. The 11,023 frame files contain a title, one background rectangle and filled paths. There is no photographic base layer, video texture, external image reference or embedded bitmap in those drawings. This is a computer-assisted rotoscope with selective visual review.

**Try removing the paths.** Click **11,023 drawings** beneath the film, open the [drawing inspector](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/) or double-click `Inspect SVG frames.html` in Downloads. Choose **Outlines**, then **Hide paths**. The only thing left is a solid rectangle. Drag the slider back up to add light, color and edge corrections. To see the same process without JavaScript, open the [18-second SVG layer demonstration](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/09100-layers.svg).

[Watch 24 consecutive drawings in one SVG](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/doorway-motion.svg). This 29 MB example plays one second of the scene at quarter speed. It has no scripts, images or video.

An [independent XML reader](scripts/audit_svg.py) checked every file in Downloads against the frame index. All 11,023 drawings had distinct content even when their frame titles were excluded. The [evidence folder](checks/rebuild) shows how to repeat that test and compare a fresh, silent render against the video track in the 4K master.

For a second visual check, [Chrome opened every SVG offline](checks/rebuild/chrome.json) at full drawing size. After the browser closed, a separate decoder read the 4K movie and compared its colors with the drawings [frame by frame](checks/rebuild/chrome.csv).

**Check the actual movie.** The [offline proof ZIP](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Free-Bird-SVG-Proof.zip) contains no video or audio. It includes the drawings, two SVG demonstrations and a local checker. Open [Check the movies](https://kingsman-clip-but-its-entirely-svg.vercel.app/proof/check/) and select the 4K landscape master and the silent 4K rebuild together. The page compares every byte of all 11,023 H.264 pictures on your device. With just the master, it checks the same pictures against the silent rebuild's recorded hashes. The file check also covers the other editions, each with its own encoding.

The [first 4K export](checks/original-4k.json) painted the same geometry as it wrote the drawing files. In repeat tests, simultaneous fills occasionally left bright outlines in dark areas. For this release, separate worker processes open the saved SVGs and draw one frame at a time at the output size. Every size was painted at least twice and the [uncompressed picture hashes](checks/surfaces.csv) were compared frame by frame. The MP4s store compressed pixels. Open the `.svg` files to edit vectors.

The offline player and the side-by-side examples serve different purposes. `Free Bird.svg` is a scripted viewer that can display the live drawings or play a pre-rendered preview. The explicitly labeled comparisons include camera footage on the left. The [camera reference](render/reference/README.md) uses several sources with different capture quality, including lower-resolution closing shots. The output is BT.709 SDR. Finer rasterization preserves smooth curves, while detail that was simplified during tracing stays simplified.

## Restore the project

The Git tree contains the renderer, tracing code, player, website, checks, documentation and a sample frame. The matching GitHub release holds the large files. A normal clone plus this script restores them in place. Use Python 3.11 or later. The download tool needs only the standard library.

```sh
git clone https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg.git
cd kingsman-clip-but-its-entirely-svg
python3 scripts/restore.py player
```

| What to restore | Command from the project root |
| --- | --- |
| Editable frames only | `python3 scripts/restore.py frames` |
| Complete offline player with pictures and sound | `python3 scripts/restore.py player` |
| Higher-bitrate masters | `python3 scripts/restore.py 4k 8k` |
| Standalone web files | `python3 scripts/restore.py web-4k web-8k 4k-portrait 8k-portrait` |
| All release files, including comparisons | `python3 scripts/restore.py all` |
| Master and isolated rebuild for direct comparison | `python3 scripts/restore.py 4k silent` |
| Video-free proof package | `python3 scripts/restore.py proof` |
| Create the offline movie checker directly from a clone | `python3 scripts/movie_check.py --from-catalog` |
| Verify the installed set without downloading | `python3 scripts/restore.py --check all` |
| Package the restored SVG player and sound in one ZIP64 file | `python3 scripts/zip_player.py "Free Bird - SVG.zip"` |
| Create the offline film page after restoring the masters | `python3 scripts/offline.py` |
| Create a self-contained drawing inspector from a fresh clone | `python3 scripts/inspector.py --from-catalog` |

The script checks each asset and the assembled movie against SHA-256 hashes. It preserves modified files and resumes interrupted downloads. Individual `Frames-*.zip` archives can also be extracted directly into `media/Free Bird - SVG/Frames/`. Numbered `.mp4.partNNN` assets are consecutive bytes of a single master. Use the script to join them before playing.

## Explore a drawing

Open `media/Free Bird - SVG/Free Bird.svg` in Chrome or Safari after restoring `player`. Keep the folder together. Press **V** to switch between the smooth preview and live SVG playback. The live sequence can lag when shapes are especially dense. Press **D** to pause on [the doorway at frame 09100](media/Comparisons/09100.svg). Step through it with the arrow keys. Its 41 paths contain 9,867 closed contours, including the door hardware, worn paint and window lattice.

| Chapter | First drawing | Time |
| --- | ---: | ---: |
| Kentucky | 00000 | 0:00.000 |
| Free Bird | 02550 | 1:46.356 |
| Aftermath | 07765 | 5:23.865 |
| Outside the Church | 08766 | 6:05.615 |

[The frame index](checks/frame-index.csv) lists every drawing with its exact timestamp in ticks, layer counts, line and curve counts, reference measurements and SHA-256. The [comparison sheet](media/Comparisons/Free%20Bird%20-%20Frame%20Comparisons.jpg) and [doorway motion comparison](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg/releases/download/v1.0.0/Doorway.mp4) show selected original and vector images together.

In the [doorway review](media/Comparisons/09100%20-%20Doorway%20Review.png), the top row is the early color test. The bottom row shows the camera frame and the revised SVG rendered at 16K. Both rows are displayed at the same size. Across three patches of pale wood, the [average absolute brightness error](checks/doorway.json) fell from 13.02 to 2.16 on a 0–255 scale.

## What was checked

* All 435,257 filled paths were parsed. All 124,291,774 contours returned to their start before closing.
* The full-size movies carry the same AAC data and timestamps as the assembled reference. The [sound check](checks/sound.json) covers each of the 41,351 packets in the two tracks.
* Each frame was rendered and compared with the tone-mapped source while tracing. Every drawing received local corrections. A second pass was used on 427 drawings and a third on 160 of those.
* In the independent 4K check, 98.59% of strong reference edge samples matched within one cell of the 1536 × 644 tracing grid. The doorway sequence measured 99.72%. These numbers describe edge position, orientation and contrast. They do not measure photographic identity.
* [Results for all eight editions](checks/README.md) include direct comparisons with the camera reference. [Proof of the vector redraw](checks/proof.json), [underlying measurements](media/Free%20Bird%20-%20SVG/Checks) and [download checksums](checks/release/SHA256SUMS) are included. The [technical guide](agents.md) explains how to repeat the checks.

The software license in this repository applies to the project code. The film, music and other source material remain the work of their respective rights holders.
