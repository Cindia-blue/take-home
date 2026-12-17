import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from composer.artifacts import build, verify, ArtifactError

M = dict(kind='task', name='sample', version='v1', compatibility='test-v1', entrypoint=['/bin/sh'])

class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.src = self.base/'src'; self.src.mkdir()
        (self.src/'file').write_text('input')
        self.state = self.base/'state'

    def fake_tool(self, argv, **kwargs):
        if argv[0] == 'mkfs.erofs':
            root = Path(argv[-1]); Path(argv[-2]).write_bytes((root/'file').read_bytes() + (root/'.composer-artifact.json').read_bytes())
        import subprocess
        return subprocess.CompletedProcess(argv, 0, 'mock tool output', '')

    def test_roundtrip_and_content_change(self):
        with patch('composer.artifacts.subprocess.run', side_effect=self.fake_tool):
            a = build(self.src, M, self.state)
            self.assertEqual(verify(a['digest'], self.state), a)
            b = build(self.src, dict(M, version='v2'), self.state)
            self.assertNotEqual(a['digest'], b['digest'])
        blob = self.state/'blobs/sha256'/(a['digest']+'.erofs')
        blob.chmod(0o644); blob.write_bytes(b'corrupt')
        with self.assertRaises(ArtifactError): verify(a['digest'], self.state)

    def test_staging_preserves_owner_mode_without_following_links(self):
        import os
        (self.src/'relative').symlink_to('file')
        os.chmod(self.src/'file', 0o640)
        observed = []
        def tool(argv, **kwargs):
            if argv[0] == 'mkfs.erofs':
                root = Path(argv[-1])
                observed.append((root/'file').stat().st_mode & 0o777)
                self.assertTrue((root/'relative').is_symlink())
            return self.fake_tool(argv, **kwargs)
        with patch('composer.artifacts.os.chown') as chown, patch('composer.artifacts.subprocess.run', side_effect=tool):
            a = build(self.src, M, self.state)
            source_info = (self.src/'file').lstat()
            calls = [c for c in chown.call_args_list if c.args[0].name == 'file']
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0].args[1:], (source_info.st_uid, source_info.st_gid))
            self.assertEqual(calls[0].kwargs, {'follow_symlinks': False})
            self.assertEqual(observed, [0o640])
            self.assertEqual(verify(a['digest'], self.state)['size_bytes'], (self.state/'blobs/sha256'/(a['digest']+'.erofs')).stat().st_size)
        with self.assertRaises(ArtifactError): build(self.src, M, self.src/'nested-state')

    def test_reject_escape_and_malformed(self):
        for digest in ['../escape', 'z'*64]:
            with self.assertRaises(ArtifactError): verify(digest, self.state)
        (self.src/'escape').symlink_to('../outside')
        with self.assertRaises(ArtifactError): build(self.src, M, self.state)

    def test_no_overwrite_and_invalid_manifest(self):
        with patch('composer.artifacts.subprocess.run', side_effect=self.fake_tool):
            a = build(self.src, M, self.state)
            inode = (self.state/'blobs/sha256'/(a['digest']+'.erofs')).stat().st_ino
            self.assertEqual(build(self.src, M, self.state), a)
            self.assertEqual((self.state/'blobs/sha256'/(a['digest']+'.erofs')).stat().st_ino, inode)
        with self.assertRaises(ArtifactError): build(self.src, dict(M, kind='unknown'), self.state)
        with self.assertRaises(FileNotFoundError): verify('0'*64, self.state)

if __name__ == '__main__': unittest.main()
