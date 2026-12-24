"""Rebase the locked platform diff onto a stable Go patch release."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'toolchain.lock.json'
prepare = runpy.run_path(str(ROOT / 'scripts/prepare-toolchain.py'))


def fetch(url):
    headers = {'User-Agent': 'go-ohos-port-updater'}
    api = url.startswith('https://api.github.com/')
    if api:
        headers['Accept'] = 'application/vnd.github+json'
    request = urllib.request.Request(url, headers=headers)
    if api and os.environ.get('GH_TOKEN'):
        request.add_unredirected_header('Authorization', 'Bearer ' + os.environ['GH_TOKEN'])
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def discover(lock):
    prefix, current = lock['go_tag'].rsplit('.', 1)
    releases = {int(r['version'].split('.')[-1]): r for r in fetch('https://go.dev/dl/?mode=json&include=all')
                if r['stable'] and re.fullmatch(re.escape(prefix) + r'\.\d+', r['version'])}
    latest = max(releases)
    if latest <= int(current):
        return False
    release = releases[latest]
    tag = release['version']
    ref = fetch('https://api.github.com/repos/golang/go/git/ref/tags/' + tag)['object']
    if ref['type'] != 'commit' or not re.fullmatch('[0-9a-f]{40}', ref['sha']):
        raise ValueError('unexpected Go tag')
    lock.update(go_tag=tag, go_commit=ref['sha'])
    for key, suffix in [('source', '.src.tar.gz'), ('bootstrap_linux_amd64', '.linux-amd64.tar.gz')]:
        name = tag + suffix
        asset, = [f for f in release['files'] if f['filename'] == name]
        if not re.fullmatch('[0-9a-f]{64}', asset['sha256']):
            raise ValueError(name)
        lock[key] = dict(sha256=asset['sha256'], url='https://go.dev/dl/' + name)
    return True


def relocate(diff, root, files):
    lines = diff.splitlines(keepends=True)
    i = 0
    seen = set()
    while i < len(lines):
        old, new = lines[i:i+2]
        name = new.removeprefix(b'+++ b/').rstrip().decode()
        if name not in files or name in seen or old not in (b'--- /dev/null\n', b'--- a/' + name.encode() + b'\n'):
            raise ValueError(name)
        seen.add(name)
        path = root / name
        exists = path.is_file()
        if exists != (old != b'--- /dev/null\n'):
            raise ValueError(name)
        source = path.read_bytes() if exists else b''
        original = source.splitlines(keepends=True)
        result = []
        cursor = 0
        i += 2
        while i < len(lines) and lines[i].startswith(b'@@'):
            header = i
            match = re.fullmatch(rb'@@ -\d+,(\d+) \+\d+,(\d+) @@\n', lines[i])
            a, b = map(int, match.groups())
            i += 1
            before, after = [], []
            while len(before) < a or len(after) < b:
                line = lines[i]
                i += 1
                if line[:1] in (b' ', b'-'):
                    before.append(line[1:])
                if line[:1] in (b' ', b'+'):
                    after.append(line[1:])
            if len(before) != a or len(after) != b or exists != bool(a):
                raise ValueError(name)
            # Repeated fragments are anchored only by an identical whole-file digest.
            candidates = range(len(original)-a+1)
            if exists and hashlib.sha256(source).hexdigest() == files[name]['before']:
                candidates = [int(lines[header].split(b',')[0][4:])-1]
            hits = [j for j in candidates if original[j:j+a] == before]
            if len(hits) != 1 or hits[0] < cursor:
                raise ValueError(f'{name}:{header+1}: expected unique ordered context, got {hits}')
            start, = hits
            result.extend(original[cursor:start])
            lines[header] = f'@@ -{start+bool(a)},{a} +{len(result)+bool(b)},{b} @@\n'.encode()
            result.extend(after)
            cursor = start+a
        result.extend(original[cursor:])
        files[name] = dict(before=hashlib.sha256(source).hexdigest() if exists else None,
                           after=hashlib.sha256(b''.join(result)).hexdigest())
    if seen != set(files):
        raise ValueError('patch file set changed')
    return b''.join(lines)


def migrate(lock, root):
    platform = lock['platform']
    previous = ROOT / 'patches' / platform['patch']
    if prepare['digest'](previous) != platform['patch_sha256']:
        raise ValueError('unexpected base patch')
    patch = previous.with_name(f"ohos-{lock['go_tag']}-platform.patch")
    patch.write_bytes(relocate(previous.read_bytes(), root, platform['files']))
    platform.update(patch=patch.name, patch_sha256=prepare['digest'](patch))
    # Independently replay against untouched source; no whitespace fixes or fuzz.
    prepare['verify_files'](root, platform['files'], 'before')
    subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=nowarn', str(patch)],
                   cwd=root, check=True)
    prepare['verify_files'](root, platform['files'], 'after')
    LOCK.write_bytes((json.dumps(lock, indent=2) + '\n').encode())


if __name__ == '__main__':
    lock = json.loads(LOCK.read_bytes())
    if discover(lock):
        with tempfile.TemporaryDirectory() as work:
            migrate(lock, prepare['unpack'](Path(work), 'go', lock['source']))
