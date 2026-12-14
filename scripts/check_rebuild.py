#!/usr/bin/env python3
"""Cross-check the recorded isolated rebuild, packet evidence and XML audit."""
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from render import digest, N, ROOT
from surfaces import check as read_surfaces

RECORDS = ROOT/'checks/rebuild'


def rows(path):
    with path.open(newline='') as f:
        result = list(csv.DictReader(f))
    if len(result) != N:
        raise ValueError(f'Incomplete table {path.name}')
    return result


def xml_audit():
    data = json.loads((RECORDS/'xml.json').read_text())
    proof = json.loads((ROOT/'checks/proof.json').read_text())['geometry']
    if (data['files'] != N or not data['verified_against_frame_index']
            or data['background_rectangles'] != N or data['other_elements'] != 0
            or data['image_video_script_or_external_resource_elements'] != 0
            or data['allowed_elements'] != ['svg','title','rect','path']):
        raise ValueError('Check the independent XML report')
    entries = rows(RECORDS/'xml.csv')
    index = rows(ROOT/'checks/frame-index.csv')
    contents = set()
    sequence = hashlib.sha256()
    for i, (audit, expected) in enumerate(zip(entries, index)):
        if (audit['file'] != f'{i:05d}.svg' or audit['file'] != expected['file']
                or int(audit['pts_24000']) != i*1001 or audit['pts_24000'] != expected['pts_24000']
                or audit['file_sha256'] != expected['sha256']
                or audit['paths'] != expected['paths'] or audit['paired_contours'] != expected['contours']
                or audit['bytes'] != expected['bytes']):
            raise ValueError(f'Unexpected XML result at {i:05d}')
        contents.add(audit['art_without_title_sha256'])
        sequence.update(bytes.fromhex(audit['file_sha256']))
    if (len(contents) != N or data['distinct_drawings_without_frame_titles'] != N
            or sequence.hexdigest() != data['sha256_of_concatenated_binary_file_digests_in_frame_order']):
        raise ValueError('Unexpected drawing identities')
    for field, count, name in [('bytes','svg_bytes','bytes'),('paths','filled_paths','paths'),
                               ('paired_contours','paired_move_and_close_commands','contours')]:
        if sum(int(row[field]) for row in entries) != data[count] or data[count] != proof[name]:
            raise ValueError('Incorrect XML total for '+name)
    return data


def check_browser(movie_hash, index, folder=RECORDS):
    """Verify the independent browser run and recompute its summary from the table."""
    data = json.loads((folder/'chrome.json').read_text())
    table = folder/'chrome.csv'
    if (data['table_sha256'] != digest(table) or data['movie_sha256'] != movie_hash
            or data['frames'] != N or data['verified_svg_hashes'] != N
            or data['drawing_size'] != [3840, 1608] or data['fully_opaque'] != N
            or data['network_requests'] != 0):
        raise ValueError('Incomplete browser drawing test')
    seen, mae, mse = set(), [], []
    for pos, (row, item) in enumerate(zip(rows(table), index, strict=True)):
        rgba = row['chrome_rgba_sha256']
        if (int(row['frame']) != pos or row['svg_sha256'] != item['sha256']
                or not re.fullmatch('[0-9a-f]{64}', rgba)):
            raise ValueError(f'Unexpected browser drawing at {pos:05d}')
        seen.add(rgba)
        mae.append(float(row['rgb_mae']))
        mse.append(float(row['rgb_mse']))
        peak = int(row['peak_absolute_error'])
        if not (0 <= int(row['p99_absolute_error']) <= peak <= 255
                and 0 <= mae[-1] <= peak and 0 <= mse[-1] <= peak**2):
            raise ValueError(f'Check browser error values at {pos:05d}')
    psnr = 10*math.log10(255**2*N / math.fsum(mse))
    if (data['distinct_chrome_rgba_hashes'] != len(seen) or data['max_rgb_mae'] != max(mae)
            or data['max_rgb_mae_frame'] != mae.index(max(mae))
            or not math.isclose(data['mean_rgb_mae'], math.fsum(mae)/N, abs_tol=1e-6)
            or not math.isclose(data['pooled_psnr_db'], psnr, abs_tol=1e-6)):
        raise ValueError('Browser measurements differ from the summary')
    return data


def check(surfaces):
    xml_audit()
    verdict = json.loads((RECORDS/'result.json').read_text())
    recipe = json.loads((RECORDS/'recipe.json').read_text())
    movie = json.loads((ROOT/'checks/movies/4k.json').read_text())
    check_browser(movie['sha256'], rows(ROOT/'checks/frame-index.csv'))
    args = recipe['encoding_arguments']
    if (args.count('-i') != 1 or args[args.index('-i')+1] != 'pipe:0' or '-an' not in args
            or recipe['frames'] != N or recipe['movie_inputs'] or recipe['audio_inputs']
            or not recipe['denied_mp4_control'] or not recipe['allowed_svg_control']
            or not recipe['denied_home_project_read_control']
            or recipe['render_svg_cpp_sha256'] != digest(ROOT/'render/render_svg.cpp')
            or recipe['driver_sha256'] != digest(ROOT/'render/draw.py')
            or recipe['drawing_table_sha256'] != digest(RECORDS/'drawings.csv')):
        raise ValueError('Inspect the isolated rendering receipt')
    if (not verdict['same_configuration'] or verdict['pictures'] != N
            or verdict['byte_identical_pictures'] != N or verdict['same_timing_and_flags'] != N
            or verdict['release_mp4_sha256'] != movie['sha256']
            or verdict['silent_rebuild_mp4_sha256'] != recipe['silent_mp4_sha256']
            or verdict['release_video_sha256'] != verdict['rebuilt_video_sha256']
            or verdict['table_sha256'] != digest(RECORDS/'packets.csv')):
        raise ValueError('Stale or different movie receipt')
    packets = rows(RECORDS/'packets.csv')
    drawings = rows(RECORDS/'drawings.csv')
    if sorted(int(p['decode_order']) for p in packets) != list(range(N)):
        raise ValueError('Non-sequential decode order')
    if sum(int(p['bytes']) for p in packets) != verdict['release_video_bytes']:
        raise ValueError('Incomplete video bytes')
    for i, (p, d, s) in enumerate(zip(packets, drawings, surfaces, strict=True)):
        if (int(p['frame']) != i or int(p['pts_24000']) != i*1001 or int(p['duration_24000']) != 1001
                or int(p['bytes']) <= 0 or p['bytes_equal'] != '1' or p['timing_and_flags_equal'] != '1'
                or p['release_sha256'] != p['rebuilt_sha256'] or len(p['release_sha256']) != 64
                or int(d['frame']) != i or d['sha256'] != s['svg_sha256']
                or d['bgra_sha256'] != s['4k_bgra_sha256']):
            raise ValueError(f'Rebuild difference at {i:05d}')
    return verdict


if __name__=='__main__':
    print(json.dumps(check(read_surfaces()), indent=2))
