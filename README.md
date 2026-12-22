# Pencari Duplikat

Program desktop Windows untuk mencari dan membersihkan file duplikat di PC. Cocok buat beresin folder unduhan, foto yang tersimpan berkali-kali, atau harddisk lama yang isinya tumpang tindih.

![Platform](https://img.shields.io/badge/platform-Windows-blue)
![Python](https://img.shields.io/badge/python-3.12-yellow)
![License](https://img.shields.io/badge/license-MIT-green)

## Fitur

- Pindai satu atau banyak folder sekaligus, termasuk semua subfolder di dalamnya
- Deteksi duplikat akurat dengan hash SHA-256, bukan cuma berdasarkan nama atau ukuran file
- Pemindaian cepat karena bertahap: kelompok ukuran, hash sebagian, baru hash penuh
- Abaikan file kecil, folder sistem, dan ekstensi tertentu sesuai pengaturan
- Hasil dikelompokkan per grup duplikat lengkap dengan ukuran, tanggal modifikasi, dan hash
- Pilih otomatis file yang akan dihapus: simpan yang tertua, terbaru, atau path terpendek
- Hapus aman ke Recycle Bin, bukan hapus permanen, jadi masih bisa dikembalikan
- Pilihan memindahkan file duplikat ke folder lain
- Ringkasan total ruang penyimpanan yang bisa dihemat
- Ekspor hasil pemindaian ke CSV
- Klik dua kali untuk membuka lokasi file di Windows Explorer
- GUI bahasa Indonesia dan tidak freeze saat memindai file dalam jumlah besar

## Cara Pakai

1. Download `PencariDuplikat.exe` dari halaman **Releases**, atau dari **Artifacts** di tab Actions
2. Jalankan file tersebut, tidak perlu install
3. Klik **Tambah Folder** dan pilih folder yang mau dipindai
4. Atur opsi pengabaian kalau perlu, lalu klik **Mulai Pindai**
5. Periksa hasil grup duplikatnya, centang file yang mau dihapus, atau pakai **Pilih Otomatis**
6. Klik **Hapus ke Recycle Bin** dan konfirmasi

> **Peringatan:** Periksa dulu daftar file sebelum menghapus. Walaupun masuk Recycle Bin, file yang sudah dikosongkan dari Recycle Bin tidak bisa dikembalikan.

## Cara Kerja

Supaya cepat dan tetap akurat, pemindaian dilakukan dalam tiga tahap:

1. **Kelompok ukuran** — file yang ukurannya unik langsung dilewati karena tidak mungkin duplikat
2. **Hash sebagian** — 64 KB pertama dan terakhir file di-hash untuk menyaring kandidat
3. **Hash penuh SHA-256** — hanya file yang masih berpotensi sama yang di-hash secara utuh

Dua file dianggap duplikat hanya kalau hash SHA-256 penuhnya identik, jadi file dengan nama sama tapi isi berbeda tidak akan ikut terhapus.

## Build Sendiri

Butuh Python 3.12 atau lebih baru.

```bash
git clone https://github.com/USERNAME/NAMA-REPO.git
cd NAMA-REPO
pip install -r requirements.txt
python main.py
```

Build menjadi `.exe` dengan PyInstaller:

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name PencariDuplikat main.py
```

Hasilnya ada di folder `dist/`.

## Build Otomatis dengan GitHub Actions

Repo ini sudah dilengkapi workflow di `.github/workflows/build.yml`. Setiap push ke branch `main`, GitHub akan otomatis:

1. Menyiapkan Python 3.12 di runner Windows
2. Menginstall dependency dari `requirements.txt`
3. Mem-build `PencariDuplikat.exe` dengan PyInstaller
4. Mengunggah hasilnya sebagai artifact yang bisa diunduh dari tab **Actions**

Workflow juga bisa dijalankan manual lewat tombol **Run workflow**.

## Teknologi

- [Python 3.12](https://www.python.org/)
- [PySide6](https://doc.qt.io/qtforpython-6/) untuk GUI
- [send2trash](https://github.com/arsenm/sen2trash) untuk menghapus ke Recycle Bin
- [PyInstaller](https://pyinstaller.org/) untuk build `.exe`

## Struktur Proyek

```text
.
├── .github/workflows/build.yml   # Workflow build otomatis
├── main.py                       # Kode utama program
├── requirements.txt              # Daftar dependency
└── README.md
```

## Kontribusi

Pull request dan laporan bug sangat diterima. Kalau menemukan bug, sertakan langkah untuk mengulanginya dan isi panel log kalau ada.

## Lisensi

Proyek ini dilisensikan di bawah [MIT License](LICENSE).
