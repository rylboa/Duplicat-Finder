import { useMemo, useRef, useState } from 'react';
import {
  ArrowUpDown,
  ChevronDown,
  ChevronRight,
  Download,
  FolderOpen,
  FolderPlus,
  Play,
  Trash2,
  X,
} from 'lucide-react';
import { downloadTextFile, formatBytesId } from '../utils/download';

interface DemoFile {
  id: string;
  name: string;
  path: string;
  size: number;
  mtime: number;
  mtimeLabel: string;
  hash: string;
  groupId: number;
  checked: boolean;
}

interface LogEntry {
  time: string;
  level: 'INFO' | 'WARN' | 'ERROR';
  message: string;
}

type SortKey = 'name' | 'path' | 'size' | 'mtime' | 'hash';
type AutoStrategy = 'oldest' | 'newest' | 'shortest';

const INITIAL_FOLDERS = [
  'C:\\Users\\Budi\\Downloads',
  'D:\\Arsip Kerja\\2025',
  'D:\\Backup Laptop Lama',
];

const INITIAL_FILES: DemoFile[] = [
  {
    id: 'f1',
    name: 'Laporan_Keuangan_Q4.pdf',
    path: 'D:\\Arsip Kerja\\2025\\Laporan_Keuangan_Q4.pdf',
    size: 14_820_352,
    mtime: 1731567000,
    mtimeLabel: '14/11/2024 14:30:00',
    hash: '8f3c91a2e4b7d60c55f1e29a8d4c7b3091f6a2e8d5c4b3a2910f8e7d6c5b4a32',
    groupId: 1,
    checked: false,
  },
  {
    id: 'f2',
    name: 'Laporan_Keuangan_Q4 (1).pdf',
    path: 'C:\\Users\\Budi\\Downloads\\Laporan_Keuangan_Q4 (1).pdf',
    size: 14_820_352,
    mtime: 1734768120,
    mtimeLabel: '21/12/2024 15:02:00',
    hash: '8f3c91a2e4b7d60c55f1e29a8d4c7b3091f6a2e8d5c4b3a2910f8e7d6c5b4a32',
    groupId: 1,
    checked: false,
  },
  {
    id: 'f3',
    name: 'Laporan_Keuangan_Salinan.pdf',
    path: 'D:\\Backup Laptop Lama\\Dokumen\\Kantor\\Laporan_Keuangan_Salinan.pdf',
    size: 14_820_352,
    mtime: 1732255800,
    mtimeLabel: '22/11/2024 13:50:00',
    hash: '8f3c91a2e4b7d60c55f1e29a8d4c7b3091f6a2e8d5c4b3a2910f8e7d6c5b4a32',
    groupId: 1,
    checked: false,
  },
  {
    id: 'f4',
    name: 'Video_Presentasi_Produk.mp4',
    path: 'D:\\Arsip Kerja\\2025\\Media\\Video_Presentasi_Produk.mp4',
    size: 184_549_376,
    mtime: 1729140120,
    mtimeLabel: '17/10/2024 11:42:00',
    hash: '3a7e5c2d9f1b4e8a6c0d2f4b8e1a3c5d7f9b2e4a6c8d0f1b3e5a7c9d2f4b6e8a',
    groupId: 2,
    checked: false,
  },
  {
    id: 'f5',
    name: 'Video_Presentasi_FINAL.mp4',
    path: 'C:\\Users\\Budi\\Downloads\\Video_Presentasi_FINAL.mp4',
    size: 184_549_376,
    mtime: 1733994180,
    mtimeLabel: '12/12/2024 16:03:00',
    hash: '3a7e5c2d9f1b4e8a6c0d2f4b8e1a3c5d7f9b2e4a6c8d0f1b3e5a7c9d2f4b6e8a',
    groupId: 2,
    checked: false,
  },
  {
    id: 'f6',
    name: 'Foto_Rapat_Tahunan.jpg',
    path: 'D:\\Arsip Kerja\\2025\\Foto_Rapat_Tahunan.jpg',
    size: 5_242_880,
    mtime: 1730448000,
    mtimeLabel: '01/11/2024 15:00:00',
    hash: 'c4e91f0a7b2d5e8c3f6a9b0d1e4f7a2c5b8d0e3f6a9c2b5d8e1f4a7c0b3d6e9f',
    groupId: 3,
    checked: false,
  },
  {
    id: 'f7',
    name: 'IMG_20241101_copy.jpg',
    path: 'D:\\Backup Laptop Lama\\Foto\\IMG_20241101_copy.jpg',
    size: 5_242_880,
    mtime: 1731052800,
    mtimeLabel: '08/11/2024 15:00:00',
    hash: 'c4e91f0a7b2d5e8c3f6a9b0d1e4f7a2c5b8d0e3f6a9c2b5d8e1f4a7c0b3d6e9f',
    groupId: 3,
    checked: false,
  },
];

