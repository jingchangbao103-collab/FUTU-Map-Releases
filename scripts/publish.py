#!/usr/bin/env python3
"""Verify the approved signed APK, finish a draft, then publish it once."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

REPO = 'jingchangbao103-collab/FUTU-Map-Releases'
PACKAGE = 'com.futu.orchard.next'
VERSION = '1.3.2'
VERSION_CODE = 10
CERTIFICATE = '0b1ba8fce2bcf784cb8aca188b24bf0032a4e0667dc8b9b23a28330028919058'


def require(condition, message):
    if not condition:
        raise ValueError(message)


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
    value = json.loads(Path('release.json').read_text(encoding='utf-8'))
    require(value.get('sourceType') == 'github-release' and not value.get('sourceUrl'),
            'Only an existing APK asset in this GitHub repository is an approved source')
    require(value['version'] == VERSION and value['versionCode'] == VERSION_CODE,
            'Only the approved version 1.3.2 / code 10 may be published by this revision')
    require(type(value['versionCode']) is int, 'versionCode must be an integer')
    require(value['packageName'] == PACKAGE, 'Unexpected Android package')
    require(type(value['bytes']) is int and 0 < value['bytes'] <= 512 * 1024 * 1024,
            'Set bytes to the verified final signed APK size')
    require(isinstance(value['sha256'], str) and re.fullmatch(r'[a-f0-9]{64}', value['sha256']),
            'Set sha256 to the verified final signed APK hash')
    require(value['certificateSha256'] == CERTIFICATE, 'Unexpected signing certificate')
    require(isinstance(value['notes'], list) and value['notes'] and
            all(isinstance(n, str) and n.strip() for n in value['notes']), 'Release notes are required')
    existing = Path('latest.json')
    if existing.exists():
        old = json.loads(existing.read_text(encoding='utf-8'))['platforms']['android']
        require(value['versionCode'] >= old['versionCode'], 'Refusing to lower the published version')
        if value['versionCode'] == old['versionCode']:
            require((value['version'], value['packageName'], value['bytes'], value['sha256']) ==
                    (old['version'], old['packageName'], old['bytes'], old['sha256']),
                    'Do not replace an existing version with different identity or bytes')
    return value, 'FUTU-Orchard-Android-Next-' + value['version'] + '.apk'


def fetch_release(tag):
    # The tag endpoint only returns published releases. Repository release lists
    # include drafts for this workflow's contents-write token.
    matches = []
    page = 1
    while True:
        result = run(['gh', 'api', '--method', 'GET',
                      f'repos/{REPO}/releases?per_page=100&page={page}'], True, False)
        if result.returncode:
            # A 404 here means the repository/list is inaccessible, not that the
            # requested version is absent. Never treat access failures as empty.
            raise RuntimeError('GitHub release lookup failed: ' + result.stderr.strip())
        try:
            values = json.loads(result.stdout)
        except (ValueError, TypeError) as error:
            raise RuntimeError('Could not read the GitHub release list') from error
        require(isinstance(values, list) and len(values) <= 100,
                'GitHub returned an unexpected release list')
        for value in values:
            require(isinstance(value, dict) and isinstance(value.get('tag_name'), str) and
                    isinstance(value.get('draft'), bool), 'GitHub returned an unexpected release')
            if value['tag_name'] == tag:
                matches.append(value)
        if len(values) < 100:
            break
        page += 1
    require(len(matches) <= 1, 'Multiple releases have the requested tag; refusing to choose one')
    return matches[0] if matches else None


def assets_by_name(release):
    assets = release.get('assets', [])
    result = {asset['name']: asset for asset in assets}
    require(len(result) == len(assets), 'Release has duplicate asset names')
    return result


def verify_remote_asset(tag, asset, local):
    name = local.name
    require(asset.get('state') == 'uploaded', 'Existing asset is incomplete; refusing to replace: ' + name)
    require(asset.get('size') == local.stat().st_size, 'Existing release asset size differs: ' + name)
    expected = digest(local)
    remote_digest = asset.get('digest')
    if remote_digest is not None:
        require(remote_digest == 'sha256:' + expected, 'Existing release asset hash differs: ' + name)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(['gh', 'release', 'download', tag, '--repo', REPO, '--dir', tmp, '--pattern', name])
            require(digest(Path(tmp) / name) == expected, 'Existing release asset differs: ' + name)


def verify_apk(apk, value):
    require(apk.stat().st_size == value['bytes'], 'APK length differs from approved release')
    require(digest(apk) == value['sha256'], 'APK SHA-256 differs from approved release')
    with zipfile.ZipFile(apk) as archive:
        require(archive.testzip() is None, 'APK ZIP integrity check failed')
    sdk = Path(os.environ.get('ANDROID_HOME', '/usr/local/lib/android/sdk'))
    tools = sdk / 'build-tools' / '35.0.0'
    if not (tools / 'apksigner').is_file():
        run([sdk / 'cmdline-tools/latest/bin/sdkmanager', 'build-tools;35.0.0'])
    signature = run([tools / 'apksigner', 'verify', '--verbose', '--print-certs', apk], True).stdout
    certificates = re.findall(r'^Signer #[0-9]+ certificate SHA-256 digest: ([a-fA-F0-9]{64})$', signature, re.M)
    require([certificate.lower() for certificate in certificates] == [CERTIFICATE],
            'APK must have exactly the approved new signing certificate')
    badging = run([tools / 'aapt2', 'dump', 'badging', apk], True).stdout
    identity = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'", badging, re.M)
    require(identity is not None and identity.groups() == (PACKAGE, str(value['versionCode']), value['version']),
            'APK package, version name or version code differs')
    minimums = re.findall(r"^(?:sdkVersion|minSdkVersion):'([^']+)'$", badging, re.M)
    require(minimums == ['28'], 'APK must require Android 9 / API 28')
    run([tools / 'zipalign', '-c', '-P', '16', '4', apk])


def write_metadata(output, value, filename):
    tag = 'v' + value['version']
    manifest = {'schema': 'FUTU_APP_RELEASE_V1', 'version': value['version'],
                'notes': value['notes'], 'platforms': {'android': {
                    'available': True, 'version': value['version'], 'versionCode': value['versionCode'],
                    'packageName': PACKAGE, 'url': f'https://github.com/{REPO}/releases/download/{tag}/{filename}',
                    'bytes': value['bytes'], 'sha256': value['sha256']}}}
    (output / 'latest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (output / 'SHA256SUMS').write_text(value['sha256'] + '  ' + filename + '\n', encoding='utf-8')
    notes = output / 'release-notes.md'
    notes.write_text('# FUTU 果园新版 ' + value['version'] + '\n\n' +
                     '\n'.join('- ' + n for n in value['notes']) +
                     '\n\n## 安装与重装\n\n' +
                     '适用 Android 9 及以上。应用标识为 `' + PACKAGE + '`。\n\n' +
                     '**本次使用新签名，已安装旧签名 Next 的手机需要备份后重新安装，不能直接覆盖。**\n\n' +
                     '1. 旧版有资料时，先保存所有编辑，完成与公司服务器的全部同步（包括照片），确认没有待同步项；' +
                     '再导出完整备份并保存到应用之外，确认能找到备份文件。公司模式导入备份不会覆盖云端已存在的同一条记录，' +
                     '因此备份不能代替完成同步。**仍有待同步项、同步失败或导出失败时，暂不卸载，先处理这些问题。**' +
                     '没有资料的新手机可直接安装。\n' +
                     '2. 卸载手机上旧签名的“FUTU 果园新版（Next）”，再安装本版本。卸载会删除该应用的本机资料。\n' +
                     '3. 使用公司账号登录，必要时导入完整备份，并核对农户、照片、地块和待同步资料。' +
                     '原来另一款“FUTU 果园”应用可继续保留，直到资料核对完成。\n' +
                     '4. 后续沿用本次正式签名的版本可按正常更新流程安装，安卓安装确认仍需本人操作。\n\n' +
                     '## Petunjuk pemasangan untuk staf Indonesia\n\n' +
                     '**Versi ini memakai tanda tangan digital baru. Aplikasi Next dengan tanda tangan lama ' +
                     'harus dipasang ulang setelah data dicadangkan; versi ini tidak dapat langsung menimpanya.**\n\n' +
                     'Versi ini memperbaiki nama kabupaten/kota dan pemilihan peta, menyediakan ikhtisar peta untuk ' +
                     '84 kabupaten/kota, pilihan bahasa Indonesia sebelum masuk akun, serta pratinjau terpisah yang hanya dapat dibaca.\n\n' +
                     'Saat bahasa Indonesia dipilih, nama provinsi, kabupaten/kota, kecamatan, desa/kelurahan, ' +
                     'alamat administratif yang dibuat aplikasi, dan judul peta ikut beralih ke bahasa Indonesia. ' +
                     'Pilihan wilayah dan isian yang belum disimpan tetap ada. Nama orang, alamat yang diketik sendiri, ' +
                     'dan catatan tidak diubah. Beralih kembali ke bahasa Mandarin memulihkan tampilan nama semula.\n\n' +
                     '1. Jika ada data di aplikasi lama, simpan semua perubahan dan selesaikan seluruh sinkronisasi ke ' +
                     'server perusahaan, termasuk foto. Pastikan tidak ada data yang masih menunggu sinkronisasi. ' +
                     'Setelah itu, ekspor cadangan lengkap, simpan di luar aplikasi, dan pastikan berkasnya dapat ditemukan. ' +
                     'Dalam mode perusahaan, impor cadangan tidak menimpa catatan yang sama yang sudah ada di server; ' +
                     'karena itu, cadangan tidak menggantikan sinkronisasi. **Jika masih ada data yang belum tersinkron, ' +
                     'sinkronisasi gagal, atau ekspor cadangan gagal, jangan hapus aplikasi. Selesaikan masalah tersebut terlebih dahulu.** ' +
                     'Ponsel baru tanpa data dapat langsung memasang aplikasi.\n' +
                     '2. Hapus aplikasi “FUTU 果园新版（Next）” dengan tanda tangan lama, lalu pasang berkas APK versi ini. ' +
                     'Menghapus aplikasi juga menghapus data lokal aplikasi tersebut.\n' +
                     '3. Masuk dengan akun perusahaan. Impor cadangan lengkap bila diperlukan, lalu periksa data petani, ' +
                     'foto, bidang kebun, dan data yang belum tersinkron. Pertahankan aplikasi lama lain yang bernama ' +
                     '“FUTU 果园” sampai pemeriksaan data selesai.\n' +
                     '4. Versi berikutnya dengan tanda tangan digital yang sama dapat diperbarui secara normal. ' +
                     'Konfirmasi pemasangan Android tetap dilakukan oleh pengguna ponsel.\n\n' +
                     '## 文件核验 / Verifikasi berkas\n\n' +
                     '已核验文件大小、SHA-256（完整性校验值）、ZIP 完整性、包名、版本、最低安卓版本、唯一签名证书及安装包对齐。' +
                     '这些检查不代替真实手机上的登录、备份恢复、同步、地图和照片功能验收。\n\n' +
                     'Ukuran, SHA-256, integritas arsip, identitas aplikasi, versi, versi Android minimum, sertifikat ' +
                     'penandatangan, dan keselarasan paket telah diperiksa. Pemeriksaan berkas tidak menggantikan ' +
                     'pengujian masuk akun, pemulihan cadangan, sinkronisasi, peta, dan foto pada ponsel nyata.\n', encoding='utf-8')
    return notes


def main():
    require(os.environ.get('GITHUB_REPOSITORY', REPO) == REPO, 'Unexpected publishing repository')
    value, filename = load_release()
    tag = 'v' + value['version']
    release = fetch_release(tag)
    require(release is not None, 'First attach the approved APK to a v1.3.2 GitHub release draft')
    existing_assets = assets_by_name(release)
    require(filename in existing_assets, 'The v1.3.2 GitHub release draft must already contain the approved APK')
    require(existing_assets[filename].get('state') == 'uploaded', 'The existing APK upload is incomplete')
    output = Path('out')
    output.mkdir(exist_ok=True)
    apk = output / filename
    with tempfile.TemporaryDirectory() as tmp:
        incoming = Path(tmp) / filename
        # Use only this repository's permanent asset; no external bootstrap URL is accepted.
        run(['gh', 'release', 'download', tag, '--repo', REPO, '--dir', tmp, '--pattern', filename])
        verify_apk(incoming, value)
        shutil.copyfile(incoming, apk)
    notes = write_metadata(output, value, filename)
    expected = [apk, output / 'latest.json', output / 'SHA256SUMS']
    title = 'FUTU 果园新版 ' + value['version'] + '（新签名重装版）'
    for path in expected:
        if path.name in existing_assets:
            verify_remote_asset(tag, existing_assets[path.name], path)
    for path in expected:
        if path.name not in existing_assets:
            require(release['draft'], 'Published release is missing an asset; refusing to modify it: ' + path.name)
            # Never pass --clobber, delete an asset, or move an existing tag.
            run(['gh', 'release', 'upload', tag, '--repo', REPO, path])
    staged = fetch_release(tag)
    require(staged is not None, 'Release draft was not created')
    staged_assets = assets_by_name(staged)
    for path in expected:
        require(path.name in staged_assets, 'Release asset is missing: ' + path.name)
        verify_remote_asset(tag, staged_assets[path.name], path)
    if staged['draft']:
        run(['gh', 'release', 'edit', tag, '--repo', REPO, '--title', title, '--notes-file', notes,
             '--draft=false', '--prerelease=false', '--latest'])
    confirmed = fetch_release(tag)
    require(confirmed is not None and not confirmed['draft'] and not confirmed.get('prerelease'),
            'Release publication was not confirmed')
    require(confirmed.get('html_url') == f'https://github.com/{REPO}/releases/tag/{tag}',
            'Unexpected published release URL')
    # The workflow updates the root manifest only after this function succeeds.
    print(json.dumps({'release': confirmed['html_url'], 'sha256': value['sha256'],
                      'bytes': value['bytes'], 'certificateSha256': CERTIFICATE}, indent=2))


if __name__ == '__main__':
    main()
