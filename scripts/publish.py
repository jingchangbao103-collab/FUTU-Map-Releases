#!/usr/bin/env python3
"""Publish an existing signed APK only after exact identity and integrity checks."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

REPO = 'jingchangbao103-collab/FUTU-Map-Releases'
PACKAGE = 'com.futu.orchard.next'
SOURCE = 'https://futu-download.8-215-103-233.sslip.io/releases/next/'
CERTIFICATE = '2171d304e5e3434a1fe4297b83816cd9e1caefee84a4ebc8a2017a8564516310'


def run(args, capture=False, check=True):
    return subprocess.run([str(x) for x in args], check=check, text=True,
                          capture_output=capture)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load_release():
    value = json.loads(Path('release.json').read_text())
    version = value['version']
    assert re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', version)
    filename = 'FUTU-Orchard-Android-Next-' + version + '.apk'
    assert value['packageName'] == PACKAGE
    assert value['sourceUrl'] == SOURCE + filename
    assert type(value['versionCode']) is int and 0 < value['versionCode'] < 2147483648
    assert type(value['bytes']) is int and 0 < value['bytes'] <= 512 * 1024 * 1024
    assert re.fullmatch(r'[a-f0-9]{64}', value['sha256'])
    assert value['certificateSha256'] == CERTIFICATE
    assert isinstance(value['notes'], list) and all(isinstance(n, str) for n in value['notes'])
    existing = Path('latest.json')
    if existing.exists():
        old = json.loads(existing.read_text())['platforms']['android']
        assert value['versionCode'] >= old['versionCode'], 'Refusing to lower the published version'
        if value['versionCode'] == old['versionCode']:
            assert value['sha256'] == old['sha256'], 'Do not replace an existing version with different bytes'
    return value, filename


def main():
    assert os.environ.get('GITHUB_REPOSITORY', REPO) == REPO
    value, filename = load_release()
    output = Path('out')
    output.mkdir(exist_ok=True)
    apk = output / filename
    run(['curl', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
         '--retry', '3', '--connect-timeout', '20', '--max-time', '600',
         '--output', apk, value['sourceUrl']])
    assert apk.stat().st_size == value['bytes'], 'APK length differs from approved release'
    assert digest(apk) == value['sha256'], 'APK SHA-256 differs from approved release'
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None, 'APK ZIP integrity check failed'

    sdk = Path(os.environ.get('ANDROID_HOME', '/usr/local/lib/android/sdk'))
    tools = sdk / 'build-tools' / '35.0.0'
    if not (tools / 'apksigner').is_file():
        run([sdk / 'cmdline-tools/latest/bin/sdkmanager', 'build-tools;35.0.0'])
    signature = run([tools / 'apksigner', 'verify', '--verbose', '--print-certs', apk], True).stdout
    certificates = re.findall(r'^Signer #[0-9]+ certificate SHA-256 digest: ([a-f0-9]{64})$', signature, re.M)
    assert certificates == [CERTIFICATE], 'APK must retain the original Next release signer'
    badging = run([tools / 'aapt2', 'dump', 'badging', apk], True).stdout
    identity = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'", badging, re.M)
    assert identity and identity.groups() == (PACKAGE, str(value['versionCode']), value['version'])
    assert "minSdkVersion:'28'" in badging
    run([tools / 'zipalign', '-c', '-P', '16', '4', apk])

    tag = 'v' + value['version']
    manifest = {'schema': 'FUTU_APP_RELEASE_V1', 'version': value['version'],
                'notes': value['notes'], 'platforms': {'android': {
                    'available': True, 'version': value['version'], 'versionCode': value['versionCode'],
                    'packageName': PACKAGE, 'url': f'https://github.com/{REPO}/releases/download/{tag}/{filename}',
                    'bytes': value['bytes'], 'sha256': value['sha256']}}}
    (output / 'latest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    (output / 'SHA256SUMS').write_text(value['sha256'] + '  ' + filename + '\n')
    notes = output / 'release-notes.md'
    notes.write_text('# FUTU 果园新版 ' + value['version'] + '\n\n' +
                     '\n'.join('- ' + n for n in value['notes']) +
                     '\n\nAndroid 9 及以上；包名 `' + PACKAGE + '`。\n\n' +
                     '已校验原始文件大小、SHA-256、包名、版本编号、原签名证书及安装包对齐。' +
                     '未把这些文件检查等同于真实手机功能验收。\n\n' +
                     'Salinan pemulihan versi 1.3.0. Jangan hapus aplikasi atau data lama. ' +
                     'Jika versi di ponsel sudah 1.3.1 atau lebih baru, tunggu paket pembaruan berikutnya.\n')
    found = run(['gh', 'release', 'view', tag, '--repo', REPO, '--json', 'isDraft,tagName'], True, False)
    if found.returncode == 0:
        # Verify an existing upload instead of overwriting an immutable version.
        with tempfile.TemporaryDirectory() as tmp:
            run(['gh', 'release', 'download', tag, '--repo', REPO, '--dir', tmp,
                 '--pattern', filename, '--pattern', 'latest.json', '--pattern', 'SHA256SUMS'])
            for name in (filename, 'latest.json', 'SHA256SUMS'):
                assert digest(Path(tmp) / name) == digest(output / name), 'Existing release asset differs: ' + name
        if json.loads(found.stdout)['isDraft']:
            run(['gh', 'release', 'edit', tag, '--repo', REPO, '--draft=false', '--latest'])
    else:
        run(['gh', 'release', 'create', tag, '--repo', REPO, '--draft',
             '--target', os.environ['GITHUB_SHA'], '--title', 'FUTU 果园新版 ' + value['version'] + '（原包恢复）',
             '--notes-file', notes, apk, output / 'latest.json', output / 'SHA256SUMS'])
        run(['gh', 'release', 'edit', tag, '--repo', REPO, '--draft=false', '--latest'])
    confirmed = json.loads(run(['gh', 'release', 'view', tag, '--repo', REPO,
                               '--json', 'isDraft,tagName,url'], True).stdout)
    assert not confirmed['isDraft'] and confirmed['tagName'] == tag
    print(json.dumps({'release': confirmed['url'], 'sha256': value['sha256'],
                      'bytes': value['bytes'], 'certificateSha256': CERTIFICATE}, indent=2))


if __name__ == '__main__':
    main()