function nowTime(): string {
  const d = new Date();
  return d.toTimeString().slice(0, 8);
}

export function DesktopPreview() {
  const [folders, setFolders] = useState<string[]>(INITIAL_FOLDERS);
  const [selectedFolder, setSelectedFolder] = useState<string | null>(null);
  const [newFolderInput, setNewFolderInput] = useState('');
  const [minSizeVal, setMinSizeVal] = useState('1');
  const [minSizeUnit, setMinSizeUnit] = useState('KB');
  const [ignoredExt, setIgnoredExt] = useState('.tmp, .log, .bak');
  const [skipSystem, setSkipSystem] = useState(true);

  const [files, setFiles] = useState<DemoFile[]>(INITIAL_FILES);
  const [totalScanned, setTotalScanned] = useState(1428);
  const [expandedGroups, setExpandedGroups] = useState<Set<number>>(new Set([1, 2, 3]));
  const [sortKey, setSortKey] = useState<SortKey>('size');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [autoMenuOpen, setAutoMenuOpen] = useState(false);

  const [scanning, setScanning] = useState(false);
  const [progress, setProgress] = useState(100);
  const [statusLabel, setStatusLabel] = useState('Status: Pemindaian selesai (simulasi pratinjau)');
  const [countLabel, setCountLabel] = useState('1.428 file dipindai');
  const [currentFile, setCurrentFile] = useState('-');
  const scanTimerRef = useRef<number | null>(null);

  const [confirmModal, setConfirmModal] = useState<{ mode: 'trash' | 'move'; targetFolder?: string } | null>(null);
  const [logs, setLogs] = useState<LogEntry[]>([
    { time: '19:50:12', level: 'INFO', message: 'Memulai pemindaian pada 3 folder (ukuran min: 1,00 KB).' },
    { time: '19:50:13', level: 'INFO', message: 'Tahap 1 selesai: 1.428 file dipindai, 64 kandidat memiliki ukuran sama persis.' },
    { time: '19:50:14', level: 'ERROR', message: '[Hash Sebagian] C:\\Users\\Budi\\Downloads\\file_terkunci.xlsx — File sedang terkunci / digunakan proses lain (Error 32).' },
    { time: '19:50:15', level: 'INFO', message: 'Tahap 2 selesai: 12 file besar lanjut ke SHA-256 penuh.' },
    { time: '19:50:16', level: 'INFO', message: 'Pemindaian selesai: 3 grup duplikat, 4 file duplikat, potensi hemat 219,43 MB.' },
  ]);

  const appendLog = (level: LogEntry['level'], message: string) => {
    setLogs((prev) => [...prev, { time: nowTime(), level, message }]);
  };

  const groups = useMemo(() => {
    const map = new Map<number, DemoFile[]>();
    files.forEach((f) => {
      const list = map.get(f.groupId) ?? [];
      list.push(f);
      map.set(f.groupId, list);
    });

    const arr = Array.from(map.entries())
      .filter(([, list]) => list.length >= 2)
      .map(([groupId, list]) => {
        const sortedChildren = [...list].sort((a, b) => {
          let cmp = 0;
          if (sortKey === 'size') cmp = a.size - b.size;
          else if (sortKey === 'mtime') cmp = a.mtime - b.mtime;
          else cmp = a[sortKey].toLowerCase().localeCompare(b[sortKey].toLowerCase());
          return sortDir === 'asc' ? cmp : -cmp;
        });
        const fileSize = sortedChildren[0].size;
        const savings = fileSize * (sortedChildren.length - 1);
        const latestMtime = Math.max(...sortedChildren.map((x) => x.mtime));
        const latestMtimeLabel = sortedChildren.find((x) => x.mtime === latestMtime)?.mtimeLabel ?? '-';
        return {
          groupId,
          files: sortedChildren,
          fileSize,
          savings,
          latestMtime,
          latestMtimeLabel,
          hash: sortedChildren[0].hash,
        };
      });

    arr.sort((a, b) => {
      let cmp = 0;
      if (sortKey === 'size') cmp = a.fileSize - b.fileSize;
      else if (sortKey === 'mtime') cmp = a.latestMtime - b.latestMtime;
      else if (sortKey === 'path') cmp = a.savings - b.savings;
      else if (sortKey === 'hash') cmp = a.hash.localeCompare(b.hash);
      else cmp = a.groupId - b.groupId;
      return sortDir === 'asc' ? cmp : -cmp;
    });
    return arr;
  }, [files, sortKey, sortDir]);

  const summary = useMemo(() => {
    const dupGroups = groups.length;
    const dupFiles = groups.reduce((acc, g) => acc + (g.files.length - 1), 0);
    const reclaimable = groups.reduce((acc, g) => acc + g.savings, 0);
    const checkedFiles = files.filter((f) => f.checked);
    const checkedBytes = checkedFiles.reduce((acc, f) => acc + f.size, 0);
    const fullGroups = groups.filter((g) => g.files.every((f) => f.checked)).length;
    return { dupGroups, dupFiles, reclaimable, checkedCount: checkedFiles.length, checkedBytes, fullGroups };
  }, [groups, files]);

  const errorCount = logs.filter((l) => l.level === 'ERROR').length;

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir(key === 'size' || key === 'mtime' ? 'desc' : 'asc');
    }
  };

  const handleAddFolder = () => {
    const trimmed = newFolderInput.trim();
    if (!trimmed) return;
    if (folders.some((f) => f.toLowerCase() === trimmed.toLowerCase())) {
      appendLog('WARN', `Folder sudah ada di daftar: ${trimmed}`);
      return;
    }
    setFolders((prev) => [...prev, trimmed]);
    setNewFolderInput('');
    appendLog('INFO', `Folder ditambahkan: ${trimmed}`);
  };

  const handleRemoveFolder = () => {
    if (!selectedFolder) return;
    setFolders((prev) => prev.filter((f) => f !== selectedFolder));
    setSelectedFolder(null);
  };

  const handleStartDemoScan = () => {
    if (scanning || folders.length === 0) return;
    setScanning(true);
    setProgress(0);
    setStatusLabel('Status: Tahap 1/3 — Memindai & mengelompokkan ukuran file');
    setCountLabel('0 / 1.428 file');
    setCurrentFile('Laporan_Keuangan_Q4.pdf');
    appendLog('INFO', `Memulai simulasi pemindaian pada ${folders.length} folder (ukuran min: ${minSizeVal} ${minSizeUnit}).`);

    const steps = [
      { pct: 25, label: 'Tahap 1/3: Memindai & mengelompokkan ukuran file', count: '612 / 1.428 file', file: 'Foto_Rapat_Tahunan.jpg' },
      { pct: 55, label: 'Tahap 2/3: Hash sebagian (64 KB awal + 64 KB akhir)', count: '34 / 64 kandidat', file: 'Video_Presentasi_Produk.mp4' },
      { pct: 85, label: 'Tahap 3/3: Menghitung SHA-256 penuh', count: '10 / 12 kandidat', file: 'Video_Presentasi_FINAL.mp4' },
      { pct: 100, label: 'Pemindaian selesai (simulasi pratinjau)', count: '1.428 file dipindai', file: '-' },
    ];

    let stepIdx = 0;
    const tick = () => {
      const current = steps[stepIdx];
      setProgress(current.pct);
      setStatusLabel(`Status: ${current.label}`);
      setCountLabel(current.count);
      setCurrentFile(current.file);
      stepIdx += 1;
      if (stepIdx < steps.length) {
        scanTimerRef.current = window.setTimeout(tick, 450);
      } else {
        setScanning(false);
        setFiles(INITIAL_FILES);
        setExpandedGroups(new Set([1, 2, 3]));
        setTotalScanned(1428);
        appendLog('INFO', 'Pemindaian simulasi selesai: 3 grup duplikat ditemukan.');
      }
    };
    scanTimerRef.current = window.setTimeout(tick, 350);
  };

  const handleCancelScan = () => {
    if (scanTimerRef.current !== null) {
      window.clearTimeout(scanTimerRef.current);
      scanTimerRef.current = null;
    }
    setScanning(false);
    setStatusLabel('Status: Pemindaian dibatalkan');
    setCurrentFile('-');
    appendLog('WARN', 'Pemindaian dibatalkan oleh pengguna.');
  };

  const handleAutoSelect = (strategy: AutoStrategy) => {
    setAutoMenuOpen(false);
    const keepIds = new Set<string>();
    groups.forEach((g) => {
      const sorted = [...g.files];
      if (strategy === 'oldest') {
        sorted.sort((a, b) => a.mtime - b.mtime);
      } else if (strategy === 'newest') {
        sorted.sort((a, b) => b.mtime - a.mtime);
      } else {
        sorted.sort((a, b) => a.path.length - b.path.length);
      }
      keepIds.add(sorted[0].id);
    });
    setFiles((prev) => prev.map((f) => ({ ...f, checked: !keepIds.has(f.id) })));
    const labelMap: Record<AutoStrategy, string> = {
      oldest: 'Simpan yang tertua',
      newest: 'Simpan yang terbaru',
      shortest: 'Simpan yang path-nya terpendek',
    };
    appendLog('INFO', `Pilih otomatis diterapkan: ${labelMap[strategy]}.`);
  };

  const handleConfirmAction = () => {
    if (!confirmModal) return;
    const removed = files.filter((f) => f.checked);
    const remaining = files.filter((f) => !f.checked);
    setFiles(remaining);
    if (confirmModal.mode === 'trash') {
      appendLog('INFO', `[Recycle Bin] ${removed.length} file dikirim ke Recycle Bin (simulasi).`);
    } else {
      appendLog(
        'INFO',
        `[Pindah] ${removed.length} file dipindahkan ke ${confirmModal.targetFolder} (simulasi).`,
      );
    }
    setConfirmModal(null);
  };

  const handleExportDemoCsv = () => {
    const header = ['Grup', 'Status Centang', 'Nama File', 'Path Lengkap', 'Ukuran (Byte)', 'Ukuran', 'Tanggal Modifikasi', 'Hash SHA-256'];
    const rows = groups.flatMap((g, idx) =>
      g.files.map((f) => [
        String(idx + 1),
        f.checked ? 'Tercentang' : 'Disimpan',
        f.name,
        f.path,
        String(f.size),
        formatBytesId(f.size),
        f.mtimeLabel,
        f.hash,
      ]),
    );
    const csv = '\uFEFF' + [header, ...rows].map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(',')).join('\r\n');
    downloadTextFile('contoh_hasil_duplikat.csv', csv, 'text/csv;charset=utf-8');
    appendLog('INFO', 'Hasil simulasi diekspor ke contoh_hasil_duplikat.csv.');
  };

  const toggleGroupExpand = (gid: number) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(gid)) next.delete(gid);
      else next.add(gid);
      return next;
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 px-1">
        <span>
          Pratinjau interaktif antarmuka PySide6 dengan data contoh untuk mencoba alur kerja sebelum menjalankan <span className="font-mono text-slate-800">main.py</span> di Windows.
        </span>
        <button
          type="button"
          onClick={() => {
            setFiles(INITIAL_FILES);
            setFolders(INITIAL_FOLDERS);
            setExpandedGroups(new Set([1, 2, 3]));
            setProgress(100);
            setStatusLabel('Status: Data simulasi direset');
            appendLog('INFO', 'Data simulasi dikembalikan ke kondisi awal.');
          }}
          className="text-blue-700 hover:underline font-medium whitespace-nowrap shrink-0"
        >
          Reset data contoh
        </button>
      </div>

      {/* Simulated Windows Desktop Frame */}
      <div className="bg-[#f4f6f9] border border-slate-300 rounded-lg overflow-hidden">
        {/* Window Title Bar */}
        <div className="bg-white border-b border-slate-200 px-4 py-2.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-800">Pencari File Duplikat</span>
          <span className="text-[11px] text-slate-400">Tampilan Windows PySide6</span>
        </div>

        <div className="p-4 space-y-3.5">
          {/* Header Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-slate-900">Pencari File Duplikat</h2>
              <p className="text-xs text-slate-500">
                Deteksi akurat 3 tahap (Ukuran → Hash Sebagian 64 KB → SHA-256 Penuh) · Hapus aman ke Recycle Bin
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                disabled={scanning || folders.length === 0}
                onClick={handleStartDemoScan}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-blue-700 rounded-md hover:bg-blue-800 disabled:bg-blue-300 transition-colors whitespace-nowrap shrink-0"
              >
                <Play className="w-3.5 h-3.5" />
                Mulai Pindai
              </button>
              <button
                type="button"
                disabled={!scanning}
                onClick={handleCancelScan}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-red-700 bg-red-50 border border-red-200 rounded-md hover:bg-red-100 disabled:opacity-45 transition-colors whitespace-nowrap shrink-0"
              >
                <X className="w-3.5 h-3.5" />
                Batal
              </button>
            </div>
          </div>

          {/* Folder & Filter Config Row */}
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-3">
            <div className="lg:col-span-3 bg-white border border-slate-200 rounded-lg p-3.5 space-y-2.5">
              <div className="text-xs font-semibold text-slate-700">Daftar Folder yang Dipindai (Rekursif termasuk Subfolder)</div>
              <div className="border border-slate-200 rounded-md divide-y divide-slate-100 max-h-28 overflow-y-auto bg-slate-50/40">
                {folders.length === 0 ? (
                  <div className="px-3 py-4 text-xs text-slate-400 text-center">Belum ada folder di daftar.</div>
                ) : (
                  folders.map((folder) => (
                    <button
                      key={folder}
                      type="button"
                      onClick={() => setSelectedFolder(folder)}
                      className={`w-full px-3 py-1.5 text-left text-xs font-mono flex items-center gap-2 transition-colors ${
                        selectedFolder === folder ? 'bg-blue-50 text-blue-800' : 'text-slate-700 hover:bg-slate-100'
                      }`}
                    >
                      <FolderOpen className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                      <span className="truncate">{folder}</span>
                    </button>
                  ))
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  value={newFolderInput}
                  onChange={(e) => setNewFolderInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleAddFolder()}
                  placeholder="Contoh: E:\Dokumentasi"
                  className="flex-1 min-w-[160px] px-2.5 py-1.5 text-xs font-mono border border-slate-200 rounded-md bg-white focus:outline-none focus:border-blue-600"
                />
                <button
                  type="button"
                  onClick={handleAddFolder}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 whitespace-nowrap shrink-0"
                >
                  <FolderPlus className="w-3.5 h-3.5" />
                  Tambah Folder
                </button>
                <button
                  type="button"
                  disabled={!selectedFolder}
                  onClick={handleRemoveFolder}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-45 whitespace-nowrap shrink-0"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Hapus Folder
                </button>
              </div>
            </div>

            <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-3.5 space-y-2.5">
              <div className="text-xs font-semibold text-slate-700">Filter & Pengecualian</div>
              <div className="flex items-center gap-2 text-xs">
                <label className="text-slate-600 w-36 shrink-0">Abaikan di bawah:</label>
                <input
                  type="number"
                  min={0}
                  value={minSizeVal}
                  onChange={(e) => setMinSizeVal(e.target.value)}
                  className="w-20 px-2 py-1 border border-slate-200 rounded-md tabular-nums focus:outline-none focus:border-blue-600"
                />
                <select
                  value={minSizeUnit}
                  onChange={(e) => setMinSizeUnit(e.target.value)}
                  className="px-2 py-1 border border-slate-200 rounded-md bg-white focus:outline-none focus:border-blue-600"
                >
                  <option>Byte</option>
                  <option>KB</option>
                  <option>MB</option>
                  <option>GB</option>
                </select>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <label className="text-slate-600 w-36 shrink-0">Abaikan ekstensi:</label>
                <input
                  type="text"
                  value={ignoredExt}
                  onChange={(e) => setIgnoredExt(e.target.value)}
                  className="flex-1 min-w-0 px-2 py-1 font-mono border border-slate-200 rounded-md focus:outline-none focus:border-blue-600"
                />
              </div>
              <label className="flex items-start gap-2 text-xs text-slate-700 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={skipSystem}
                  onChange={(e) => setSkipSystem(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-blue-700 focus:ring-blue-600"
                />
                <span>Abaikan folder sistem (Windows, Program Files, $Recycle.Bin, AppData)</span>
              </label>
            </div>
          </div>

          {/* Summary Row */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="bg-white border border-slate-200 rounded-lg px-3.5 py-2.5">
              <div className="text-[11px] text-slate-500">Total File Dipindai</div>
              <div className="text-lg font-bold text-slate-900 tabular-nums mt-0.5">{totalScanned.toLocaleString('id-ID')}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-lg px-3.5 py-2.5">
              <div className="text-[11px] text-slate-500">Jumlah Grup Duplikat</div>
              <div className="text-lg font-bold text-slate-900 tabular-nums mt-0.5">{summary.dupGroups}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-lg px-3.5 py-2.5">
              <div className="text-[11px] text-slate-500">Jumlah File Duplikat</div>
              <div className="text-lg font-bold text-slate-900 tabular-nums mt-0.5">{summary.dupFiles}</div>
            </div>
            <div className="bg-white border border-slate-200 rounded-lg px-3.5 py-2.5">
              <div className="text-[11px] text-slate-500">Total Ruang Bisa Dihemat</div>
              <div className="text-lg font-bold text-blue-700 tabular-nums mt-0.5">{formatBytesId(summary.reclaimable)}</div>
            </div>
          </div>

          {/* Progress Bar */}
          <div className="bg-white border border-slate-200 rounded-lg px-3.5 py-2.5 space-y-1.5">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="font-semibold text-slate-700 truncate">{statusLabel}</span>
              <span className="text-slate-500 tabular-nums shrink-0">{countLabel}</span>
            </div>
            <div className="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-blue-700 transition-all duration-300"
                style={{ width: `${progress}%` }}
              />
            </div>
            <div className="text-[11px] text-slate-500 truncate font-mono">File saat ini: {currentFile}</div>
          </div>

          {/* Results Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <button
                  type="button"
                  disabled={groups.length === 0}
                  onClick={() => setAutoMenuOpen((v) => !v)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-45 whitespace-nowrap shrink-0"
                >
                  Pilih Otomatis
                  <ChevronDown className="w-3.5 h-3.5" />
                </button>
                {autoMenuOpen && (
                  <div className="absolute left-0 mt-1 w-64 bg-white border border-slate-200 rounded-md shadow-lg z-20 py-1">
                    <button
                      type="button"
                      onClick={() => handleAutoSelect('oldest')}
                      className="w-full text-left px-3 py-2 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      Simpan yang tertua (centang selainnya)
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAutoSelect('newest')}
                      className="w-full text-left px-3 py-2 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      Simpan yang terbaru (centang selainnya)
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAutoSelect('shortest')}
                      className="w-full text-left px-3 py-2 text-xs text-slate-700 hover:bg-slate-100"
                    >
                      Simpan yang path-nya terpendek
                    </button>
                  </div>
                )}
              </div>
              <button
                type="button"
                disabled={groups.length === 0}
                onClick={() => setFiles((prev) => prev.map((f) => ({ ...f, checked: false })))}
                className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-45 whitespace-nowrap shrink-0"
              >
                Kosongkan Centang
              </button>
              <button
                type="button"
                disabled={groups.length === 0}
                onClick={handleExportDemoCsv}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-45 whitespace-nowrap shrink-0"
              >
                <Download className="w-3.5 h-3.5" />
                Ekspor CSV
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-slate-700 tabular-nums mr-1">
                Tercentang: {summary.checkedCount} file ({formatBytesId(summary.checkedBytes)})
              </span>
              <button
                type="button"
                disabled={summary.checkedCount === 0}
                onClick={() => setConfirmModal({ mode: 'move', targetFolder: 'D:\\Karantina Duplikat' })}
                className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 disabled:opacity-45 whitespace-nowrap shrink-0"
              >
                Pindahkan ke Folder...
              </button>
              <button
                type="button"
                disabled={summary.checkedCount === 0}
                onClick={() => setConfirmModal({ mode: 'trash' })}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-white bg-red-600 rounded-md hover:bg-red-700 disabled:bg-red-300 whitespace-nowrap shrink-0"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Hapus ke Recycle Bin
              </button>
            </div>
          </div>

          {/* Sortable Duplicate Tree Table */}
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-100 border-b border-slate-200 text-slate-700">
                    {(
                      [
                        ['name', 'Nama File / Grup', 'text-left w-60'],
                        ['path', 'Path Lengkap', 'text-left min-w-[260px]'],
                        ['size', 'Ukuran', 'text-right w-28'],
                        ['mtime', 'Tanggal Modifikasi', 'text-left w-40'],
                        ['hash', 'Hash (SHA-256)', 'text-left w-48'],
                      ] as [SortKey, string, string][]
                    ).map(([key, label, cls]) => (
                      <th key={key} className={`font-semibold border-r border-slate-200 last:border-r-0 ${cls}`}>
                        <button
                          type="button"
                          onClick={() => toggleSort(key)}
                          className={`w-full px-3 py-2 flex items-center gap-1 hover:bg-slate-200/70 transition-colors whitespace-nowrap ${
                            key === 'size' ? 'justify-end' : 'justify-between'
                          }`}
                        >
                          <span>{label}</span>
                          <ArrowUpDown className={`w-3 h-3 shrink-0 ${sortKey === key ? 'text-blue-700' : 'text-slate-400'}`} />
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {groups.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                        Tidak ada grup duplikat tersisa. Klik &ldquo;Reset data contoh&rdquo; di atas untuk mengulang simulasi.
                      </td>
                    </tr>
                  ) : (
                    groups.map((group, idx) => {
                      const isExpanded = expandedGroups.has(group.groupId);
                      return (
                        <FragmentGroup
                          key={group.groupId}
                          groupIndex={idx + 1}
                          group={group}
                          isExpanded={isExpanded}
                          onToggleExpand={() => toggleGroupExpand(group.groupId)}
                          onToggleCheck={(fileId) =>
                            setFiles((prev) =>
                              prev.map((f) => (f.id === fileId ? { ...f, checked: !f.checked } : f)),
                            )
                          }
                          onDoubleClickFile={(file) =>
                            appendLog('INFO', `[Explorer] explorer /select,"${file.path}"`)
                          }
                        />
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
            <div className="px-3 py-2 bg-slate-50 border-t border-slate-200 text-[11px] text-slate-500">
              Tips: Klik dua kali baris file untuk mensimulasikan pembukaan Windows Explorer · Klik judul kolom untuk mengurutkan.
            </div>
          </div>

          {/* Log Panel */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-700">Log Aktivitas & Error</span>
                <span className="text-slate-400" aria-hidden="true">·</span>
                <span className="text-slate-500 tabular-nums">{errorCount} error</span>
              </div>
              <button
                type="button"
                onClick={() => setLogs([])}
                className="text-xs text-slate-500 hover:text-slate-800"
              >
                Bersihkan Log
              </button>
            </div>
            <div className="bg-[#0f172a] text-slate-200 rounded-md p-3 font-mono text-[11px] max-h-32 overflow-y-auto space-y-1">
              {logs.length === 0 ? (
                <div className="text-slate-500">Belum ada catatan log.</div>
              ) : (
                logs.map((entry, idx) => (
                  <div
                    key={idx}
                    className={
                      entry.level === 'ERROR'
                        ? 'text-red-300'
                        : entry.level === 'WARN'
                        ? 'text-amber-300'
                        : 'text-slate-200'
                    }
                  >
                    [{entry.time}] [{entry.level}] {entry.message}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Confirmation Dialog */}
      {confirmModal && (
        <div className="fixed inset-0 bg-slate-900/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white border border-slate-200 rounded-lg max-w-md w-full p-5 shadow-xl space-y-4">
            <h3 className="text-base font-semibold text-slate-900">
              {confirmModal.mode === 'trash' ? 'Konfirmasi Hapus ke Recycle Bin' : 'Konfirmasi Pindahkan File'}
            </h3>
            <p className="text-sm text-slate-600 leading-relaxed">
              {confirmModal.mode === 'trash'
                ? 'File yang dicentang akan dikirim ke Recycle Bin Windows (tidak dihapus permanen).'
                : `File yang dicentang akan dipindahkan ke folder: ${confirmModal.targetFolder}`}
            </p>
            <div className="bg-slate-50 border border-slate-200 rounded-md px-3.5 py-2.5 text-sm space-y-1 tabular-nums">
              <div>Jumlah file: <span className="font-semibold text-slate-900">{summary.checkedCount} file</span></div>
              <div>
                {confirmModal.mode === 'trash' ? 'Total ukuran ruang yang akan dibebaskan: ' : 'Total ukuran file yang dipindahkan: '}
                <span className="font-semibold text-slate-900">{formatBytesId(summary.checkedBytes)}</span>
              </div>
            </div>
            {summary.fullGroups > 0 && (
              <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-3 py-2">
                Perhatian: Pada {summary.fullGroups} grup duplikat, semua file tercentang sehingga tidak ada salinan tersisa di grup tersebut.
              </p>
            )}
            <div className="flex items-center justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setConfirmModal(null)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50"
              >
                Batal
              </button>
              <button
                type="button"
                onClick={handleConfirmAction}
                className="px-4 py-2 text-xs font-semibold text-white bg-red-600 rounded-md hover:bg-red-700"
              >
                Lanjutkan
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

interface FragmentGroupProps {
  groupIndex: number;
  group: {
    groupId: number;
    files: DemoFile[];
    fileSize: number;
    savings: number;
    latestMtimeLabel: string;
    hash: string;
  };
  isExpanded: boolean;
  onToggleExpand: () => void;
  onToggleCheck: (fileId: string) => void;
  onDoubleClickFile: (file: DemoFile) => void;
}

function FragmentGroup({
  groupIndex,
  group,
  isExpanded,
  onToggleExpand,
  onToggleCheck,
  onDoubleClickFile,
}: FragmentGroupProps) {
  return (
    <>
      <tr className="bg-blue-50 text-blue-950 font-semibold border-b border-slate-200">
        <td className="px-3 py-2">
          <button
            type="button"
            onClick={onToggleExpand}
            className="inline-flex items-center gap-1.5 text-left"
          >
            {isExpanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
            <span>
              Grup #{groupIndex} ({group.files.length} file)
            </span>
          </button>
        </td>
        <td className="px-3 py-2 tabular-nums">Potensi hemat: {formatBytesId(group.savings)}</td>
        <td className="px-3 py-2 text-right tabular-nums">{formatBytesId(group.fileSize)}</td>
        <td className="px-3 py-2 tabular-nums">{group.latestMtimeLabel}</td>
        <td className="px-3 py-2 font-mono text-[11px] truncate max-w-[190px]">{group.hash.slice(0, 20)}…</td>
      </tr>
      {isExpanded &&
        group.files.map((file) => (
          <tr
            key={file.id}
            onDoubleClick={() => onDoubleClickFile(file)}
            className="border-b border-slate-100 hover:bg-slate-50 cursor-pointer"
          >
            <td className="px-3 py-2 pl-7">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={file.checked}
                  onChange={() => onToggleCheck(file.id)}
                  className="rounded border-slate-300 text-blue-700 focus:ring-blue-600"
                />
                <span className="text-slate-800 truncate max-w-[190px]" title={file.name}>
                  {file.name}
                </span>
              </label>
            </td>
            <td className="px-3 py-2 font-mono text-[11px] text-slate-600 truncate max-w-[340px]" title={file.path}>
              {file.path}
            </td>
            <td className="px-3 py-2 text-right tabular-nums text-slate-700">{formatBytesId(file.size)}</td>
            <td className="px-3 py-2 tabular-nums text-slate-600">{file.mtimeLabel}</td>
            <td className="px-3 py-2 font-mono text-[11px] text-slate-500 truncate max-w-[190px]" title={file.hash}>
              {file.hash.slice(0, 20)}…
            </td>
          </tr>
        ))}
    </>
  );
}
