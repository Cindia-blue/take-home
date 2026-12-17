"""Trusted-directory EROFS builder and immutable, digest-verified local CAS."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
from .policy import POLICY,inventory,digest as inventory_digest,metadata_policy


class ArtifactError(ValueError):
    pass


def _hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _regular(p):
    if not stat.S_ISREG(p.lstat().st_mode):
        raise ArtifactError(f'not a regular file: {p}')


def _manifest(value):
    m = dict(value) if isinstance(value, dict) else json.loads(Path(value).read_text())
    if m.get('kind') not in ('task', 'harness'):
        raise ArtifactError('kind must be task or harness')
    for key in ('name', 'version', 'compatibility'):
        if not isinstance(m.get(key), str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}', m[key]):
            raise ArtifactError(f'invalid {key}')
    argv = m.get('entrypoint')
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a and '\0' not in a for a in argv):
        raise ArtifactError('entrypoint must be nonempty argv')
    return {key: m[key] for key in ('kind', 'name', 'version', 'compatibility', 'entrypoint')}


def _dirs(state):
    state = Path(state)
    if state.is_symlink():
        raise ArtifactError('symlink state directory')
    for p in (state / 'blobs', state / 'blobs/sha256', state / 'manifests'):
        if p.is_symlink():
            raise ArtifactError(f'symlink CAS path: {p}')
        p.mkdir(parents=True, exist_ok=True)
    return state


def _publish(temp, target):
    # Same-filesystem hardlink publishes without replacing an existing inode.
    with open(temp, 'rb') as f:
        os.fsync(f.fileno())
    try:
        os.link(temp, target)
    except FileExistsError:
        _regular(target)
        if _hash(temp) != _hash(target):
            raise ArtifactError(f'conflicting immutable CAS entry: {target}')
    fd = os.open(target.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _tool(argv, state):
    result = subprocess.run(argv, capture_output=True, text=True)
    row = {'argv': argv, 'exit_code': result.returncode,
           'stdout': result.stdout, 'stderr': result.stderr}
    # Per-build journals avoid cross-process interleaving of large records.
    with open(state / ('build-event-' + os.urandom(8).hex() + '.json'), 'x') as f:
        json.dump(row, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, argv, result.stdout, result.stderr)


def build(source, manifest, state_dir):
    source = Path(source).resolve(strict=True)
    if not source.is_dir():
        raise ArtifactError('source must be a directory')
    m = _manifest(manifest)
    try:
        entries = inventory(source, m['kind'])
    except ValueError as e:
        raise ArtifactError(str(e)) from e
    m.update(inventory_policy=POLICY, inventory_sha256=inventory_digest(entries), inventory=entries)
    state = _dirs(state_dir).resolve()
    if source == state or source in state.parents:
        raise ArtifactError('state directory must not be inside source')
    # Never dereference source links: absolute links are guest-root paths. Relative
    # escapes are rejected; symlink targets are never followed by this copy pass.
    for p in source.rglob('*'):
        mode = p.lstat().st_mode
        if stat.S_ISLNK(mode):
            target = os.readlink(p)
            if not target.startswith('/'):
                normalized = os.path.normpath(str(p.parent.relative_to(source) / target))
                if normalized == '..' or normalized.startswith('../'):
                    raise ArtifactError(f'symlink escapes source: {p}')
        elif not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise ArtifactError(f'unsupported special source file: {p}')
    with tempfile.TemporaryDirectory(prefix='build-', dir=state) as tmp:
        tmp = Path(tmp)
        root = tmp / 'root'
        shutil.copytree(source, root, symlinks=True)
        # copytree preserves modes but not ownership. Never follow guest links.
        for original in [source, *source.rglob('*')]:
            staged = root / original.relative_to(source)
            info = original.lstat()
            os.chown(staged, info.st_uid, info.st_gid, follow_symlinks=False)
            if not stat.S_ISLNK(info.st_mode):
                os.chmod(staged, stat.S_IMODE(info.st_mode), follow_symlinks=False)
        marker = root / '.composer-artifact.json'
        if marker.exists() or marker.is_symlink():
            raise ArtifactError('reserved source marker')
        marker.write_text(json.dumps({k:v for k,v in m.items() if k!='inventory'}, sort_keys=True, separators=(',', ':')) + '\n')
        image = tmp / 'image.erofs'
        _tool(['mkfs.erofs', '-T0', '-U00000000-0000-0000-0000-000000000000', str(image), str(root)], state)
        _tool(['fsck.erofs', str(image)], state)
        digest = _hash(image)
        metadata = dict(m, digest=digest, size_bytes=image.stat().st_size)
        image.chmod(0o444)
        _publish(image, state / 'blobs/sha256' / (digest + '.erofs'))
        meta = tmp / 'manifest.json'
        meta.write_text(json.dumps(metadata, sort_keys=True, indent=2) + '\n')
        meta.chmod(0o444)
        _publish(meta, state / 'manifests' / (digest + '.json'))
    return verify(digest, state)


def verify(digest, state_dir):
    if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
        raise ArtifactError('invalid SHA256 digest')
    state = _dirs(state_dir)
    image = state / 'blobs/sha256' / (digest + '.erofs')
    meta = state / 'manifests' / (digest + '.json')
    _regular(image)
    _regular(meta)
    m = json.loads(meta.read_text())
    _manifest(m)
    try: metadata_policy(m)
    except ValueError as e: raise ArtifactError(str(e)) from e
    if m.get('digest') != digest or image.stat().st_size != m.get('size_bytes') or _hash(image) != digest:
        raise ArtifactError('artifact digest/size mismatch')
    # Metadata is trusted root-owned catalog material; embedded marker binds it
    # to image bytes at construction. This is not publisher authentication.
    return m
