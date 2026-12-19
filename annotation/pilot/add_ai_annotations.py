"""Add marked AI annotations to existing tasks using --as-annotations; preview by default."""
import argparse
from copy import deepcopy
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

FOLDER = Path(__file__).resolve().parent
OLD_NAMES = {
    'AI_RP_Alex': ('AI_ROLEPLAY_Alex', 'AI_ROLEPLAY_Alex_profiled_repeat_2'),
    'AI_RP_Robin': ('AI_ROLEPLAY_Robin', 'AI_ROLEPLAY_Robin_profiled_repeat_2'),
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        # Do not forward authentication to a different address automatically.
        return None


class API:
    def __init__(self, base_url, personal_token, legacy=False):
        parts = urlsplit(base_url)
        if parts.scheme not in ('http', 'https') or not parts.netloc or parts.username or parts.query or parts.fragment:
            raise ValueError('Enter the server base URL, without credentials or query parameters.')
        if '/projects/' in parts.path:
            raise ValueError('Use the server base URL, not a project page URL.')
        self.base = base_url.rstrip('/')
        self.opener = urllib.request.build_opener(NoRedirect())
        self.authorization = ''
        self.personal_token = personal_token.strip()
        self.legacy = legacy
        if not self.personal_token or any(c.isspace() for c in self.personal_token):
            raise ValueError('Paste the complete token without spaces, line breaks or surrounding quotes.')
        if legacy:
            self.authorization = 'Token ' + self.personal_token
        else:
            self.refresh_access()

    def refresh_access(self):
        response = self.request('POST', '/api/token/refresh/',
                                {'refresh': self.personal_token}, authenticated=False)
        self.authorization = 'Bearer ' + response['access']

    def request(self, method, path, body=None, authenticated=True):
        headers = {'Accept': 'application/json'}
        if authenticated and self.authorization:
            headers['Authorization'] = self.authorization
        encoded = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            encoded = json.dumps(body).encode('utf-8')
        request = urllib.request.Request(self.base + path, data=encoded, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=40) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            # Report only the operation, never token values or response bodies.
            error.request_operation = f'{method} {path}'
            raise

    def call(self, method, path, body=None):
        try:
            return self.request(method, path, body)
        except urllib.error.HTTPError as error:
            if error.code != 401 or self.legacy:
                raise
            # Access tokens are short-lived. Refresh once; do not loop on bad credentials.
            self.refresh_access()
            return self.request(method, path, body)


def image_id(data):
    matches = re.findall(r'fg_[a-f0-9]{16}', str(data.get('image', '')))
    identifiers = set(matches)
    if data.get('example_id'):
        identifiers.add(data['example_id'])
    if len(identifiers) != 1:
        raise ValueError('Task image must identify exactly one known opaque pilot image.')
    return identifiers.pop()


def result_signature(results):
    return sorted(json.dumps({key: r.get(key) for key in ['from_name', 'to_name', 'type', 'value']},
                             sort_keys=True) for r in results)


def strip_account_metadata(value):
    """Keep judgments and AI markers while omitting unnecessary account identities."""
    private_keys = {'completed_by', 'created_by', 'updated_by', 'last_created_by',
                    'created_username', 'created_ago', 'comment_authors'}
    if isinstance(value, dict):
        return {key: strip_account_metadata(item) for key, item in value.items()
                if key not in private_keys}
    if isinstance(value, list):
        return [strip_account_metadata(item) for item in value]
    return value


def export_tasks(api, project_id, task_ids, destination):
    """Save the selected server tasks, including predictions and annotations."""
    tasks, seen = [], set()
    for task_id in task_ids:
        task = api.call('GET', f'/api/tasks/{task_id}/')
        if task.get('id') != task_id or task.get('project') != project_id:
            raise ValueError('Exported task/project ID mismatch; existing export not replaced.')
        identifier = image_id(task['data'])
        if identifier in seen or not isinstance(task.get('predictions'), list):
            raise ValueError('Duplicate image or missing prediction list; existing export not replaced.')
        if not isinstance(task.get('annotations'), list):
            raise ValueError('Missing annotation list; existing export not replaced.')
        seen.add(identifier)
        tasks.append(strip_account_metadata({key: task[key] for key in
                     ['id', 'project', 'data', 'predictions', 'annotations']}))
    temporary = destination.with_suffix('.json.part')
    temporary.write_text(json.dumps(tasks, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(destination)
    return tasks


def build_plan(api, project_id, task_ids, source_tasks):
    """All validation is completed before creating any prediction."""
    project = api.call('GET', f'/api/projects/{project_id}/')
    config = ET.fromstring(project['label_config'])
    choice = config.find(".//Choices[@name='label']")
    if choice is None or choice.get('toName') != 'image':
        raise ValueError('Target project must use the FoodGuessr label/image interface.')
    allowed = {c.get('alias', c.get('value')) for c in choice.findall('Choice')}
    comment = config.find(".//TextArea[@name='comment']")
    if comment is None or comment.get('toName') != 'image':
        raise ValueError('Target interface must include the FoodGuessr optional comment field.')
    by_id = {}
    for source in source_tasks:
        identifier = image_id(source['data'])
        if identifier in by_id:
            raise ValueError('Duplicate source image.')
        if len(source['predictions']) != 2:
            raise ValueError('Expected two AI prediction versions per source image.')
        versions = set()
        for prediction in source['predictions']:
            model = prediction['model_version']
            if not model.startswith('AI_RP_') or model in versions:
                raise ValueError('Expected two distinct, explicitly AI_RP model versions.')
            versions.add(model)
            results = prediction['result']
            labels = [r for r in results if r.get('from_name') == 'label' and r.get('type') == 'choices']
            if len(labels) != 1 or labels[0].get('to_name') != 'image':
                raise ValueError('Invalid cuisine prediction schema.')
            values = labels[0]['value']['choices']
            if len(values) != 1 or values[0] not in allowed:
                raise ValueError('Predicted cuisine is not configured in the project.')
            if any((r.get('from_name'), r.get('to_name'), r.get('type')) not in
                   [('label', 'image', 'choices'), ('comment', 'image', 'textarea')] for r in results):
                raise ValueError('Unexpected prediction field.')
        by_id[identifier] = source
    plan, seen = [], set()
    for task_id in task_ids:
        task = api.call('GET', f'/api/tasks/{task_id}/')
        if task.get('id') != task_id or task.get('project') != project_id:
            raise ValueError(f'Task {task_id} has a different task/project ID. No records created.')
        identifier = image_id(task['data'])
        if identifier not in by_id or identifier in seen:
            raise ValueError('Task IDs must cover each source image exactly once.')
        seen.add(identifier)
        if not isinstance(task.get('predictions'), list):
            raise ValueError('Server did not return task predictions; cannot check for duplicates.')
        for prediction in by_id[identifier]['predictions']:
            name = prediction['model_version']
            existing = [p for p in task['predictions'] if p.get('model_version') in
                        ({name} | set(OLD_NAMES.get(name, ())))]
            if len(existing) > 1:
                raise ValueError(f'Task {task_id} already has duplicate predictions for this AI version.')
            if existing and result_signature(existing[0]['result']) != result_signature(prediction['result']):
                raise ValueError(f'Task {task_id} has different results under the same AI version. No overwrite.')
            rename = bool(existing) and existing[0]['model_version'] != name
            if rename and not isinstance(existing[0].get('id'), int):
                raise ValueError('Server did not return the existing prediction ID needed for renaming.')
            plan.append({'task': task_id, 'image_id': identifier, 'model_version': name,
                         'result': prediction['result'], 'skip': bool(existing) and not rename,
                         'rename_id': existing[0]['id'] if rename else None})
    if seen != set(by_id):
        raise ValueError('Task IDs do not cover the five source images.')
    return project, plan


def build_annotation_plan(api, project_id, task_ids, source_tasks):
    """Use saved local results; server predictions are not required or recreated."""
    project, predictions = build_plan(api, project_id, task_ids, source_tasks)
    tasks = {task_id: api.call('GET', f'/api/tasks/{task_id}/') for task_id in task_ids}
    plan = []
    for row in predictions:
        task = tasks[row['task']]
        if (task.get('id') != row['task'] or task.get('project') != project_id
                or image_id(task['data']) != row['image_id']):
            raise ValueError('Task identity changed during validation. No annotations created.')
        name = row['model_version']
        results = deepcopy(row['result'])
        digest = hashlib.sha256(json.dumps(result_signature(results)).encode('utf-8')).hexdigest()
        comments = [r for r in results if r.get('from_name') == 'comment']
        if len(comments) > 1:
            raise ValueError('Expected at most one comment result per prediction.')
        marker = f'[AI-GENERATED | {name} | not a human judgment]'
        note = (marker + '\nFictional profile generated by the same AI; prior responses were in context.'
                '\nSource: ai_pilot_labelstudio_import.json (extended profiles).'
                f'\nSaved result SHA-256: {digest}')
        if comments:
            original = '\n'.join(comments[0]['value'].get('text', []))
            comments[0]['value'] = {'text': [note + ('\n\n' + original if original else '')]}
        else:
            results.append({'from_name': 'comment', 'to_name': 'image', 'type': 'textarea',
                            'value': {'text': [note]}})
        annotations = task.get('annotations')
        if not isinstance(annotations, list):
            raise ValueError('Server did not return annotations; cannot check for duplicates.')
        existing = []
        for annotation in annotations:
            text = '\n'.join(text for r in annotation.get('result', [])
                             if r.get('from_name') == 'comment'
                             for text in r.get('value', {}).get('text', []))
            if f'[AI-GENERATED | {name} |' in text:
                existing.append(annotation)
        if len(existing) > 1:
            raise ValueError(f'Task {row["task"]}: duplicate annotation copies for {name}; inspect manually.')
        if existing and (existing[0].get('was_cancelled')
                         or existing[0].get('ground_truth')
                         or result_signature(existing[0].get('result', [])) != result_signature(results)):
            raise ValueError(f'Task {row["task"]}: existing annotation differs or lacks the AI marker. No overwrite.')
        plan.append({**row, 'result': results, 'skip': bool(existing), 'rename_id': None})
    return project, plan


def apply_annotations(api, plan):
    created = 0
    for row in plan:
        if row['skip']:
            continue
        response = api.call('POST', f'/api/tasks/{row["task"]}/annotations/', {
            'result': row['result'], 'was_cancelled': False,
            'ground_truth': False, 'last_action': 'imported'})
        if (not isinstance(response.get('id'), int)
                or response.get('task') != row['task']
                or result_signature(response.get('result', [])) != result_signature(row['result'])):
            raise RuntimeError('Unexpected annotation response. Stop and inspect; reruns check existing copies.')
        created += 1
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', help='Server base URL; otherwise prompted.')
    parser.add_argument('--project-id', type=int, help='Numeric project ID from browser URL; otherwise prompted.')
    parser.add_argument('--task-ids', nargs='+', type=int, default=[304, 305, 306, 307, 308],
                        help='Only these original task IDs may receive records.')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--apply', action='store_true', help='Apply the validated prediction or annotation plan.')
    action.add_argument('--export', action='store_true',
                        help='Export existing tasks and predictions to pilot_tasks_export.json; no server changes.')
    parser.add_argument('--as-annotations', action='store_true',
                        help='Create marked AI annotations from saved local results; no server predictions needed.')
    parser.add_argument('--legacy-token', action='store_true', help='Use a legacy API token instead of a Personal Access Token.')
    args = parser.parse_args()
    if args.as_annotations and args.export:
        parser.error('--as-annotations and --export are separate operations.')
    if len(args.task_ids) != 5 or len(set(args.task_ids)) != 5:
        raise ValueError('Supply exactly five distinct existing task IDs.')
    sources = json.loads((FOLDER / 'ai_pilot_labelstudio_import.json').read_text(encoding='utf-8'))
    base = args.url or input('Label Studio server base URL: ').strip()
    project_id = args.project_id or int(input('Project ID from its browser URL: ').strip())
    token = os.environ.get('LSTUDIO_PT')
    if token:
        print('Using LSTUDIO_PT from this terminal environment.')
    else:
        token = getpass.getpass('Legacy API token (hidden): ' if args.legacy_token else 'Personal Access Token (hidden): ')
    api = API(base, token, legacy=args.legacy_token)
    planner = build_annotation_plan if args.as_annotations else build_plan
    project, plan = planner(api, project_id, args.task_ids, sources)
    print(f'Project: {project["title"]} (ID {project_id})')
    if args.export:
        output = FOLDER / 'pilot_tasks_export.json'
        tasks = export_tasks(api, project_id, args.task_ids, output)
        predictions = sum(len(t['predictions']) for t in tasks)
        annotations = sum(len(t['annotations']) for t in tasks)
        print(f'Exported {len(tasks)} tasks, {predictions} predictions, {annotations} annotation records.')
        print('Saved:', output)
        print('No server task, prediction or annotation records were changed.')
        return
    if args.as_annotations:
        print('Mode: AI-generated annotations from saved local results. No predictions are required or created.')
        print('Your authenticated account is the creator; each comment identifies the AI profile.')
    for row in plan:
        action = 'SKIP existing' if row['skip'] else 'RENAME existing' if row['rename_id'] is not None else 'ADD'
        print(f'{action}: task {row["task"]}, '
              f'{row["image_id"]}, {row["model_version"]}')
    if not args.apply:
        print('Preview only: no task, prediction or annotation records were changed.')
        print('If the project and task IDs are correct, rerun with --apply.')
        return
    if args.as_annotations:
        created = apply_annotations(api, plan)
        print(f'Added {created} AI-generated annotation records; skipped {len(plan) - created} existing copies.')
        print('Source predictions and existing annotations were preserved. No tasks were created or deleted.')
        print('Refresh Label Studio, then rerun with --export (without --as-annotations) to save the snapshot.')
        return
    created, renamed = 0, 0
    for row in plan:
        if row['skip']:
            continue
        if row['rename_id'] is not None:
            response = api.call('PATCH', f'/api/predictions/{row["rename_id"]}/',
                                {'model_version': row['model_version']})
            renamed += 1
        else:
            # This endpoint adds predictions only. It never imports or creates tasks.
            response = api.call('POST', '/api/predictions/', {
                'task': row['task'], 'model_version': row['model_version'], 'result': row['result']})
            created += 1
        if response.get('task') != row['task'] or response.get('model_version') != row['model_version']:
            raise RuntimeError('Unexpected server response. Stop and inspect; reruns check existing predictions.')
    print(f'Added {created}, renamed {renamed} AI predictions on existing tasks. '
          'No tasks or human annotations were created or deleted.')
    print('Refresh Label Studio. Duplicate tasks from the previous UI import have not been deleted.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit('Stopped. Rerunning checks for already-added AI records.')
    except urllib.error.HTTPError as error:
        operation = getattr(error, 'request_operation', 'an API request')
        hint = (' Copy a fresh Personal Access Token from Account & Settings. '
                'If you are using a Legacy Token, add --legacy-token.' if error.code == 401 else
                ' Check the server URL, permissions and project ID.')
        sys.exit(f'Label Studio returned HTTP {error.code} during {operation}.{hint} '
                 'No tasks were deleted. A rerun checks for records already created.')
    except (ValueError, KeyError, OSError, RuntimeError, ET.ParseError) as error:
        sys.exit(f'Error: {error}')
