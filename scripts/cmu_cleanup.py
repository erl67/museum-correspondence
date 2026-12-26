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
CHECKPOINT = 20
AUTO_SECONDS = 10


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


def remove_retired(sftp, root, due, payload, *, deadline=None):
    """Return the number processed, including files removed before an interruption."""
    require_manifest(sftp, root, payload)
    removed = 0
    for i, name in enumerate(due):
        if deadline is not None and time.monotonic() >= deadline:
            return i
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
        if removed % CHECKPOINT == 0:
            require_manifest(sftp, root, payload)
        sftp.remove(path)
        removed += 1
    return len(due)


def retirement_queue(work, archive, previous, verified):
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
    if waiting != pending:
        atomic_json(ledger, waiting)
    return payload, ledger, waiting, due


def checkpoint(archive, ledger, waiting, processed):
    for key in processed:
        local = archive / key
        if local.exists():
            if local.resolve() != archive.resolve() / key or sha256(local.read_bytes()).hexdigest() != key[-69:-5]:
                raise ValueError(f'Changed local archive file: {key}')
            local.unlink()
        del waiting[key]
    atomic_json(ledger, waiting)


def maintain(work, archive, previous, verified, *, publish, automatic=False):
    """Record retirements locally. Only the cleanup process enables hosted removals."""
    payload, ledger, waiting, due = retirement_queue(work, archive, previous, verified)
    if not publish:
        return len(due)
    if not due:
        print('No superseded archive JSON files are due for cleanup.', flush=True)
        return

    print(f'Connecting over SFTP for archive cleanup ({len(due):,} due).', flush=True)
    deadline = time.monotonic() + AUTO_SECONDS if automatic else None
    import birds_backup_sftp as host
    with host.connect() as client, client.open_sftp() as sftp:
        sftp.get_channel().settimeout(90)
        root = host.checked_root(sftp) + '/' + DIRECTORY
        if not stat.S_ISDIR(sftp.lstat(root).st_mode) or sftp.normalize(root) != root:
            raise ValueError('Invalid hosted correspondence directory')
        done = 0
        while done < len(due) and (deadline is None or time.monotonic() < deadline):
            batch = due[done:done + CHECKPOINT]
            count = remove_retired(sftp, root, batch, payload, deadline=deadline)
            if not count:
                break
            checkpoint(archive, ledger, waiting, batch[:count])
            done += count
            print(f'Archive cleanup saved progress for {done:,} of {len(due):,}.', flush=True)
    if done < len(due):
        print(f'Cleanup paused with {len(due) - done:,} remaining. Run -Cleanup to finish without republishing.',
              flush=True)
    else:
        print('Archive cleanup complete.', flush=True)
