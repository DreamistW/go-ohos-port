"""Annotate the two legacy releases without replacing their original notes."""
import json
import subprocess


def api(path, data=None):
    args = ['gh', 'api', 'repos/DreamistW/go-ohos-port/releases/' + path]
    if data is not None:
        args.extend(['--method', 'PATCH', '--input', '-'])
    return json.loads(subprocess.check_output(args, input=json.dumps(data).encode() if data else None))


latest = api('latest')['id']
for tag, expected in [('v0.1.0', 'go1.27.3'), ('v0.2.0', 'go1.27.5')]:
    lock = subprocess.check_output(['git', 'show', f'refs/tags/{tag}:toolchain.lock.json'])
    go = json.loads(lock)['go_tag']
    release = api('tags/' + tag)
    if go != expected or release['tag_name'] != tag or release['draft']:
        raise ValueError(tag)
    title = f'Go {go[2:]} for OpenHarmony · {tag}'
    prefix = f'基于 Go {go[2:]}（{go}）。'
    body = release['body'] or ''
    if not body.startswith(prefix):
        body = prefix + '\n\n' + body
    if release['name'] != title or release['body'] != body:
        api(str(release['id']), {'name': title, 'body': body})
    result = api('tags/' + tag)
    if result['name'] != title or result['body'] != body or api('latest')['id'] != latest:
        raise RuntimeError(tag)
