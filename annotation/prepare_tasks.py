"""Prepare small, reproducible Label Studio image tasks; no annotation or upload."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import quote

from PIL import Image, ImageOps
from tqdm import tqdm

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / 'data'
OUTPUT = Path(__file__).resolve().parent


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def rank(seed, purpose, identifier):
    return sha256(f'foodguessr-annotation-v1|{seed}|{purpose}|{identifier}'.encode())


def choose_sample(rows, cuisines, seed):
    """One pilot, one control candidate and five evaluation images per cuisine."""
    selected = []
    for cuisine in cuisines:
        eligible = [r for r in rows if r['split'] == 'validation' and r['cuisine'] == cuisine]
        eligible.sort(key=lambda r: (rank(seed, 'selection', r['image_id']), r['image_id']))
        if len(eligible) < 7:
            raise ValueError(f'Need at least seven validation images for {cuisine}.')
        for role, row in zip(['pilot', 'control_candidate'] + ['evaluation'] * 5, eligible[:7]):
            selected.append({**row, 'role': role,
                             'example_id': 'fg_' + rank(seed, 'opaque-id', row['image_id'])[:16]})
    assert len({r['image_id'] for r in selected}) == 35
    assert len({r['example_id'] for r in selected}) == 35
    return sorted(selected, key=lambda r: rank(seed, 'presentation', r['example_id']))


def save_or_verify(path, content):
    """Protect existing study files; reruns must reproduce the same bytes."""
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f'Existing output differs; refusing to overwrite: {path}')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.part')
    temporary.write_bytes(content)
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--github-ref',
                        help='Also prepare 25 evaluation images and GitHub URL tasks, using this branch or full commit SHA.')
    parser.add_argument('--github-repo', default='Mohammad-Kanaan/FoodGuessr',
                        help='Public GitHub owner/repository used with --github-ref.')
    parser.add_argument('--github-image-path', default='annotation/main/images',
                        choices=['annotation/main/images', 'annotation/images'],
                        help='Image path in the referenced GitHub commit; use annotation/images for the original sample commit.')
    args = parser.parse_args()
    if args.github_ref and (not re.fullmatch(r'[A-Za-z0-9._-]+/[A-Za-z0-9._-]+', args.github_repo)
                            or not re.fullmatch(r'[A-Za-z0-9._-]+', args.github_ref)):
        parser.error('Use owner/repository and a simple branch name or full commit SHA.')
    manifest_path = DATA / 'manifest.csv'
    manifest_hash = sha256(manifest_path.read_bytes())
    selection = json.loads((DATA / 'selection.json').read_text(encoding='utf-8'))
    if manifest_hash != selection['manifest_sha256']:
        raise ValueError('Manifest differs from the saved dataset selection.')
    with manifest_path.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    mapping = selection['label_mapping']
    if len(rows) != 10000 or len({r['image_id'] for r in rows}) != len(rows):
        raise ValueError('Expected 10,000 unique source images.')
    if any(r['cuisine'] not in mapping or int(r['label']) != mapping[r['cuisine']] for r in rows):
        raise ValueError('Source cuisine labels differ from the saved mapping.')
    cuisines = sorted(mapping, key=mapping.get)
    sample = choose_sample(rows, cuisines, args.seed)

    # Check all sources and prior study selection before writing any display copies.
    reference_path = OUTPUT / 'reference.csv'
    old_reference = None
    if reference_path.exists():
        with reference_path.open(encoding='utf-8', newline='') as stream:
            old_reference = list(csv.DictReader(stream))
        expected = [(r['example_id'], r['image_id'], r['role']) for r in sample]
        observed = [(r['example_id'], r['source_image_id'], r['role']) for r in old_reference]
        if expected != observed or any(r['seed'] != str(args.seed) or
                r['manifest_sha256'] != manifest_hash for r in old_reference):
            raise ValueError('Existing study uses a different selection/seed. No files overwritten.')
    for row in tqdm(sample, desc='Verify source images', unit='img'):
        source = (DATA / row['image_path']).resolve()
        source.relative_to(DATA.resolve())
        if sha256(source.read_bytes()) != row['sha256']:
            raise ValueError(f'Source image changed: {row["image_id"]}')

    tasks = {'pilot': [], 'main': []}
    reference = []
    old_by_id = {r['example_id']: r for r in old_reference} if old_reference else {}
    for row in tqdm(sample, desc='Prepare display copies', unit='img'):
        identifier = row['example_id']
        relative = f'annotation_images/{identifier}.jpg'
        destination = DATA / relative
        if identifier in old_by_id and destination.exists():
            display_hash = sha256(destination.read_bytes())
            if display_hash != old_by_id[identifier]['display_sha256']:
                raise ValueError(f'Display image changed: {destination}')
        else:
            with Image.open(DATA / row['image_path']) as source:
                image = ImageOps.exif_transpose(source).convert('RGB')
            # Fresh pixel-only image drops EXIF, comments, filenames and other metadata.
            image = Image.frombytes('RGB', image.size, image.tobytes())
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=95, subsampling=0)
            content = buffer.getvalue()
            display_hash = sha256(content)
            save_or_verify(destination, content)
        phase = 'pilot' if row['role'] == 'pilot' else 'main'
        tasks[phase].append({'data': {'example_id': identifier,
            'image': '/data/local-files/?d=' + quote(relative, safe='/')}})
        reference.append({'example_id': identifier, 'phase': phase, 'role': row['role'],
            'reference_label': row['cuisine'], 'source_image_id': row['image_id'],
            'source_split': row['split'], 'source_image_path': row['image_path'],
            'source_sha256': row['sha256'], 'display_sha256': display_hash,
            'seed': args.seed, 'manifest_sha256': manifest_hash})

    for phase, records in tasks.items():
        save_or_verify(OUTPUT / phase / f'{phase}_tasks.json',
                       (json.dumps(records, indent=2) + '\n').encode('utf-8'))
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=list(reference[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(reference)
    save_or_verify(reference_path, buffer.getvalue().encode('utf-8'))
    if args.github_ref:
        # Publish evaluation images only, with no labels or control identities in task data.
        github_tasks = []
        for row in tqdm([r for r in reference if r['role'] == 'evaluation'],
                        desc='Prepare GitHub images', unit='img'):
            identifier = row['example_id']
            content = (DATA / f'annotation_images/{identifier}.jpg').read_bytes()
            if sha256(content) != row['display_sha256']:
                raise ValueError(f'Display image changed: {identifier}')
            save_or_verify(OUTPUT / 'main' / 'images' / f'{identifier}.jpg', content)
            github_tasks.append({'data': {'example_id': identifier,
                'image': f'https://raw.githubusercontent.com/{args.github_repo}/{args.github_ref}'
                         f'/{args.github_image_path}/{identifier}.jpg'}})
        if len(github_tasks) != 25:
            raise ValueError('Expected exactly 25 evaluation tasks.')
        # An explicit --github-ref may update URLs; selected IDs and image bytes stay fixed.
        output = OUTPUT / 'main' / 'main_tasks_github.json'
        temporary = output.with_suffix('.json.part')
        temporary.write_text(json.dumps(github_tasks, indent=2) + '\n', encoding='utf-8')
        temporary.replace(output)
        print('GitHub-ready: 25 evaluation images in annotation/main/images/ and main/main_tasks_github.json.')
        print('GitHub ref:', args.github_ref, '| repository:', args.github_repo)
        print('These URLs become available only after the images are pushed to the public repository.')
    # The human round uses exactly the same unlabeled public tasks as the main simulation.
    github_source = OUTPUT / 'main' / 'main_tasks_github.json'
    if github_source.exists():
        human_tasks = json.loads(github_source.read_text(encoding='utf-8'))
        expected_ids = {row['example_id'] for row in reference if row['role'] == 'evaluation'}
        if (len(human_tasks) != 25 or
                {task['data']['example_id'] for task in human_tasks} != expected_ids or
                any(set(task) != {'data'} or set(task['data']) != {'example_id', 'image'}
                    for task in human_tasks)):
            raise ValueError('Human tasks must be the same 25 unlabeled evaluation images.')
        human_output = OUTPUT / 'human' / 'human_tasks.json'
        human_output.parent.mkdir(parents=True, exist_ok=True)
        temporary = human_output.with_suffix('.json.part')
        temporary.write_bytes(github_source.read_bytes())
        temporary.replace(human_output)
        print('Human round: 25 unlabeled URL tasks in human/human_tasks.json.')
    print('Ready: 5 pilot tasks and 30 main tasks (25 evaluation + 5 control candidates).')
    print('Control candidates require human review before use as known-answer checks.')
    print('Import task JSON only. Keep reference.csv unavailable to annotators.')
    print('Label Studio local-files document root:', DATA.resolve())
    print('No images uploaded and no human annotations generated.')


if __name__ == '__main__':
    main()
