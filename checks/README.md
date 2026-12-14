# Verification record

Every picture was decoded in all eight playable editions. For the 16K edit, measurements from unchanged, byte-identical pictures were retained. The edited passages and their boundaries were decoded again. Each edition has **11,023 video frames**. The first sample is at zero and each new frame advances 1,001 ticks on a 24,000-tick clock. The active picture excludes black letterboxing and the portrait background.

## Could there be a video underneath the drawings?

The [independent XML audit](rebuild/xml.json) accepted only a root SVG, a title, a solid rectangle and filled paths. The drawing contents were distinct at every frame, even after excluding their titles. The [layer demonstration](../docs/proof/09100-layers.svg) uses the unchanged geometry from 09100.svg.

A [separate silent render](rebuild/README.md) used just the saved drawings. Its processes could not read movie files. All **11,023 H.264 pictures** and their timing matched the 4K master byte for byte. The comparison covered 2,666,060,151 compressed picture bytes. See the [results](rebuild/result.json) and [per-picture hashes](rebuild/packets.csv). The original sound remains in the released movies.

## Exports

The file column links to the codec, duration, frame count, complete SHA-256 and packet hashes. The reference column opens the matching camera comparison. The final column opens the per-frame table.

| File | Canvas | Video | Audio | Bytes | Reference edges | Doorway | Frame table |
| --- | ---: | --- | --- | ---: | ---: | ---: | --- |
| [4K master](movies/4k.json) | 3840 × 2160 | H.264 | 5.1 + Stereo | 2,695,589,909 | [98.590%](camera/4k.json) | 99.721% | [CSV](camera/4k.csv) |
| [8K master](movies/8k.json) | 7680 × 4320 | HEVC 10-bit | 5.1 + Stereo | 6,556,227,651 | [98.702%](camera/8k.json) | 99.755% | [CSV](camera/8k.csv) |
| [16K master](movies/16k.json) | 15360 × 8640 | HEVC 10-bit | 5.1 + Stereo | 11,223,042,268 | [98.736%](camera/16k.json) | 99.763% | [CSV](camera/16k.csv) |
| [4K landscape](movies/web-4k.json) | 3840 × 2160 | H.264 | Stereo + 5.1 | 2,122,753,343 | [98.620%](camera/web-4k.json) | 99.723% | [CSV](camera/web-4k.csv) |
| [8K landscape](movies/web-8k.json) | 7680 × 4320 | HEVC 10-bit | Stereo + 5.1 | 2,142,933,052 | [98.628%](camera/web-8k.json) | 99.744% | [CSV](camera/web-8k.csv) |
| [4K portrait](movies/4k-portrait.json) | 2160 × 3840 | H.264 | Stereo + 5.1 | 1,246,118,649 | [98.174%](camera/4k-portrait.json) | 99.554% | [CSV](camera/4k-portrait.csv) |
| [8K portrait](movies/8k-portrait.json) | 4320 × 7680 | HEVC 10-bit | Stereo + 5.1 | 1,055,538,441 | [98.362%](camera/8k-portrait.json) | 99.683% | [CSV](camera/8k-portrait.csv) |
| [HD preview](movies/preview.json) | 1920 × 804 | H.264 | Stereo | 760,367,512 | [97.941%](camera/preview.json) | 99.456% | [CSV](camera/preview.csv) |

The edge percentages give the proportion of strong reference gradients matched in the same tracing cell or an adjacent one. This checks position, direction and contrast. It is not a percentage of identical pixels. The doorway range is 09004–09117. See [the drawing](../media/Comparisons/09100.svg) and [the technical guide](../agents.md).

## Landscape web files compared with the masters

The web encodes use different compression so each one can be downloaded as one MP4. This check compares all three YUV channels at the full active resolution. The reference for these scores is the corresponding higher-bitrate MP4. Higher PSNR indicates less average signal error. SSIM approaches 1 as local structures agree more closely.

| Web edition | Active image | Pooled PSNR | Mean SSIM | Per-frame scores |
| --- | ---: | ---: | ---: | --- |
| [4K](web/4k.json) | 3840 × 1608 | 49.661 dB | 0.994674 | [CSV](web/4k.csv) |
| [8K](web/8k.json) | 7680 × 3216 | 49.866 dB | 0.994441 | [CSV](web/8k.csv) |

The 8K web encode allocates more data to [five passages](web/8k-sections.json). All 648 [additional draws](web/8k-detail.csv) had the same SVG and raw pixel hashes as their master frames. The other 10,375 compressed pictures matched the initial web encode byte for byte. The final assembly preserved all 11,023 selected video packets in order.

