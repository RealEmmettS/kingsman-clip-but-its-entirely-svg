#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
flags=(-std=c++20 -O3 -ffast-math -mcpu=native -Wno-deprecated-declarations -framework CoreGraphics -framework CoreFoundation)
clang++ "${flags[@]}" render/render_svg.cpp -o build/svg_worker.tmp
mv build/svg_worker.tmp build/svg_worker
cp render/draw.py build/render_svg.tmp
chmod +x build/render_svg.tmp
mv build/render_svg.tmp build/render_svg
clang++ "${flags[@]}" -framework Accelerate -lz render/trace.cpp -o build/trace.tmp
mv build/trace.tmp build/trace
clang++ "${flags[@]}" -iquote render render/review/edges.cpp -o build/edges
clang++ "${flags[@]}" render/review/loops.cpp -o build/loops
swiftc -parse-as-library -O render/calibration/stills.swift -o build/stills
swiftc -parse-as-library -O render/review/check_apple.swift -o build/check_apple
