import { useState } from 'react';
import { Check, Copy, Download, Terminal } from 'lucide-react';
import { copyToClipboard, downloadTextFile } from '../utils/download';

interface SetupGuideProps {
  mainPy: string;
  requirementsTxt: string;
}

interface CommandBlockProps {
  step: string;
  title: string;
  description: string;
  command: string;
}

function CommandBlock({ step, title, description, command }: CommandBlockProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    const ok = await copyToClipboard(command);
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <div className="py-5 border-b border-slate-200 last:border-b-0">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h4 className="text-sm font-semibold text-slate-900">
            {step}. {title}
          </h4>
          <p className="text-sm text-slate-600 mt-1 max-w-2xl">{description}</p>
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
          {copied ? 'Tersalin' : 'Salin Perintah'}
        </button>
      </div>
      <div className="mt-3 bg-[#0f172a] text-slate-100 rounded-md px-4 py-3 font-mono text-xs overflow-x-auto flex items-center gap-2.5">
        <Terminal className="w-3.5 h-3.5 text-slate-400 shrink-0" />
        <code className="whitespace-pre">{command}</code>
      </div>
    </div>
  );
}

const FEATURES_LIST = [
  'Pilih satu atau banyak folder sekaligus secara rekursif (termasuk subfolder), hapus dari daftar, dan cegah pemindaian ganda pada folder bertingkat.',
  'Filter ukuran minimum (Byte/KB/MB/GB), abaikan folder sistem (Windows, Program Files, $Recycle.Bin, AppData, dll.), dan abaikan ekstensi kustom.',
  'Algoritma 3 tahap efisien: kelompokkan ukuran exact → hash sebagian 64 KB awal + 64 KB akhir → SHA-256 penuh per blok 1 MB.',
  'Pemindaian & aksi file berjalan di QThread terpisah dengan progress bar, nama file aktif, jumlah file terproses, dan tombol Batal aman.',
  'Tabel/tree berkelompok per grup duplikat (nama file, path lengkap, ukuran, tanggal modifikasi, hash SHA-256) dengan checkbox pada setiap file.',
  'Tombol Pilih Otomatis: simpan yang tertua, simpan yang terbaru, atau simpan yang path-nya terpendek.',
  'Hapus aman ke Recycle Bin memakai send2trash (tidak pernah hapus permanen) atau pindahkan ke folder lain dengan dialog konfirmasi lengkap.',
  'Ringkasan langsung: total file dipindai, jumlah grup duplikat, jumlah file duplikat, dan total ruang yang bisa dihemat.',
  'Ekspor hasil ke CSV dengan encoding UTF-8 BOM agar terbuka rapi di Microsoft Excel Windows.',
  'Klik dua kali baris file membuka Windows Explorer dengan file tersebut langsung ter-highlight (explorer /select).',
  'Penanganan error aman untuk file terkunci, izin ditolak, path panjang (prefiks \\\\?\\), dan file hilang; tercatat di panel log tanpa crash.',
  'Antarmuka Bahasa Indonesia modern berbasis Fusion QSS, jendela dapat diubah ukurannya, dan kolom dapat diurutkan secara numerik/alfabetis.',
];

export function SetupGuide({ mainPy, requirementsTxt }: SetupGuideProps) {
  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-lg p-6">
        <div className="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-slate-200">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Cara Menjalankan & Build ke .exe di Windows</h2>
            <p className="text-sm text-slate-600 mt-1">
              Simpan <span className="font-mono text-slate-800">main.py</span> dan{' '}
              <span className="font-mono text-slate-800">requirements.txt</span> dalam satu folder kerja, lalu ikuti langkah berikut di Command Prompt atau PowerShell.
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => downloadTextFile('requirements.txt', requirementsTxt)}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0"
            >
              <Download className="w-3.5 h-3.5" />
              Unduh requirements.txt
            </button>
            <button
              type="button"
              onClick={() => downloadTextFile('main.py', mainPy, 'text/x-python;charset=utf-8')}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0"
            >
              <Download className="w-3.5 h-3.5" />
              Unduh main.py
            </button>
          </div>
        </div>

        <div>
          <CommandBlock
            step="01"
            title="Buat dan aktifkan virtual environment (Python 3.12)"
            description="Mengisolasi dependensi supaya proses build PyInstaller menghasilkan file .exe yang bersih dan ringan."
            command={`py -3.12 -m venv .venv\n.venv\\Scripts\\activate`}
          />
          <CommandBlock
            step="02"
            title="Pasang semua library dari requirements.txt"
            description="Semua paket gratis, open-source, dan aplikasi tidak membutuhkan koneksi internet saat dijalankan."
            command={`pip install --upgrade pip\npip install -r requirements.txt`}
          />
          <CommandBlock
            step="03"
            title="Jalankan program secara langsung"
            description="Membuka jendela GUI PySide6 untuk menguji pemindaian folder sebelum dijadikan executable."
            command={`python main.py`}
          />
          <CommandBlock
            step="04"
            title="Build menjadi satu file .exe dengan PyInstaller"
            description="Opsi --onefile membungkus semuanya menjadi satu executable dan --windowed menyembunyikan jendela konsol hitam. Hasilnya berada di folder dist\\PencariFileDuplikat.exe."
            command={`pyinstaller --onefile --windowed --clean --name PencariFileDuplikat main.py`}
          />
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-6">
        <h3 className="text-base font-semibold text-slate-900">Ringkasan 12 Fitur Wajib di dalam main.py</h3>
        <p className="text-sm text-slate-600 mt-1 mb-4">
          Seluruh fungsionalitas ditulis utuh dalam satu berkas Python tanpa database eksternal.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-3">
          {FEATURES_LIST.map((item, idx) => (
            <div key={idx} className="flex items-start gap-2.5 text-sm text-slate-700 py-1.5 border-b border-slate-100">
              <span className="font-mono text-xs font-semibold text-blue-700 mt-0.5 tabular-nums w-6 shrink-0">
                {String(idx + 1).padStart(2, '0')}.
              </span>
              <span>{item}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