Compared with the [first 8K encode](web/8k-first.json), 647 frames had higher SSIM, 10,376 were unchanged at the recorded precision and 0 scored lower. The minimum moved from 0.921997 to 0.960758. The number of pictures below 0.98 moved from 322 to 41. Both [initial](web/8k-first.csv) and [final](web/8k.csv) scores use the same higher-bitrate master. This measures compression fidelity. The [crop from frame 04617](../media/Comparisons/8K%20-%20Compression%20review%2004617.png) shows the first web encode on the left and the selected one on the right.

## Local detail in the 16K master

The [first scan](detail16/before.csv) flagged 47 pictures for review. The correction covers 13 [passages](detail16/sections.json), including the dark patch on the right wall in frame 05497. The [drawing hashes](detail16/drawings.csv) confirm that all 556 re-rendered pictures matched the original 16K surfaces. Each uses independent HEVC compression. The [assembly log](detail16/assembly.json) accounts for the other 10,467 unchanged samples and checks all 11,023 timed pictures.

The largest average luma difference over any aligned 4 × 4 block fell from 201.50 to 10.06 in the [final scan](detail16/after.csv). Both scans compare the active picture with the decoded 4K master on a 1536 × 644 grid, in 8-bit limited-range luma values. The same [measurement on the 8K master](movies/8k-detail.csv) peaked at 8.12. A second test checks for extra edges against the camera reference, using the 8K master for context. No final frame crossed the [review thresholds](../agents.md#checking-local-detail-in-the-16k-master). Small errors and fine texture changes can still escape these tests.

## Reading the evidence

* [Frame index](frame-index.csv) gives the exact timestamp, layer, line, curve and contour counts, refinement passes, mean brightness errors, edge counts and file digest for every drawing. The first picture is 00000 and the final one is 11022.
* [Vector proof](proof.json) summarizes the strict read of the saved shapes and the comparison of those shapes with the encoded 4K master. The picture path uses a flat background and filled contours, with no bitmap fallback.
* [Offline Chrome](rebuild/chrome.json) rendered the 11,023 standalone SVGs at 3840 × 1608 with its own SVG engine. The [frame table](rebuild/chrome.csv) contains 11,023 distinct full-size RGBA hashes. After the browser closed, the test compared 8 × 8 pixel averages with the decoded 4K movie. Mean absolute RGB error was 1.575 on a 0–255 scale. This is a visual check. The separate silent rebuild tests exact compressed bytes.
* [Raw image hashes](surfaces.csv) cover all five active picture sizes. Every size was painted from the saved vectors at least twice. The [repeatability check](surfaces.json) covers 132,276 frame renders and found no differing hashes within a size. It covers the visible artwork before any video compression or margins.
* [Audio checks](sound.json) compare the AAC decoder configuration and the timestamp, duration, byte count and payload of each packet against the assembled reference. Every full-size film has all 21,551 surround and 19,800 stereo packets. The preview carries stereo only.
* [Doorway measurements](doorway.json) compare three areas of painted wood in frame 09100 with the supplied photographic example. The [visual comparison](../media/Comparisons/09100%20-%20Doorway%20Review.png) shows the early test above and the new drawing below, with the reference on the left.
* The camera CSV files compare each export directly with the assembled camera reference. Edge counts use a 1536 × 644 grid. The in-place column requires the same cell. A gap is a connected group of unmatched samples. Its span measures the larger dimension in cells. The x and y columns locate the largest group. The reverse test counts edges in the render that the reference supports.
* Luma correlation, absolute differences, motion and extra highlights use a separate 384 × 160 grid with an approximate HDR-to-SDR luminance mapping. An extra highlight is a sample below 208 in the reference and at least 235 in the export on a 0–255 scale. This measure can miss smaller details.
* The CSV files in [movies](movies) compare other encodes with the 4K rotoscope. They are independent of the camera comparison. The sharp cut check flags motion above 17 in one picture pair and below 8 in the other. The repeat check flags a change below 0.01 when the corresponding comparison changes by more than 1.
* No unexpected cuts or repeats were detected by those tests. Original motion blur, exposure differences across sources and simplified textures remain visible. Fine patterns, such as the overhead shot around frame 04742, can lose contrast. Individual close-ups were reviewed visually. Whole-film checks are automated.

## Recheck a download

The [v1.0.0 release](release) covers 38 assets totaling 25,414,102,701 bytes. [SHA256SUMS](release/SHA256SUMS) covers the individual archive and download bytes. The JSON manifests also cover the complete reassembled MP4s and the separate offline 16K file. The frame archives expand to 14,382,359,946 SVG bytes.

From the project root, run `python3 scripts/restore.py --check all` to check the assembled files, including each drawing, without accessing the network. See [the workflow](../agents.md) for repeatable decoding and source comparisons.
