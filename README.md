# FUTU 果园安卓版下载

本仓库用于分发 **FUTU 果园新版（Next）** 的安卓安装文件，不保存公司账号、农户档案、源代码或签名私钥。

## 下载 / Unduh

**[下载 1.3.2 安卓安装包 / Unduh APK 1.3.2](https://github.com/jingchangbao103-collab/FUTU-Map-Releases/releases/download/v1.3.2/FUTU-Orchard-Android-Next-1.3.2.apk)**

[查看发布说明与全部文件 / Lihat catatan rilis](https://github.com/jingchangbao103-collab/FUTU-Map-Releases/releases/tag/v1.3.2)

版本 **1.3.2**，内部版本编号 **10**，安装包约 **219 MiB**；适用 **Android 9 及以上**。

本版修复县市名称与地图选择问题，提供 84 个县市的地图概览、登录前切换印尼语，以及独立只读预览。

**本次采用新正式签名。已安装旧签名 Next 的手机不能直接覆盖，需要先保存资料，再重新安装。** 卸载应用会删除该应用的本机资料；新安装包不会自动找回未同步、未备份的内容。

### 安装与重装

1. **旧版有资料时，先保存并完成全部同步，再备份。** 先保存所有编辑，完成与公司服务器的同步（包括照片），确认没有待同步项；再导出完整备份并保存到应用之外，确认能找到备份文件。公司模式下，导入备份不会用备份覆盖云端已存在的同一条记录，因此备份不能代替完成同步。**仍有待同步项、同步失败或导出失败时，暂不卸载，先处理这些问题。** 没有资料的新手机可直接安装。
2. 已安装旧签名“FUTU 果园新版（Next）”的手机，卸载该旧 Next 后再安装 **1.3.2**。原来另一款“FUTU 果园”应用可以继续保留，直到资料核对完成。
3. 用安卓手机浏览器打开安装包链接，等待下载完成，再打开 `.apk` 文件；如系统提示，允许当前浏览器安装应用，然后确认安装。
4. 使用公司账号登录，必要时在新版导入完整备份，并核对农户、照片、地块和待同步资料。安装包重新安装不会自动解决账号或服务器故障。
5. 后续沿用本次正式签名的版本可以正常更新。客户端支持从 GitHub 版本发布区检查更新，下载和校验通过后调起安卓安装确认；最后的系统确认仍需手机使用者操作。

### Petunjuk untuk staf Indonesia（印尼员工安装说明）

**Versi 1.3.2 memakai tanda tangan digital baru. Aplikasi Next dengan tanda tangan lama tidak dapat langsung ditimpa. Cadangkan data terlebih dahulu, lalu pasang ulang. Menghapus aplikasi juga menghapus data lokal aplikasi tersebut.**

Versi ini memperbaiki nama kabupaten/kota dan pemilihan peta, menyediakan ikhtisar peta untuk 84 kabupaten/kota, pilihan bahasa Indonesia sebelum masuk akun, serta pratinjau terpisah yang hanya dapat dibaca.

1. **Jika ada data di aplikasi lama, simpan dan selesaikan seluruh sinkronisasi sebelum membuat cadangan.** Simpan semua perubahan dan sinkronkan seluruh data ke server perusahaan, termasuk foto. Pastikan tidak ada data yang masih menunggu sinkronisasi. Setelah itu, ekspor cadangan lengkap, simpan di luar aplikasi, dan pastikan berkasnya dapat ditemukan. Dalam mode perusahaan, impor cadangan tidak menimpa catatan yang sama yang sudah ada di server; karena itu, cadangan tidak menggantikan sinkronisasi. **Jika masih ada data yang belum tersinkron, sinkronisasi gagal, atau ekspor cadangan gagal, jangan hapus aplikasi. Selesaikan masalah tersebut terlebih dahulu.** Ponsel baru tanpa data dapat langsung memasang aplikasi.
2. Jika aplikasi “FUTU 果园新版（Next）” dengan tanda tangan lama sudah terpasang, hapus aplikasi Next tersebut, lalu pasang **1.3.2**. Pertahankan aplikasi lama lain yang bernama “FUTU 果园” sampai pemeriksaan data selesai.
3. Buka tautan **Unduh APK 1.3.2** di peramban ponsel Android dan tunggu sampai unduhan selesai. Buka berkas APK, izinkan pemasangan dari peramban bila diminta, lalu konfirmasi pemasangan. Diperlukan Android 9 atau lebih baru.
4. Masuk dengan akun perusahaan. Impor cadangan lengkap bila diperlukan, lalu periksa data petani, foto, bidang kebun, dan data yang belum tersinkron. Pemasangan ulang tidak otomatis memperbaiki masalah akun atau server.
5. Versi berikutnya dengan tanda tangan digital yang sama dapat diperbarui secara normal melalui kanal GitHub. Setelah unduhan diperiksa, pengguna tetap perlu mengonfirmasi pemasangan Android.

## 文件核验

| 项目 | 值 |
| --- | --- |
| 应用标识 | `com.futu.orchard.next` |
| 版本 / 内部编号 | `1.3.2` / `10` |
| 文件大小 | `229610154` 字节 |
| SHA-256（安装文件完整性校验值） | `c6b8da21ba5dd6c4eab0b2b713c332cd5047034c6144220ccd06f1451ab62b45` |
| 签名证书 SHA-256（用于识别本次正式签名） | `0b1ba8fce2bcf784cb8aca188b24bf0032a4e0667dc8b9b23a28330028919058` |

安装包、`SHA256SUMS` 校验文件和 `latest.json` 更新清单发布在 Releases（版本发布区）。发布流程核验文件大小、完整性校验值、压缩包完整性、应用标识、版本、最低安卓版本、唯一签名证书和安装包对齐；全部通过后才公开发布，最后更新根目录 `latest.json`。同一个版本的已有文件不会被覆盖。

这些文件检查不代替真实手机验收。公司账号登录、完整备份恢复、同步、地图和照片功能仍需在员工手机上验证。

## 历史版本

[1.3.0 原签名恢复包 / Arsip versi 1.3.0](https://github.com/jingchangbao103-collab/FUTU-Map-Releases/releases/tag/v1.3.0) 保持原样供历史恢复使用，不是 **1.3.2** 的升级包。
