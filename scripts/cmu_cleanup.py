"""Retire only superseded, verified correspondence JSON after seven days."""

from hashlib import sha256
import json
import re
import stat
import time

from correspondence.storage import atomic_json
from scripts.cmu_data import ASSET, checked, inventory
from scripts.cmu_reader import DIRECTORY

RETENTION = 7 * 86400


def retirement_plan(previous, active, pending, now):
    waiting = {key: since for key, since in pending.items() if key not in active}
    for key in set(previous) - active:
        waiting.setdefault(key, now)
    if any(not re.fullmatch(ASSET, key) for key in waiting):
        raise ValueError('Unexpected path in the archive retirement list')
    return waiting, sorted(key for key, since in waiting.items() if now - since >= RETENTION)


def require_manifest(sftp, root, payload):
    path = root + '/manifest.json'
    if not stat.S_ISREG(sftp.lstat(path).st_mode) or sftp.normalize(path) != path:
        raise ValueError('Invalid hosted correspondence manifest')
    with sftp.open(path, 'rb') as stream:
        if stream.read(len(payload) + 1) != payload:
            raise ValueError('Hosted manifest changed before archive cleanup')


def remove_retired(sftp, root, due, payload):
    require_manifest(sftp, root, payload)
    for i, name in enumerate(due):
        path = root + '/' + name
        if not re.fullmatch(ASSET, name) or sftp.normalize(path.rsplit('/', 1)[0]) != path.rsplit('/', 1)[0]:
            raise ValueError('Unsafe archive cleanup path')
        try:
            before = sftp.lstat(path)
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(before.st_mode) or sftp.normalize(path) != path:
            raise ValueError(f'Unexpected hosted archive file: {name}')
        with sftp.open(path, 'rb') as stream:
            digest = sha256()
            while block := stream.read(65536):
                digest.update(block)
        after = sftp.lstat(path)
        if (digest.hexdigest() != name[-69:-5] or not stat.S_ISREG(after.st_mode)
                or (after.st_size, after.st_mtime) != (before.st_size, before.st_mtime)):
            raise ValueError(f'Changed archive file: {name}')
        if i % 20 == 0:
            require_manifest(sftp, root, payload)
        sftp.remove(path)


def maintain(work, archive, previous, verified, *, publish):
    payload = (archive / 'manifest.json').read_bytes()
    if sha256(payload).hexdigest() != verified['manifest_sha256']:
        raise ValueError('Staged manifest differs from verified release')
    manifest = json.loads(payload)
    directory = checked(archive, manifest['directory'])
    rows = [row for name in directory['browse'] for row in checked(archive, name)]
    active = inventory(manifest, directory, rows)
    if active != set(verified['files']) or len(rows) != manifest['records']:
        raise ValueError('Incomplete verified release inventory')
    ledger = work / 'source' / 'retired-archive-data.json'
    pending = json.loads(ledger.read_bytes()) if ledger.exists() else {}
    waiting, due = retirement_plan(previous.get('files', ()), active, pending, time.time())
    atomic_json(ledger, waiting)
    if not publish or not due:
        return

    import birds_backup_sftp as host
    with host.connect() as client, client.open_sftp() as sftp:
        sftp.get_channel().settimeout(90)
        root = host.checked_root(sftp) + '/' + DIRECTORY
        if not stat.S_ISDIR(sftp.lstat(root).st_mode) or sftp.normalize(root) != root:
            raise ValueError('Invalid hosted correspondence directory')
        remove_retired(sftp, root, due, payload)
    for key in due:
        local = archive / key
        if local.exists():
            if local.resolve() != archive.resolve() / key or sha256(local.read_bytes()).hexdigest() != key[-69:-5]:
                raise ValueError(f'Changed local archive file: {key}')
            local.unlink()
        del waiting[key]
    atomic_json(ledger, waiting)
    print(f'Retired {len(due)} superseded archive JSON files.')
