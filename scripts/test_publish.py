"""Offline publication guard tests; no account, network or real APK is used."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import publish


class PublicationGuards(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.previous_cwd = Path.cwd()
        self.addCleanup(os.chdir, self.previous_cwd)
        os.chdir(self.directory.name)
        self.filename = 'FUTU-Orchard-Android-Next-1.3.2.apk'
        self.fixture = Path('fixture.apk')
        with zipfile.ZipFile(self.fixture, 'w') as archive:
            archive.writestr('AndroidManifest.xml', b'test fixture')
        self.value = {'sourceType': 'github-release', 'version': '1.3.2', 'versionCode': 10,
                      'packageName': publish.PACKAGE, 'bytes': self.fixture.stat().st_size,
                      'sha256': publish.digest(self.fixture), 'certificateSha256': publish.CERTIFICATE,
                      'notes': ['先备份，再重新安装。']}
        self.write_config()
        self.remote_files = {self.filename: self.fixture.read_bytes()}
        self.remote = {'tag_name': 'v1.3.2', 'draft': True, 'prerelease': False,
                       'html_url': f'https://github.com/{publish.REPO}/releases/tag/v1.3.2', 'assets': []}
        self.commands = []
        self.signature = 'Signer #1 certificate SHA-256 digest: ' + publish.CERTIFICATE + '\n'
        self.badging = "package: name='com.futu.orchard.next' versionCode='10' versionName='1.3.2'\nsdkVersion:'28'\n"
        self.refresh_assets()
        self.enterContext(patch.dict(os.environ, {'GITHUB_REPOSITORY': publish.REPO}))

    def write_config(self):
        Path('release.json').write_text(json.dumps(self.value), encoding='utf-8')

    def refresh_assets(self):
        self.remote['assets'] = [{'name': name, 'state': 'uploaded', 'size': len(content),
                                  'digest': 'sha256:' + publish.hashlib.sha256(content).hexdigest()}
                                 for name, content in self.remote_files.items()]

    def fake_run(self, args, capture=False, check=True):
        args = list(map(str, args))
        self.commands.append(args)
        program = Path(args[0]).name
        if program == 'gh':
            self.assertEqual(args[1], 'release')
            action = args[2]
            self.assertEqual(args[args.index('--repo') + 1], publish.REPO)
            self.assertEqual(args[3], 'v1.3.2')
            if action == 'download':
                name = args[args.index('--pattern') + 1]
                destination = Path(args[args.index('--dir') + 1]) / name
                destination.write_bytes(self.remote_files[name])
            elif action == 'upload':
                self.assertTrue(self.remote['draft'])
                path = Path(args[-1])
                self.assertNotIn(path.name, self.remote_files)
                self.assertNotIn('--clobber', args)
                self.remote_files[path.name] = path.read_bytes()
                self.refresh_assets()
            elif action == 'edit':
                self.assertTrue(self.remote['draft'])
                self.assertEqual(set(self.remote_files), {self.filename, 'latest.json', 'SHA256SUMS'})
                self.assertIn('--draft=false', args)
                self.remote['draft'] = False
            else:
                self.fail('Unexpected GitHub mutation: ' + repr(args))
        stdout = self.signature if program == 'apksigner' else self.badging if program == 'aapt2' else ''
        return subprocess.CompletedProcess(args, 0, stdout, '')

    def run_main(self):
        with patch.object(publish, 'run', side_effect=self.fake_run), \
                patch.object(publish, 'fetch_release', side_effect=lambda tag: copy.deepcopy(self.remote)), \
                contextlib.redirect_stdout(io.StringIO()):
            publish.main()

    def mutations(self):
        return [command for command in self.commands if command[0] == 'gh' and command[2] != 'download']

    def test_external_sources_and_wrong_release_identity_are_rejected(self):
        cases = [('sourceType', 'external'), ('sourceUrl', 'https://temp.sh/not-approved.apk'),
                 ('version', '1.3.0'), ('versionCode', 8), ('packageName', 'other.app'),
                 ('certificateSha256', '0' * 64), ('bytes', None), ('sha256', 'PENDING')]
        original = copy.deepcopy(self.value)
        for key, value in cases:
            with self.subTest(field=key):
                self.value = {**original, key: value}
                self.write_config()
                with self.assertRaises(ValueError):
                    publish.load_release()

    def test_same_version_change_and_version_rollback_are_rejected(self):
        for old in [{**self.value, 'sha256': '0' * 64}, {**self.value, 'versionCode': 11}]:
            with self.subTest(old=old['versionCode']):
                Path('latest.json').write_text(json.dumps({'platforms': {'android': old}}))
                with self.assertRaises(ValueError):
                    publish.load_release()

    def test_draft_is_finished_after_full_apk_verification(self):
        self.run_main()
        self.assertFalse(self.remote['draft'])
        self.assertEqual([command[2] for command in self.mutations()], ['upload', 'upload', 'edit'])
        align = next(index for index, command in enumerate(self.commands) if Path(command[0]).name == 'zipalign')
        first_upload = next(index for index, command in enumerate(self.commands) if command[:3] == ['gh', 'release', 'upload'])
        self.assertLess(align, first_upload)
        self.assertFalse(Path('latest.json').exists(), 'Only the workflow may update the root manifest')
        published = json.loads(self.remote_files['latest.json'])['platforms']['android']
        self.assertEqual(published['sha256'], self.value['sha256'])
        self.assertTrue(published['url'].startswith('https://github.com/' + publish.REPO + '/'))

    def test_published_release_rerun_does_not_upload_edit_or_need_external_source(self):
        self.run_main()
        self.commands.clear()
        self.run_main()
        self.assertEqual(self.mutations(), [])

    def test_missing_draft_or_apk_fails_before_mutation(self):
        for release in [None, {**self.remote, 'assets': []}]:
            with self.subTest(missing=release is None), patch.object(publish, 'fetch_release', return_value=release), \
                    patch.object(publish, 'run') as runner, self.assertRaises(ValueError):
                publish.main()
            runner.assert_not_called()

    def test_published_release_missing_metadata_is_not_repaired_by_overwrite(self):
        self.remote['draft'] = False
        with self.assertRaisesRegex(ValueError, 'Published release is missing an asset'):
            self.run_main()
        self.assertEqual(self.mutations(), [])

    def test_existing_metadata_mismatch_is_not_overwritten_or_published(self):
        for name in ['latest.json', 'SHA256SUMS']:
            with self.subTest(name=name):
                self.remote_files = {self.filename: self.fixture.read_bytes(), name: b'tampered\n'}
                self.refresh_assets()
                with self.assertRaisesRegex(ValueError, 'Existing release asset'):
                    self.run_main()
                self.assertEqual(self.mutations(), [])
                self.assertTrue(self.remote['draft'])

    def test_wrong_apk_hash_or_size_stops_before_any_mutation(self):
        for data in [self.fixture.read_bytes() + b'x', b'x' * self.fixture.stat().st_size]:
            with self.subTest(size=len(data)):
                self.remote_files[self.filename] = data
                self.refresh_assets()
                with self.assertRaisesRegex(ValueError, 'APK'):
                    self.run_main()
                self.assertEqual(self.mutations(), [])

    def test_only_the_single_approved_signer_is_accepted(self):
        for signature in ['Signer #1 certificate SHA-256 digest: ' + '0' * 64 + '\n',
                          self.signature + 'Signer #2 certificate SHA-256 digest: ' + publish.CERTIFICATE + '\n']:
            with self.subTest(signature=signature):
                self.signature = signature
                with self.assertRaisesRegex(ValueError, 'exactly the approved'):
                    self.run_main()
                self.assertEqual(self.mutations(), [])

    def test_wrong_package_version_or_minimum_android_stops_publication(self):
        good = self.badging
        for badging in [good.replace('com.futu.orchard.next', 'other.app'), good.replace("'10'", "'9'"),
                        good.replace("'1.3.2'", "'1.3.1'"), good.replace("'28'", "'29'")]:
            with self.subTest(badging=badging):
                self.badging = badging
                with self.assertRaises(ValueError):
                    self.run_main()
                self.assertEqual(self.mutations(), [])

    def test_lookup_lists_drafts_and_published_releases_with_exact_tag_matching(self):
        for draft in [True, False]:
            release = {**self.remote, 'draft': draft}
            result = subprocess.CompletedProcess([], 0, json.dumps([
                {**release, 'tag_name': 'v1.3.20'}, release]), '')
            with self.subTest(draft=draft), patch.object(publish, 'run', return_value=result) as runner:
                self.assertEqual(publish.fetch_release('v1.3.2'), release)
                runner.assert_called_once_with(['gh', 'api', '--method', 'GET',
                                               f'repos/{publish.REPO}/releases?per_page=100&page=1'], True, False)
        empty = subprocess.CompletedProcess([], 0, '[]', '')
        with patch.object(publish, 'run', return_value=empty):
            self.assertIsNone(publish.fetch_release('v1.3.2'))

    def test_lookup_checks_all_pages_and_rejects_duplicate_tags(self):
        first = [{'tag_name': f'v0.0.{index}', 'draft': False} for index in range(100)]
        pages = [subprocess.CompletedProcess([], 0, json.dumps(first), ''),
                 subprocess.CompletedProcess([], 0, json.dumps([self.remote]), '')]
        with patch.object(publish, 'run', side_effect=pages) as runner:
            self.assertEqual(publish.fetch_release('v1.3.2'), self.remote)
            self.assertEqual(runner.call_count, 2)
            self.assertEqual(runner.call_args_list[-1].args[0][-1],
                             f'repos/{publish.REPO}/releases?per_page=100&page=2')
        first[-1] = self.remote
        pages[0] = subprocess.CompletedProcess([], 0, json.dumps(first), '')
        with patch.object(publish, 'run', side_effect=pages) as runner, \
                self.assertRaisesRegex(ValueError, 'Multiple releases'):
            publish.fetch_release('v1.3.2')
        self.assertEqual(runner.call_count, 2, 'a first-page match does not hide a later duplicate')

    def test_lookup_fails_closed_on_access_errors_and_invalid_responses(self):
        results = [
            subprocess.CompletedProcess([], 1, '{"message":"Not Found","status":"404"}', 'HTTP 404'),
            subprocess.CompletedProcess([], 1, '{"message":"Forbidden","status":"403"}', 'HTTP 403'),
            subprocess.CompletedProcess([], 1, '', 'Connection failed'),
            subprocess.CompletedProcess([], 0, 'not-json', ''),
            subprocess.CompletedProcess([], 0, '{}', ''),
            subprocess.CompletedProcess([], 0, '[{"tag_name":"v1.3.2","draft":"false"}]', '')
        ]
        for result in results:
            with self.subTest(status=result.stdout), patch.object(publish, 'run', return_value=result), \
                    self.assertRaises((RuntimeError, ValueError)):
                publish.fetch_release('v1.3.2')


if __name__ == '__main__':
    unittest.main()
