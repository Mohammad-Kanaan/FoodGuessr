"""Download a deterministic 10,000-image Food-101 subset. Run explicitly to download."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import time
import threading
import urllib.error
import urllib.request

from tqdm import tqdm

# Source and checksum published by TorchVision's Food101 dataset implementation.
URL = 'https://data.vision.ee.ethz.ch/cvl/food-101.tar.gz'
ARCHIVE_MD5 = '85eeb15f3717b99a5da872d97d918f87'
CUISINES = {
    'italian': ['pizza', 'lasagna', 'risotto', 'tiramisu'],
    'japanese': ['sushi', 'sashimi', 'ramen', 'takoyaki'],
    'french': ['escargots', 'macarons', 'creme_brulee', 'french_onion_soup'],
    'mexican_tex_mex': ['tacos', 'guacamole', 'nachos', 'chicken_quesadilla'],
    'american_style': ['hamburger', 'hot_dog', 'baby_back_ribs', 'pulled_pork_sandwich'],
}
FIELDS = ['image_id', 'cuisine', 'label', 'dish', 'source_split', 'split', 'image_path', 'sha256']
DATA = Path(__file__).resolve().parent / 'data'


def digest(path, algorithm='sha256', progress=False):
    checksum = hashlib.new(algorithm)
    with path.open('rb') as stream, tqdm(total=path.stat().st_size, unit='B', unit_scale=True,
            desc='Verify archive', disable=not progress) as bar:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(block)
            bar.update(len(block))
    return checksum.hexdigest()


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.part')
    temporary.write_bytes(content)
    temporary.replace(path)


def parallel_download(path, workers):
    """Retain the original contiguous prefix; resume independently verified-size ranges."""
    partial = path.with_suffix(path.suffix + '.part')
    prefix = partial.stat().st_size if partial.exists() else 0
    request = urllib.request.Request(URL, headers={
        'User-Agent': 'FoodGuessr/1.0', 'Accept-Encoding': 'identity', 'Range': 'bytes=0-0'})
    with urllib.request.urlopen(request, timeout=60) as response:
        match = re.fullmatch(r'bytes 0-0/(\d+)', response.headers.get('Content-Range', ''))
        if response.status != 206 or not match or len(response.read(2)) != 1:
            raise ValueError('Server does not support parallel ranges. Existing bytes are safe. Try --workers 1.')
        total = int(match[1])
    if prefix > total:
        raise ValueError('Partial archive is larger than the source. Existing bytes were not modified.')
    chunks = path.parent / '.download_chunks'
    chunks.mkdir(exist_ok=True)
    provenance = {'url': URL, 'md5': ARCHIVE_MD5, 'total': total}
    info = chunks / 'source.json'
    if info.exists() and json.loads(info.read_text()) != provenance:
        raise ValueError('Chunk cache belongs to a different source.')
    atomic_write(info, json.dumps(provenance).encode())
    chunk_size = 32 * 1024 * 1024
    ranges = [(start, min(start + chunk_size, total) - 1) for start in range(prefix, total, chunk_size)]
    lock = threading.Lock()
    stop = threading.Event()
    with tqdm(total=total, initial=prefix, unit='B', unit_scale=True,
              desc=f'Download Food-101 ({workers} connections)') as bar:
        def transfer(bounds):
            start, end = bounds
            part = chunks / f'{start}-{end}.part'
            length = end - start + 1
            present = part.stat().st_size if part.exists() else 0
            if present > length:
                raise ValueError(f'Unexpected chunk size: {part}')
            with lock:
                bar.update(present)
            for attempt in range(1, 6):
                if stop.is_set():
                    return
                present = part.stat().st_size if part.exists() else 0
                if present == length:
                    return
                headers = {'User-Agent': 'FoodGuessr/1.0', 'Accept-Encoding': 'identity',
                           'Range': f'bytes={start + present}-{end}'}
                try:
                    with urllib.request.urlopen(urllib.request.Request(URL, headers=headers), timeout=60) as response:
                        expected = f'bytes {start + present}-{end}/{total}'
                        if response.status != 206 or response.headers.get('Content-Range') != expected:
                            raise ValueError('Server returned an unexpected range; cached bytes retained.')
                        with part.open('ab') as stream:
                            while present < length:
                                if stop.is_set():
                                    return
                                block = response.read(min(256 * 1024, length - present))
                                if not block:
                                    raise OSError('Connection ended before the chunk was complete.')
                                stream.write(block)
                                present += len(block)
                                with lock:
                                    bar.update(len(block))
                    return
                except (OSError, TimeoutError) as exc:
                    if attempt == 5:
                        raise
                    delay = min(30, 2 ** attempt)
                    tqdm.write(f'Chunk retry {attempt}/5 in {delay}s: {exc}; saved bytes retained.')
                    if stop.wait(delay):
                        return
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = [pool.submit(transfer, bounds) for bounds in ranges]
            for future in as_completed(futures):
                future.result()
        except BaseException:
            stop.set()
            for future in futures:
                future.cancel()
            raise
        finally:
            pool.shutdown(wait=True)
    # Do not delete chunks until the complete archive passes the published checksum.
    # An interrupted merge truncates only bytes appended by this merge on restart.
    merge_info = chunks / 'merge.json'
    atomic_write(merge_info, json.dumps({'prefix': prefix}).encode())
    with partial.open('ab') as target, tqdm(total=total-prefix, unit='B', unit_scale=True, desc='Assemble archive') as bar:
        for start, end in ranges:
            part = chunks / f'{start}-{end}.part'
            if part.stat().st_size != end - start + 1:
                raise ValueError('An archive chunk is incomplete.')
            with part.open('rb') as source:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    target.write(block)
                    bar.update(len(block))
    if partial.stat().st_size != total:
        raise ValueError('Assembled archive size mismatch.')
    if digest(partial, 'md5', progress=True) != ARCHIVE_MD5:
        raise ValueError('Archive checksum mismatch. Download files retained for inspection.')
    partial.replace(path)
    for part in chunks.glob('*.part'):
        part.unlink()
    merge_info.unlink()
    info.unlink()
    chunks.rmdir()


def download_archive(path, workers=4):
    if path.exists():
        return
    partial = path.with_suffix(path.suffix + '.part')
    merge_info = path.parent / '.download_chunks/merge.json'
    if merge_info.exists():
        prefix = json.loads(merge_info.read_text())['prefix']
        if not partial.exists() or not 0 <= prefix <= partial.stat().st_size:
            raise ValueError('Interrupted merge checkpoint does not match the partial archive.')
        with partial.open('r+b') as stream:
            stream.truncate(prefix)
        merge_info.unlink()
    if workers > 1:
        return parallel_download(path, workers)
    for attempt in range(1, 6):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {'User-Agent': 'FoodGuessr/1.0', 'Accept-Encoding': 'identity'}
        if offset:
            headers['Range'] = f'bytes={offset}-'
        try:
            request = urllib.request.Request(URL, headers=headers)
            with urllib.request.urlopen(request, timeout=60) as response:
                if response.status == 206:
                    match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', response.headers.get('Content-Range', ''))
                    if not match or int(match[1]) != offset:
                        raise ValueError('Server returned an unexpected download range.')
                    total = int(match[3])
                elif response.status == 200:
                    if offset:
                        raise ValueError('Server ignored resume request. Existing bytes retained; try again later.')
                    offset = 0
                    total = int(response.headers.get('Content-Length', 0)) or None
                else:
                    raise ValueError(f'Unexpected HTTP status {response.status}')
                with partial.open('ab' if offset else 'wb') as stream, tqdm(
                        total=total, initial=offset, unit='B', unit_scale=True, desc='Download Food-101') as bar:
                    while True:
                        block = response.read(1024 * 1024)
                        if not block:
                            break
                        stream.write(block)
                        bar.update(len(block))
                if total is not None and partial.stat().st_size != total:
                    raise OSError('Incomplete archive response; retrying from saved bytes.')
            partial.replace(path)
            return
        except urllib.error.HTTPError as exc:
            if exc.code == 416 and partial.exists() and digest(partial, 'md5') == ARCHIVE_MD5:
                partial.replace(path)
                return
            if attempt == 5:
                raise
            delay = min(30, 2 ** attempt)
            print(f'HTTP {exc.code}; retry {attempt}/5 in {delay}s. Partial download retained.')
            time.sleep(delay)
        except (OSError, TimeoutError) as exc:
            if attempt == 5:
                raise
            delay = min(30, 2 ** attempt)
            print(f'{exc}; retry {attempt}/5 in {delay}s. Partial download retained.')
            time.sleep(delay)


def select_records(metadata, seed):
    records = []
    for label, (cuisine, dishes) in enumerate(CUISINES.items()):
        for dish in dishes:
            for source_split, count in [('train', 375), ('test', 125)]:
                ids = metadata[source_split][dish]
                expected = 750 if source_split == 'train' else 250
                if len(ids) != expected or len(set(ids)) != expected:
                    raise ValueError(f'Unexpected source count for {dish}/{source_split}')
                if any(not re.fullmatch(re.escape(dish) + r'/[0-9]+', image_id) for image_id in ids):
                    raise ValueError('Unexpected source image identifier.')
                # Hash ranking is stable across Python versions and metadata row ordering.
                ranked = sorted(ids, key=lambda image_id: (
                    hashlib.sha256(f'foodguessr-v1|{seed}|{image_id}'.encode()).hexdigest(), image_id))
                for index, image_id in enumerate(ranked[:count]):
                    split = 'test' if source_split == 'test' else 'train' if index < 300 else 'validation'
                    records.append({'image_id': image_id, 'cuisine': cuisine, 'label': label, 'dish': dish,
                        'source_split': source_split, 'split': split,
                        'image_path': f'images/{cuisine}/{image_id}.jpg'})
    assert len(records) == 10000 and len({row['image_id'] for row in records}) == 10000
    return records


def completed_dataset(config):
    selection_path, manifest_path = DATA / 'selection.json', DATA / 'manifest.csv'
    if not selection_path.exists() or not manifest_path.exists():
        return False
    saved = json.loads(selection_path.read_text(encoding='utf-8'))
    if saved['config'] != config:
        raise ValueError('Existing data uses a different configuration. Keep a separate project copy for a new seed.')
    if digest(manifest_path) != saved['manifest_sha256']:
        raise ValueError('manifest.csv changed. Restore it before resuming.')
    with manifest_path.open(newline='', encoding='utf-8') as stream:
        records = list(csv.DictReader(stream))
    if len(records) != 10000:
        raise ValueError('Expected 10,000 manifest records.')
    valid = True
    for row in tqdm(records, desc='Verify existing images', unit='img'):
        path = (DATA / row['image_path']).resolve()
        path.relative_to(DATA.resolve())
        if not path.is_file() or digest(path) != row['sha256']:
            valid = False
    return valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42, help='Fixed subset selection seed (default: 42).')
    parser.add_argument('--workers', type=int, default=4, choices=range(1, 9),
                        help='Download connections, 1 to 8 (default: 4). Does not change selected images.')
    args = parser.parse_args()
    config = {'version': 1, 'seed': args.seed, 'source_url': URL, 'archive_md5': ARCHIVE_MD5,
              'cuisines': CUISINES, 'per_dish': {'train': 300, 'validation': 75, 'test': 125}}
    print('FoodGuessr: 5 cuisines x 2,000 images = 10,000 images.')
    print('Per cuisine: 1,200 train / 300 validation / 500 test.')
    print('Destination:', DATA)
    if completed_dataset(config):
        print('All selected images verified. Nothing to download.')
        return
    DATA.mkdir(parents=True, exist_ok=True)
    # Record configuration before downloading so an interrupted run cannot change selection silently.
    config_path = DATA / 'download_config.json'
    if config_path.exists() and json.loads(config_path.read_text()) != config:
        raise ValueError('Download configuration differs from this folder. Reuse the original seed.')
    atomic_write(config_path, json.dumps(config, indent=2).encode())
    archive = DATA / 'food-101.tar.gz'
    print('First run downloads the full source archive (~5 GB); only selected JPEGs are extracted.')
    download_archive(archive, workers=args.workers)
    if digest(archive, 'md5', progress=True) != ARCHIVE_MD5:
        raise ValueError(f'Archive checksum mismatch. Remove {archive} and rerun to download a clean copy.')
    metadata = {}
    print('Reading source metadata from the compressed archive...')
    with tarfile.open(archive, mode='r|gz') as tar:
        for member in tqdm(tar, desc='Find metadata', unit='entries'):
            for split in ['train', 'test']:
                if member.name == f'food-101/meta/{split}.json' and member.isfile():
                    with tar.extractfile(member) as stream:
                        metadata[split] = json.load(stream)
            if len(metadata) == 2:
                break
    records = select_records(metadata, args.seed)
    wanted = {f'food-101/images/{row["image_id"]}.jpg': row for row in records}
    found = set()
    with tarfile.open(archive, mode='r|gz') as tar, tqdm(total=len(records), desc='Extract selected images', unit='img') as bar:
        for member in tar:
            row = wanted.get(member.name)
            if row is None or not member.isfile():
                continue
            if member.name in found:
                raise ValueError('Duplicate archive entry.')
            with tar.extractfile(member) as stream:
                content = stream.read()
            row['sha256'] = hashlib.sha256(content).hexdigest()
            target = DATA / row['image_path']
            if not target.is_file() or digest(target) != row['sha256']:
                atomic_write(target, content)
            found.add(member.name)
            bar.update(1)
            if len(found) == len(wanted):
                break
    if len(found) != len(wanted):
        raise ValueError('Archive did not contain every selected image; manifest was not published.')
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    atomic_write(DATA / 'manifest.csv', buffer.getvalue().encode('utf-8'))
    selection = {'config': config, 'manifest_sha256': digest(DATA / 'manifest.csv'), 'images': len(records),
                 'label_mapping': {name: index for index, name in enumerate(CUISINES)}}
    atomic_write(DATA / 'selection.json', json.dumps(selection, indent=2).encode())
    print('Done. 10,000 original JPEGs and manifest.csv are ready.')
    print('For GitHub: commit the script, requirements, README, and data/*.json + data/manifest.csv; omit images/archive.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped. Rerun the same command to resume where supported.', file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(1)
