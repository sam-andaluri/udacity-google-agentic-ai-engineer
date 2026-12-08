"""Send A2A requests and preserve raw, CSV, and readable evaluation evidence."""
import argparse
import csv
import json
from contextlib import ExitStack
from pathlib import Path
import sys
import time
from uuid import uuid4

import requests


def response_text(data):
    result = data.get('result', {})
    if 'error' in data:
        return 'ERROR: ' + json.dumps(data['error'])
    if result.get('kind') == 'message':
        parts = result.get('parts', [])
    else:
        parts = [part for artifact in result.get('artifacts', []) for part in artifact.get('parts', [])]
        if not parts:
            parts = result.get('status', {}).get('message', {}).get('parts', [])
    return '\n'.join(part['text'] for part in parts if part.get('kind') == 'text') or 'ERROR: No text response'


def send(url, prompt, message=None, context=None, task=None, request_id=None):
    message = message or uuid4().hex
    body = {'role': 'user', 'messageId': message, 'parts': [{'kind': 'text', 'text': prompt}]}
    if context:
        body['contextId'] = context
    if task:
        body['taskId'] = task
    response = requests.post(url, json={'jsonrpc': '2.0', 'id': request_id or message, 'method': 'message/send',
                                      'params': {'message': body}}, timeout=1200)
    response.raise_for_status()
    return response.json()


def failed_response(data):
    """Count failed A2A tasks and unavailable assessments as failures."""
    text = response_text(data)
    state = data.get('result', {}).get('status', {}).get('state')
    return ('error' in data or state in {'failed', 'canceled', 'rejected'}
            or text.startswith('ERROR:') or 'RESOURCE_EXHAUSTED' in text
            or 'cannot assess your loan request right now' in text)


def retryable_response(data):
    """Retry only quota errors and the workflow's unavailable response."""
    text = response_text(data)
    return ('RESOURCE_EXHAUSTED' in text or '"code": 429' in text
            or 'cannot assess your loan request right now' in text)


def send_recorded(url, prompt, message, context, task, retries, retry_delay, journal):
    """Retain every attempt. Required result files contain the final attempt."""
    for attempt in range(retries + 1):
        attempt_id = message if attempt == 0 else f'{message}-retry-{attempt}'
        try:
            data = send(url, prompt, attempt_id, context, task, request_id=message)
        except requests.RequestException as exc:
            data = {'jsonrpc': '2.0', 'id': message, 'error': {'message': type(exc).__name__}}
        if journal:
            journal.write(json.dumps({'message_id': message, 'request_message_id': attempt_id,
                                      'attempt': attempt + 1, 'response': data}) + '\n')
            journal.flush()
        if attempt == retries or not retryable_response(data):
            return data
        print(f'Retrying {message} after quota/unavailable response in {retry_delay:g}s', file=sys.stderr)
        remaining = retry_delay
        while remaining > 0:
            interval = min(remaining, 30)
            time.sleep(interval)
            remaining -= interval


def write_result(handles, data, message, prompt, thread, url):
    if 'json' in handles:
        handles['json'].write(json.dumps(data) + '\n')
    if 'csv' in handles:
        csv.writer(handles['csv']).writerow([message, response_text(data)])
    if 'txt' in handles:
        handles['txt'].write(f'Thread ID: {thread}\nURL: {url}\nMessage ID: {message}\nPrompt:\n{prompt}\n\nResponse:\n{response_text(data)}\n\n')
    for handle in handles.values():
        handle.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--card', action='store_true')
    mode.add_argument('--prompt')
    mode.add_argument('--in', dest='infile')
    parser.add_argument('--out')
    parser.add_argument('--context')
    parser.add_argument('--task')
    parser.add_argument('--message')
    parser.add_argument('--format', nargs='+', choices=['json', 'csv', 'txt'])
    parser.add_argument('--base-url', help='Override the host/port in scenario URLs, retaining /a2a/name.')
    parser.add_argument('--delay-seconds', type=float, default=0, help='Delay between scenario messages.')
    parser.add_argument('--retry-count', type=int, default=0, help='Retry quota or unavailable responses this many times.')
    parser.add_argument('--retry-delay', type=float, default=65, help='Seconds before each quota/unavailable retry.')
    parser.add_argument('--attempt-log', help='JSON-lines file that retains every scenario attempt.')
    args = parser.parse_args()
    if min(args.delay_seconds, args.retry_delay, args.retry_count) < 0:
        parser.error('Delay and retry values must be nonnegative')
    if not args.infile and not args.url:
        parser.error('--url is required with --card or --prompt')
    formats = args.format or (['json', 'csv', 'txt'] if args.out and args.out != '-' else ['json'])
    errors = 0
    with ExitStack() as stack:
        journal = None
        if args.attempt_log:
            log_path = Path(args.attempt_log)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            journal = stack.enter_context(log_path.open('w', encoding='utf-8'))
        handles = {}
        for fmt in formats:
            if not args.out or args.out == '-':
                handles[fmt] = sys.stdout
            else:
                path = Path(args.out + '.' + fmt if len(formats) > 1 else args.out)
                path.parent.mkdir(parents=True, exist_ok=True)
                handles[fmt] = stack.enter_context(path.open('w', newline='', encoding='utf-8'))
        try:
            if args.card:
                url = args.url.rstrip('/')
                if not url.endswith('/.well-known/agent-card.json'):
                    url += '/.well-known/agent-card.json'
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                data = response.json()
                for handle in handles.values():
                    handle.write(json.dumps(data, indent=2) + '\n')
            elif args.prompt:
                data = send(args.url, args.prompt, args.message, args.context, args.task)
                write_result(handles, data, args.message or data.get('id'), args.prompt, args.context, args.url)
                errors += failed_response(data)
            else:
                source = sys.stdin if args.infile == '-' else stack.enter_context(open(args.infile, newline=''))
                contexts = {}
                first = True
                for row in csv.reader(source):
                    if len(row) < 2:
                        continue
                    url, prompt = row[:2]
                    message = row[2] if len(row) > 2 and row[2] else uuid4().hex
                    task = row[3] if len(row) > 3 else None
                    thread = row[4] if len(row) > 4 and row[4] else message
                    if args.base_url:
                        url = args.base_url.rstrip('/') + '/a2a/' + url.rstrip('/').split('/')[-1]
                    key = (url, thread)
                    if not first and args.delay_seconds:
                        time.sleep(min(args.delay_seconds, 60))
                        remaining = args.delay_seconds - 60
                        while remaining > 0:
                            time.sleep(min(remaining, 60))
                            remaining -= 60
                    first = False
                    print(f'Running {message} ({thread})', file=sys.stderr)
                    # Initial contexts belong to the server. Keep its returned ID
                    # for the next row in the same logical scenario thread.
                    data = send_recorded(url, prompt, message, contexts.get(key), task or None,
                                         args.retry_count, args.retry_delay, journal)
                    context = data.get('result', {}).get('contextId')
                    if context:
                        contexts[key] = context
                    write_result(handles, data, message, prompt, thread, url)
                    errors += failed_response(data)
        except requests.RequestException as exc:
            print(f'Request failed: {type(exc).__name__}', file=sys.stderr)
            return 1
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
