#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pencari File Duplikat (Windows Desktop GUI - Python 3.12 & PySide6)

Satu file mandiri tanpa database, tanpa koneksi internet, siap di-build
menjadi berkas .exe menggunakan PyInstaller.

Algoritma deteksi 3 tahap:
1. Kelompokkan berdasarkan ukuran file yang sama persis.
2. Hash sebagian (64 KB pertama + 64 KB terakhir dengan SHA-256) untuk menyaring.
3. Hash penuh SHA-256 (dibaca per blok 1 MB) hanya untuk kandidat tersisa.
"""

from __future__ import annotations

import csv
import errno
import hashlib
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

from PySide6.QtCore import QPoint, Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStyle,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

try:
    from send2trash import send2trash
except ImportError:
    send2trash = None


# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------

APP_TITLE = "Pencari File Duplikat"
PARTIAL_CHUNK_SIZE = 64 * 1024        # 64 KB pertama & 64 KB terakhir
FULL_CHUNK_SIZE = 1024 * 1024         # 1 MB per blok baca untuk SHA-256 penuh

SYSTEM_FOLDER_NAMES: Set[str] = {
    "windows",
    "program files",
    "program files (x86)",
    "$recycle.bin",
    "appdata",
    "system volume information",
    "recovery",
    "programdata",
}

SIZE_UNIT_MULTIPLIERS: List[Tuple[str, int]] = [
    ("Byte", 1),
    ("KB", 1024),
    ("MB", 1024 ** 2),
    ("GB", 1024 ** 3),
]

COL_NAME = 0
COL_PATH = 1
COL_SIZE = 2
COL_MODIFIED = 3
COL_HASH = 4

ROLE_SORT_KEY = Qt.ItemDataRole.UserRole
ROLE_FILE_INFO = Qt.ItemDataRole.UserRole + 1
ROLE_IS_GROUP = Qt.ItemDataRole.UserRole + 2
ROLE_GROUP_ID = Qt.ItemDataRole.UserRole + 3


# ---------------------------------------------------------------------------
# Utilitas Path & Format
# ---------------------------------------------------------------------------

def is_windows() -> bool:
    return os.name == "nt"


def strip_long_path_prefix(path: str) -> str:
    """Menghapus prefiks extended-length Windows (\\\\?\\) untuk tampilan/API shell."""
    if not path:
        return path
    if path.startswith("\\\\?\\UNC\\"):
        return "\\\\" + path[8:]
    if path.startswith("\\\\?\\"):
        return path[4:]
    return path


def to_long_path(path: str) -> str:
    """Menambahkan prefiks \\\\?\\ di Windows agar aman untuk path > 260 karakter."""
    clean = strip_long_path_prefix(path)
    abs_path = os.path.abspath(clean)
    if not is_windows():
        return abs_path
    if abs_path.startswith("\\\\?\\"):
        return abs_path
    if abs_path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + abs_path[2:]
    return "\\\\?\\" + abs_path


def normalize_key_path(path: str) -> str:
    """Kunci path kanonis untuk mencegah pemindaian ganda pada folder bertingkat."""
    return os.path.normcase(os.path.abspath(strip_long_path_prefix(path)))


def format_size(num_bytes: int) -> str:
    """Format ukuran byte menjadi teks yang mudah dibaca."""
    value = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(value):,} B".replace(",", ".")
            return f"{value:,.2f} {unit}".replace(",", "_").replace(".", ",").replace("_", ".")
        value /= 1024.0
    return f"{num_bytes} B"


def format_timestamp(ts: float) -> str:
    """Format epoch timestamp menjadi tanggal & waktu lokal."""
    try:
        return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M:%S")
    except (OSError, OverflowError, ValueError):
        return "-"


def parse_ignored_extensions(raw_text: str) -> Set[str]:
    """Memecah input ekstensi pengguna (mis. '.tmp, log; .bak') menjadi set lowercase."""
    if not raw_text:
        return set()
    normalized = raw_text.replace(";", ",").replace("\n", ",").replace(" ", ",")
    result: Set[str] = set()
    for token in normalized.split(","):
        ext = token.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = "." + ext
        result.add(ext)
    return result


def describe_os_error(exc: Exception) -> str:
    """Menerjemahkan exception OS menjadi pesan Bahasa Indonesia yang jelas."""
    if isinstance(exc, FileNotFoundError):
        return "File tidak ditemukan (kemungkinan sudah dipindahkan atau dihapus)."
    if isinstance(exc, PermissionError):
        return "Tidak ada izin akses atau file sedang dipakai aplikasi lain."
    if isinstance(exc, OSError):
        winerror = getattr(exc, "winerror", None)
        if winerror == 32:
            return "File sedang terkunci / digunakan proses lain (Error 32)."
        if winerror == 5 or exc.errno == errno.EACCES:
            return "Akses ditolak (tidak ada izin)."
        if winerror == 206 or exc.errno == errno.ENAMETOOLONG:
            return "Path file terlalu panjang untuk sistem operasi."
        if winerror == 2 or exc.errno == errno.ENOENT:
            return "File atau folder tidak ditemukan."
        if winerror == 1117:
            return "Terjadi kesalahan I/O pada perangkat penyimpanan."
        return f"Kesalahan sistem file: {exc.strerror or str(exc)}"
    return str(exc)


def open_in_explorer(file_path: str) -> Tuple[bool, str]:
    """Membuka folder file di Windows Explorer dan menyorot file tersebut."""
    clean_path = strip_long_path_prefix(os.path.normpath(file_path))
    long_path = to_long_path(clean_path)

    if not os.path.exists(long_path):
        parent = os.path.dirname(clean_path)
        if parent and os.path.isdir(to_long_path(parent)):
            try:
                if is_windows():
                    subprocess.Popen(f'explorer "{parent}"')
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", parent])
                else:
                    subprocess.Popen(["xdg-open", parent])
                return False, "File sudah tidak ada; folder induk dibuka sebagai pengganti."
            except Exception as exc:
                return False, f"Gagal membuka folder induk: {describe_os_error(exc)}"
        return False, "File dan folder induk tidak ditemukan."

    try:
        if is_windows():
            # Format string eksplisit agar explorer.exe memproses path berspasi dengan benar
            subprocess.Popen(f'explorer /select,"{clean_path}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", clean_path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(clean_path)])
        return True, ""
    except Exception as exc:
        return False, f"Gagal membuka Explorer: {describe_os_error(exc)}"


def get_unique_destination_path(dest_dir: str, filename: str) -> str:
    """Menghasilkan path tujuan unik agar pemindahan tidak menimpa file yang ada."""
    candidate = os.path.join(dest_dir, filename)
    if not os.path.exists(to_long_path(candidate)):
        return candidate
    stem, ext = os.path.splitext(filename)
    counter = 1
    while True:
        candidate = os.path.join(dest_dir, f"{stem} ({counter}){ext}")
        if not os.path.exists(to_long_path(candidate)):
            return candidate
        counter += 1


# ---------------------------------------------------------------------------
# Model Data
# ---------------------------------------------------------------------------

@dataclass
class FileRecord:
    path: str               # Path bersih tanpa prefiks \\?\
    name: str
    size: int
    mtime: float
    full_hash: str = ""
    partial_hash: str = ""
    already_full: bool = False


@dataclass
class ScanConfig:
    folders: List[str]
    min_size_bytes: int
    skip_system_folders: bool
    ignored_extensions: Set[str]


@dataclass
class ScanSummary:
    total_scanned: int
    duplicate_groups: int
    duplicate_files: int       # Jumlah file ekstra (total file dalam grup - jumlah grup)
    total_grouped_files: int   # Total seluruh file yang tampil di tabel duplikat
    reclaimable_bytes: int
    error_count: int
    cancelled: bool


# ---------------------------------------------------------------------------
# Worker Thread: Pemindaian Duplikat 3 Tahap
# ---------------------------------------------------------------------------

class DuplicateScanWorker(QThread):
    """Menjalankan pemindaian rekursif dan hashing 3 tahap di luar thread GUI."""

    progress_changed = Signal(int, int, str, str)   # current, total, stage_label, filename
    log_message = Signal(str, str)                  # level ("INFO"|"WARN"|"ERROR"), message
    scan_finished = Signal(object, object)          # List[List[FileRecord]], ScanSummary

    def __init__(self, config: ScanConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.config = config
        self._cancelled = False
        self._error_count = 0

    def cancel(self) -> None:
        self._cancelled = True

    def _emit_error(self, context: str, path: str, exc: Exception) -> None:
        self._error_count += 1
        self.log_message.emit("ERROR", f"[{context}] {path} — {describe_os_error(exc)}")

    def _compute_partial_hash(self, record: FileRecord) -> Optional[Tuple[str, bool]]:
        """
        Menghitung hash sebagian: 64 KB pertama + 64 KB terakhir (SHA-256).
        Jika ukuran file <= 128 KB, seluruh isi file dibaca sekaligus sehingga
        hash yang dihasilkan sudah merupakan SHA-256 penuh (hemat I/O di tahap 3).
        """
        long_path = to_long_path(record.path)
        try:
            with open(long_path, "rb") as handle:
                if record.size <= PARTIAL_CHUNK_SIZE * 2:
                    hasher = hashlib.sha256()
                    while True:
                        if self._cancelled:
                            return None
                        chunk = handle.read(FULL_CHUNK_SIZE)
                        if not chunk:
                            break
                        hasher.update(chunk)
                    return hasher.hexdigest(), True

                first_chunk = handle.read(PARTIAL_CHUNK_SIZE)
                if self._cancelled:
                    return None
                handle.seek(max(0, record.size - PARTIAL_CHUNK_SIZE))
                last_chunk = handle.read(PARTIAL_CHUNK_SIZE)

                hasher = hashlib.sha256()
                hasher.update(f"{record.size}:".encode("utf-8"))
                hasher.update(first_chunk)
                hasher.update(last_chunk)
                return hasher.hexdigest(), False
        except Exception as exc:
            self._emit_error("Hash Sebagian", record.path, exc)
            return None

    def _compute_full_hash(self, record: FileRecord) -> Optional[str]:
        """Menghitung SHA-256 penuh per blok 1 MB dengan dukungan pembatalan."""
        long_path = to_long_path(record.path)
        try:
            hasher = hashlib.sha256()
            with open(long_path, "rb") as handle:
                while True:
                    if self._cancelled:
                        return None
                    chunk = handle.read(FULL_CHUNK_SIZE)
                    if not chunk:
                        break
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as exc:
            self._emit_error("Hash Penuh", record.path, exc)
            return None

    def _collect_files_by_size(self) -> Tuple[Dict[int, List[FileRecord]], int]:
        """Tahap 1: Pemindaian rekursif & pengelompokan berdasarkan ukuran exact."""
        size_groups: Dict[int, List[FileRecord]] = defaultdict(list)
        seen_paths: Set[str] = set()
        total_scanned = 0

        for root_folder in self.config.folders:
            if self._cancelled:
                break

            clean_root = strip_long_path_prefix(os.path.normpath(root_folder))
            long_root = to_long_path(clean_root)
            if not os.path.isdir(long_root):
                self._error_count += 1
                self.log_message.emit(
                    "ERROR", f"[Folder] Path tidak ditemukan atau bukan folder: {clean_root}"
                )
                continue

            stack: List[str] = [clean_root]
            while stack and not self._cancelled:
                current_dir = stack.pop()

                if self.config.skip_system_folders:
                    dir_name = os.path.basename(current_dir.rstrip(os.sep)).lower()
                    if current_dir != clean_root and dir_name in SYSTEM_FOLDER_NAMES:
                        self.log_message.emit(
                            "INFO", f"[Lewati Sistem] Folder dilewati: {current_dir}"
                        )
                        continue

                try:
                    with os.scandir(to_long_path(current_dir)) as entries:
                        for entry in entries:
                            if self._cancelled:
                                break
                            try:
                                # Hindari mengikuti symbolic link / junction agar tidak loop
                                if entry.is_symlink():
                                    continue

                                entry_clean_path = strip_long_path_prefix(
                                    os.path.normpath(entry.path)
                                )

                                if entry.is_dir(follow_symlinks=False):
                                    if self.config.skip_system_folders:
                                        if entry.name.lower() in SYSTEM_FOLDER_NAMES:
                                            continue
                                    stack.append(entry_clean_path)
                                    continue

                                if not entry.is_file(follow_symlinks=False):
                                    continue

                                key_path = normalize_key_path(entry_clean_path)
                                if key_path in seen_paths:
                                    continue
                                seen_paths.add(key_path)

                                if self.config.ignored_extensions:
                                    _, ext = os.path.splitext(entry.name)
                                    if ext.lower() in self.config.ignored_extensions:
                                        continue

                                stat_info = entry.stat(follow_symlinks=False)
                                file_size = int(stat_info.st_size)

                                total_scanned += 1
                                if total_scanned % 25 == 0:
                                    self.progress_changed.emit(
                                        total_scanned,
                                        0,
                                        "Tahap 1/3: Memindai & mengelompokkan ukuran file",
                                        entry.name,
                                    )

                                if file_size < self.config.min_size_bytes:
                                    continue

                                # File kosong (0 byte) hanya diikutkan jika batas minimum == 0
                                record = FileRecord(
                                    path=entry_clean_path,
                                    name=entry.name,
                                    size=file_size,
                                    mtime=float(stat_info.st_mtime),
                                )
                                size_groups[file_size].append(record)

                            except Exception as exc:
                                entry_label = strip_long_path_prefix(entry.path)
                                self._emit_error("Baca Entri", entry_label, exc)

                except Exception as exc:
                    self._emit_error("Buka Folder", current_dir, exc)

        # Pembaruan akhir tahap 1
        self.progress_changed.emit(
            total_scanned,
            0,
            "Tahap 1/3 selesai: Menyaring ukuran file yang sama",
            "",
        )
        return size_groups, total_scanned

    def run(self) -> None:
        self.log_message.emit(
            "INFO",
            f"Memulai pemindaian pada {len(self.config.folders)} folder "
            f"(ukuran min: {format_size(self.config.min_size_bytes)}).",
        )

        # --- Tahap 1: Kelompokkan berdasarkan ukuran file ---
        size_groups, total_scanned = self._collect_files_by_size()
        if self._cancelled:
            self._finish([], total_scanned, cancelled=True)
            return

        size_candidates: List[FileRecord] = []
        for files in size_groups.values():
            if len(files) >= 2:
                size_candidates.extend(files)

        self.log_message.emit(
            "INFO",
            f"Tahap 1 selesai: {total_scanned} file dipindai, "
            f"{len(size_candidates)} kandidat memiliki ukuran sama persis.",
        )

        if not size_candidates:
            self._finish([], total_scanned, cancelled=False)
            return

        # --- Tahap 2: Hash sebagian (64 KB awal + 64 KB terakhir) ---
        partial_groups: Dict[Tuple[int, str], List[FileRecord]] = defaultdict(list)
        total_partial = len(size_candidates)
        for idx, record in enumerate(size_candidates, start=1):
            if self._cancelled:
                self._finish([], total_scanned, cancelled=True)
                return

            self.progress_changed.emit(
                idx,
                total_partial,
                "Tahap 2/3: Hash sebagian (64 KB awal + 64 KB akhir)",
                record.name,
            )

            result = self._compute_partial_hash(record)
            if result is None:
                continue
            digest, is_full = result
            record.partial_hash = digest
            if is_full:
                record.full_hash = digest
                record.already_full = True
            partial_groups[(record.size, digest)].append(record)

        partial_candidates: List[FileRecord] = []
        confirmed_small_groups: Dict[str, List[FileRecord]] = defaultdict(list)

        for (_, _), files in partial_groups.items():
            if len(files) < 2:
                continue
            if all(f.already_full for f in files):
                # File <= 128 KB sudah di-hash penuh pada tahap 2
                for f in files:
                    confirmed_small_groups[f.full_hash].append(f)
            else:
                partial_candidates.extend(files)

        self.log_message.emit(
            "INFO",
            f"Tahap 2 selesai: {len(partial_candidates)} file besar lanjut ke SHA-256 penuh"
            + (
                f", {sum(len(v) for v in confirmed_small_groups.values())} file kecil "
                "(≤ 128 KB) sudah terverifikasi."
                if confirmed_small_groups
                else "."
            ),
        )

        # --- Tahap 3: Hash penuh SHA-256 ---
        full_groups: Dict[str, List[FileRecord]] = defaultdict(list)
        for digest, files in confirmed_small_groups.items():
            if len(files) >= 2:
                full_groups[digest].extend(files)

        total_full = len(partial_candidates)
        for idx, record in enumerate(partial_candidates, start=1):
            if self._cancelled:
                self._finish([], total_scanned, cancelled=True)
                return

            self.progress_changed.emit(
                idx,
                total_full,
                "Tahap 3/3: Menghitung SHA-256 penuh",
                record.name,
            )

            if record.already_full and record.full_hash:
                digest = record.full_hash
            else:
                digest = self._compute_full_hash(record)
            if digest is None:
                continue
            record.full_hash = digest
            full_groups[digest].append(record)

        if self._cancelled:
            self._finish([], total_scanned, cancelled=True)
            return

        # Susun hasil akhir: grup duplikat diurutkan berdasarkan ruang hemat terbesar
        duplicate_groups: List[List[FileRecord]] = []
        for files in full_groups.values():
            if len(files) >= 2:
                files.sort(key=lambda r: (r.mtime, r.path.lower()))
                duplicate_groups.append(files)

        duplicate_groups.sort(
            key=lambda g: g[0].size * (len(g) - 1), reverse=True
        )

        self._finish(duplicate_groups, total_scanned, cancelled=False)

    def _finish(
        self,
        groups: List[List[FileRecord]],
        total_scanned: int,
        cancelled: bool,
    ) -> None:
        dup_files = sum(len(g) - 1 for g in groups)
        total_grouped = sum(len(g) for g in groups)
        reclaimable = sum(g[0].size * (len(g) - 1) for g in groups)
        summary = ScanSummary(
            total_scanned=total_scanned,
            duplicate_groups=len(groups),
            duplicate_files=dup_files,
            total_grouped_files=total_grouped,
            reclaimable_bytes=reclaimable,
            error_count=self._error_count,
            cancelled=cancelled,
        )
        if cancelled:
            self.log_message.emit("WARN", "Pemindaian dibatalkan oleh pengguna.")
        else:
            self.log_message.emit(
                "INFO",
                f"Pemindaian selesai: {summary.duplicate_groups} grup duplikat, "
                f"{summary.duplicate_files} file duplikat, "
                f"potensi hemat {format_size(summary.reclaimable_bytes)}.",
            )
        self.scan_finished.emit(groups, summary)


# ---------------------------------------------------------------------------
# Worker Thread: Hapus ke Recycle Bin / Pindahkan File
# ---------------------------------------------------------------------------

class FileActionWorker(QThread):
    """Menjalankan penghapusan ke Recycle Bin atau pemindahan file secara aman."""

    progress_changed = Signal(int, int, str)        # current, total, filename
    log_message = Signal(str, str)                  # level, message
    action_finished = Signal(str, object, object)   # mode, succeeded_paths, error_count

    def __init__(
        self,
        mode: str,                      # "trash" atau "move"
        records: List[FileRecord],
        dest_folder: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode
        self.records = records
        self.dest_folder = dest_folder
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        succeeded: List[str] = []
        errors = 0
        total = len(self.records)

        if self.mode == "trash" and send2trash is None:
            self.log_message.emit(
                "ERROR",
                "Library 'send2trash' belum terpasang. Jalankan: pip install send2trash",
            )
            self.action_finished.emit(self.mode, succeeded, 1)
            return

        if self.mode == "move":
            long_dest = to_long_path(self.dest_folder)
            if not os.path.isdir(long_dest):
                self.log_message.emit(
                    "ERROR", f"Folder tujuan tidak tersedia: {self.dest_folder}"
                )
                self.action_finished.emit(self.mode, succeeded, 1)
                return

        for idx, rec in enumerate(self.records, start=1):
            if self._cancelled:
                self.log_message.emit("WARN", "Operasi file dibatalkan oleh pengguna.")
                break

            self.progress_changed.emit(idx, total, rec.name)
            clean_src = strip_long_path_prefix(os.path.normpath(rec.path))
            long_src = to_long_path(clean_src)

            if not os.path.exists(long_src):
                errors += 1
                self.log_message.emit(
                    "ERROR",
                    f"[Aksi File] File hilang sebelum diproses: {clean_src}",
                )
                continue

            if self.mode == "trash":
                try:
                    # send2trash di Windows memakai Shell API; gunakan path normal
                    send2trash(clean_src)
                    succeeded.append(rec.path)
                    self.log_message.emit(
                        "INFO", f"[Recycle Bin] Dipindahkan ke Recycle Bin: {clean_src}"
                    )
                except Exception as exc:
                    # Coba fallback dengan prefiks long path bila didukung
                    try:
                        if is_windows() and not clean_src.startswith("\\\\?\\"):
                            send2trash(long_src)
                            succeeded.append(rec.path)
                            self.log_message.emit(
                                "INFO",
                                f"[Recycle Bin] Dipindahkan ke Recycle Bin: {clean_src}",
                            )
                        else:
                            raise exc
                    except Exception as inner_exc:
                        errors += 1
                        self.log_message.emit(
                            "ERROR",
                            f"[Recycle Bin] Gagal menghapus {clean_src} — "
                            f"{describe_os_error(inner_exc)}",
                        )
            else:
                try:
                    dest_path = get_unique_destination_path(self.dest_folder, rec.name)
                    if normalize_key_path(clean_src) == normalize_key_path(dest_path):
                        self.log_message.emit(
                            "WARN",
                            f"[Pindah] File sudah berada di folder tujuan: {clean_src}",
                        )
                        continue
                    shutil.move(long_src, to_long_path(dest_path))
                    succeeded.append(rec.path)
                    self.log_message.emit(
                        "INFO", f"[Pindah] {clean_src} -> {dest_path}"
                    )
                except Exception as exc:
                    errors += 1
                    self.log_message.emit(
                        "ERROR",
                        f"[Pindah] Gagal memindahkan {clean_src} — {describe_os_error(exc)}",
                    )

        self.action_finished.emit(self.mode, succeeded, errors)


# ---------------------------------------------------------------------------
# Komponen UI: Item Tree yang Bisa Diurutkan Secara Numerik
# ---------------------------------------------------------------------------

class SortableTreeWidgetItem(QTreeWidgetItem):
    """QTreeWidgetItem kustom agar pengurutan ukuran, tanggal, dan grup akurat."""

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        tree = self.treeWidget()
        if tree is None:
            return super().__lt__(other)
        col = tree.sortColumn()
        left_val = self.data(col, ROLE_SORT_KEY)
        right_val = other.data(col, ROLE_SORT_KEY)
        if left_val is not None and right_val is not None:
            try:
                return left_val < right_val
            except TypeError:
                pass
        return self.text(col).lower() < other.text(col).lower()


class SummaryCard(QFrame):
    """Kartu ringkasan statistik sederhana dan rapi."""

    def __init__(self, title: str, initial_value: str = "0", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("summaryCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("summaryTitle")
        self.value_label = QLabel(initial_value)
        self.value_label.setObjectName("summaryValue")
        font = self.value_label.font()
        font.setPointSize(14)
        font.setBold(True)
        self.value_label.setFont(font)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, text: str) -> None:
        self.value_label.setText(text)


# ---------------------------------------------------------------------------
# Jendela Utama Aplikasi
# ---------------------------------------------------------------------------

class DuplicateFinderWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1220, 820)
        self.setMinimumSize(940, 620)

        self._scan_worker: Optional[DuplicateScanWorker] = None
        self._action_worker: Optional[FileActionWorker] = None
        self._groups: List[List[FileRecord]] = []
        self._total_scanned: int = 0
        self._error_count: int = 0
        self._updating_checks: bool = False

        self._apply_modern_style()
        self._build_ui()
        self._update_controls_state()

        if send2trash is None:
            self._append_log(
                "WARN",
                "Library 'send2trash' tidak ditemukan. Fitur Hapus ke Recycle Bin "
                "membutuhkan: pip install send2trash",
            )
        else:
            self._append_log(
                "INFO",
                "Siap memindai. Tambahkan satu atau beberapa folder lalu klik 'Mulai Pindai'.",
            )

    # -----------------------------------------------------------------------
    # Styling QSS Modern & Rapi
    # -----------------------------------------------------------------------

    def _apply_modern_style(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #F4F6F9;
                color: #1E293B;
                font-family: "Segoe UI", "Inter", Arial, sans-serif;
                font-size: 9.5pt;
            }
            QGroupBox {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                margin-top: 10px;
                padding: 12px 12px 10px 12px;
                font-weight: 600;
                color: #0F172A;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #334155;
            }
            QFrame#summaryCard {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
            }
            QLabel#summaryTitle {
                color: #64748B;
                font-size: 8.5pt;
                font-weight: 500;
                background: transparent;
            }
            QLabel#summaryValue {
                color: #0F172A;
                background: transparent;
            }
            QLabel#headerTitle {
                font-size: 16pt;
                font-weight: 700;
                color: #0F172A;
            }
            QLabel#headerSubtitle {
                font-size: 9pt;
                color: #64748B;
            }
            QListWidget, QTreeWidget, QPlainTextEdit, QLineEdit, QComboBox, QDoubleSpinBox {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 4px 6px;
                selection-background-color: #DBEAFE;
                selection-color: #0F172A;
            }
            QListWidget:focus, QTreeWidget:focus, QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {
                border: 1px solid #2563EB;
            }
            QTreeWidget {
                padding: 0px;
                alternate-background-color: #F8FAFC;
            }
            QHeaderView::section {
                background-color: #F1F5F9;
                color: #334155;
                font-weight: 600;
                border: none;
                border-right: 1px solid #E2E8F0;
                border-bottom: 1px solid #CBD5E1;
                padding: 7px 8px;
            }
            QHeaderView::section:hover {
                background-color: #E2E8F0;
            }
            QPushButton {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: 500;
                color: #1E293B;
            }
            QPushButton:hover {
                background-color: #F1F5F9;
                border-color: #94A3B8;
            }
            QPushButton:pressed {
                background-color: #E2E8F0;
            }
            QPushButton:disabled {
                background-color: #F1F5F9;
                color: #94A3B8;
                border-color: #E2E8F0;
            }
            QPushButton#primaryBtn {
                background-color: #2563EB;
                border: 1px solid #1D4ED8;
                color: #FFFFFF;
                font-weight: 600;
            }
            QPushButton#primaryBtn:hover {
                background-color: #1D4ED8;
            }
            QPushButton#primaryBtn:disabled {
                background-color: #93C5FD;
                border-color: #93C5FD;
                color: #FFFFFF;
            }
            QPushButton#dangerBtn {
                background-color: #DC2626;
                border: 1px solid #B91C1C;
                color: #FFFFFF;
                font-weight: 600;
            }
            QPushButton#dangerBtn:hover {
                background-color: #B91C1C;
            }
            QPushButton#dangerBtn:disabled {
                background-color: #FCA5A5;
                border-color: #FCA5A5;
                color: #FFFFFF;
            }
            QPushButton#cancelBtn {
                background-color: #FEF2F2;
                border: 1px solid #FECACA;
                color: #B91C1C;
                font-weight: 600;
            }
            QPushButton#cancelBtn:hover {
                background-color: #FEE2E2;
            }
            QProgressBar {
                background-color: #E2E8F0;
                border: none;
                border-radius: 5px;
                height: 14px;
                text-align: center;
                font-size: 8pt;
                font-weight: 600;
                color: #0F172A;
            }
            QProgressBar::chunk {
                background-color: #2563EB;
                border-radius: 5px;
            }
            QPlainTextEdit#logBox {
                font-family: "Consolas", "Cascadia Mono", "Courier New", monospace;
                font-size: 8.5pt;
                background-color: #0F172A;
                color: #E2E8F0;
                border: 1px solid #334155;
                padding: 6px;
            }
            QSplitter::handle {
                background-color: #E2E8F0;
                height: 4px;
            }
            QCheckBox {
                spacing: 6px;
                background: transparent;
            }
            """
        )

    # -----------------------------------------------------------------------
    # Pembangunan Antarmuka Pengguna (GUI)
    # -----------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(10)

        # --- Header ---
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title_lbl = QLabel(APP_TITLE)
        title_lbl.setObjectName("headerTitle")
        subtitle_lbl = QLabel(
            "Deteksi akurat 3 tahap (Ukuran → Hash Sebagian 64 KB → SHA-256 Penuh) · "
            "Hapus aman ke Recycle Bin"
        )
        subtitle_lbl.setObjectName("headerSubtitle")
        title_box.addWidget(title_lbl)
        title_box.addWidget(subtitle_lbl)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        self.btn_scan = QPushButton("Mulai Pindai")
        self.btn_scan.setObjectName("primaryBtn")
        self.btn_scan.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView))
        self.btn_scan.setMinimumHeight(36)
        self.btn_scan.clicked.connect(self._start_scan)

        self.btn_cancel = QPushButton("Batal")
        self.btn_cancel.setObjectName("cancelBtn")
        self.btn_cancel.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogCancelButton))
        self.btn_cancel.setMinimumHeight(36)
        self.btn_cancel.clicked.connect(self._cancel_operation)

        header_layout.addWidget(self.btn_scan)
        header_layout.addWidget(self.btn_cancel)
        main_layout.addLayout(header_layout)

        # --- Baris Pengaturan: Folder (kiri) & Filter (kanan) ---
        config_layout = QHBoxLayout()
        config_layout.setSpacing(12)

        # Grup Folder
        folder_group = QGroupBox("Daftar Folder yang Dipindai (Rekursif termasuk Subfolder)")
        folder_vbox = QVBoxLayout(folder_group)
        folder_vbox.setSpacing(8)

        self.folder_list = QListWidget()
        self.folder_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.folder_list.setMinimumHeight(92)
        self.folder_list.setMaximumHeight(120)
        folder_vbox.addWidget(self.folder_list)

        folder_btn_row = QHBoxLayout()
        self.btn_add_folder = QPushButton("Tambah Folder")
        self.btn_add_folder.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon))
        self.btn_add_folder.clicked.connect(self._add_folder)

        self.btn_remove_folder = QPushButton("Hapus Folder")
        self.btn_remove_folder.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
        self.btn_remove_folder.clicked.connect(self._remove_selected_folders)

        self.btn_clear_folders = QPushButton("Bersihkan Daftar")
        self.btn_clear_folders.clicked.connect(self._clear_folders)

        folder_btn_row.addWidget(self.btn_add_folder)
        folder_btn_row.addWidget(self.btn_remove_folder)
        folder_btn_row.addWidget(self.btn_clear_folders)
        folder_btn_row.addStretch()
        folder_vbox.addLayout(folder_btn_row)

        config_layout.addWidget(folder_group, stretch=3)

        # Grup Filter
        filter_group = QGroupBox("Filter & Pengecualian")
        filter_vbox = QVBoxLayout(filter_group)
        filter_vbox.setSpacing(9)

        # Baris ukuran minimum
        size_row = QHBoxLayout()
        size_lbl = QLabel("Abaikan file di bawah ukuran:")
        size_lbl.setMinimumWidth(165)
        self.spin_min_size = QDoubleSpinBox()
        self.spin_min_size.setRange(0.0, 1_000_000.0)
        self.spin_min_size.setDecimals(2)
        self.spin_min_size.setSingleStep(1.0)
        self.spin_min_size.setValue(1.0)
        self.spin_min_size.setMinimumWidth(90)

        self.combo_size_unit = QComboBox()
        for label, _ in SIZE_UNIT_MULTIPLIERS:
            self.combo_size_unit.addItem(label)
        self.combo_size_unit.setCurrentText("KB")
        self.combo_size_unit.setMinimumWidth(70)

        size_row.addWidget(size_lbl)
        size_row.addWidget(self.spin_min_size)
        size_row.addWidget(self.combo_size_unit)
        size_row.addStretch()
        filter_vbox.addLayout(size_row)

        # Baris ekstensi diabaikan
        ext_row = QHBoxLayout()
        ext_lbl = QLabel("Abaikan ekstensi:")
        ext_lbl.setMinimumWidth(165)
        self.edit_ignored_ext = QLineEdit()
        self.edit_ignored_ext.setPlaceholderText("Contoh: .tmp, .log, .bak, .lnk (pisahkan koma)")
        ext_row.addWidget(ext_lbl)
        ext_row.addWidget(self.edit_ignored_ext)
        filter_vbox.addLayout(ext_row)

        # Checkbox folder sistem
        self.chk_skip_system = QCheckBox(
            "Abaikan folder sistem (Windows, Program Files, $Recycle.Bin, AppData, dll.)"
        )
        self.chk_skip_system.setChecked(True)
        filter_vbox.addWidget(self.chk_skip_system)

        filter_vbox.addStretch()
        config_layout.addWidget(filter_group, stretch=2)
        main_layout.addLayout(config_layout)

        # --- Kartu Ringkasan ---
        summary_row = QHBoxLayout()
        summary_row.setSpacing(10)
        self.card_scanned = SummaryCard("Total File Dipindai", "0")
        self.card_groups = SummaryCard("Jumlah Grup Duplikat", "0")
        self.card_dup_files = SummaryCard("Jumlah File Duplikat", "0")
        self.card_savings = SummaryCard("Total Ruang Bisa Dihemat", "0 B")
        summary_row.addWidget(self.card_scanned)
        summary_row.addWidget(self.card_groups)
        summary_row.addWidget(self.card_dup_files)
        summary_row.addWidget(self.card_savings)
        main_layout.addLayout(summary_row)

        # --- Bar Progress Pemindaian ---
        progress_frame = QFrame()
        progress_frame.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; }"
        )
        progress_vbox = QVBoxLayout(progress_frame)
        progress_vbox.setContentsMargins(12, 8, 12, 8)
        progress_vbox.setSpacing(5)

        prog_text_row = QHBoxLayout()
        self.lbl_status = QLabel("Status: Siap")
        self.lbl_status.setStyleSheet("border: none; font-weight: 600; color: #334155;")
        self.lbl_count = QLabel("0 file terproses")
        self.lbl_count.setStyleSheet("border: none; color: #475569;")
        prog_text_row.addWidget(self.lbl_status)
        prog_text_row.addStretch()
        prog_text_row.addWidget(self.lbl_count)
        progress_vbox.addLayout(prog_text_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        progress_vbox.addWidget(self.progress_bar)

        self.lbl_current_file = QLabel("File saat ini: -")
        self.lbl_current_file.setStyleSheet("border: none; color: #64748B; font-size: 8.5pt;")
        self.lbl_current_file.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        progress_vbox.addWidget(self.lbl_current_file)
        main_layout.addWidget(progress_frame)

        # --- Splitter: Tabel Hasil Duplikat & Panel Log ---
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Panel Hasil
        result_container = QWidget()
        result_vbox = QVBoxLayout(result_container)
        result_vbox.setContentsMargins(0, 0, 0, 0)
        result_vbox.setSpacing(8)

        # Toolbar Aksi Hasil
        toolbar_row = QHBoxLayout()
        toolbar_row.setSpacing(8)

        self.btn_auto_select = QPushButton("Pilih Otomatis")
        self.btn_auto_select.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogApplyButton))
        auto_menu = QMenu(self)
        act_oldest = QAction("Simpan yang tertua (centang selainnya)", self)
        act_oldest.triggered.connect(lambda: self._auto_select("oldest"))
        act_newest = QAction("Simpan yang terbaru (centang selainnya)", self)
        act_newest.triggered.connect(lambda: self._auto_select("newest"))
        act_shortest = QAction("Simpan yang path-nya terpendek (centang selainnya)", self)
        act_shortest.triggered.connect(lambda: self._auto_select("shortest"))
        auto_menu.addAction(act_oldest)
        auto_menu.addAction(act_newest)
        auto_menu.addAction(act_shortest)
        self.btn_auto_select.setMenu(auto_menu)

        self.btn_uncheck_all = QPushButton("Kosongkan Centang")
        self.btn_uncheck_all.clicked.connect(self._uncheck_all)

        self.btn_expand_all = QPushButton("Perluas")
        self.btn_expand_all.clicked.connect(lambda: self.tree_results.expandAll())

        self.btn_collapse_all = QPushButton("Ciutkan")
        self.btn_collapse_all.clicked.connect(lambda: self.tree_results.collapseAll())

        self.btn_export_csv = QPushButton("Ekspor CSV")
        self.btn_export_csv.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton))
        self.btn_export_csv.clicked.connect(self._export_csv)

        toolbar_row.addWidget(self.btn_auto_select)
        toolbar_row.addWidget(self.btn_uncheck_all)
        toolbar_row.addWidget(self.btn_expand_all)
        toolbar_row.addWidget(self.btn_collapse_all)
        toolbar_row.addWidget(self.btn_export_csv)
        toolbar_row.addStretch()

        self.lbl_checked_info = QLabel("Tercentang: 0 file (0 B)")
        self.lbl_checked_info.setStyleSheet("color: #334155; font-weight: 600;")
        toolbar_row.addWidget(self.lbl_checked_info)

        self.btn_move_checked = QPushButton("Pindahkan ke Folder...")
        self.btn_move_checked.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        self.btn_move_checked.clicked.connect(self._move_checked_files)

        self.btn_trash_checked = QPushButton("Hapus ke Recycle Bin")
        self.btn_trash_checked.setObjectName("dangerBtn")
        self.btn_trash_checked.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
        self.btn_trash_checked.clicked.connect(self._trash_checked_files)

        toolbar_row.addWidget(self.btn_move_checked)
        toolbar_row.addWidget(self.btn_trash_checked)
        result_vbox.addLayout(toolbar_row)

        # Tree Widget Hasil Duplikat
        self.tree_results = QTreeWidget()
        self.tree_results.setColumnCount(5)
        self.tree_results.setHeaderLabels([
            "Nama File / Grup",
            "Path Lengkap",
            "Ukuran",
            "Tanggal Modifikasi",
            "Hash (SHA-256)",
        ])
        self.tree_results.setAlternatingRowColors(True)
        self.tree_results.setRootIsDecorated(True)
        self.tree_results.setUniformRowHeights(True)
        self.tree_results.setSortingEnabled(True)
        self.tree_results.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_results.customContextMenuRequested.connect(self._show_tree_context_menu)
        self.tree_results.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree_results.itemChanged.connect(self._on_item_changed)

        header = self.tree_results.header()
        header.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_PATH, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_SIZE, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_MODIFIED, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(COL_HASH, QHeaderView.ResizeMode.Stretch)
        self.tree_results.setColumnWidth(COL_NAME, 260)
        self.tree_results.setColumnWidth(COL_PATH, 390)
        self.tree_results.setColumnWidth(COL_SIZE, 110)
        self.tree_results.setColumnWidth(COL_MODIFIED, 155)
        result_vbox.addWidget(self.tree_results)

        hint_lbl = QLabel(
            "Tips: Klik dua kali baris file untuk membuka lokasinya di Windows Explorer · "
            "Klik judul kolom untuk mengurutkan · Klik kanan untuk opsi cepat."
        )
        hint_lbl.setStyleSheet("color: #64748B; font-size: 8.5pt;")
        result_vbox.addWidget(hint_lbl)

        splitter.addWidget(result_container)

        # Panel Log
        log_container = QWidget()
        log_vbox = QVBoxLayout(log_container)
        log_vbox.setContentsMargins(0, 6, 0, 0)
        log_vbox.setSpacing(4)

        log_header_row = QHBoxLayout()
        log_title = QLabel("Log Aktivitas & Error")
        log_title.setStyleSheet("font-weight: 600; color: #334155;")
        self.lbl_error_count = QLabel("0 error")
        self.lbl_error_count.setStyleSheet("color: #64748B; font-size: 8.5pt;")
        self.btn_clear_log = QPushButton("Bersihkan Log")
        self.btn_clear_log.setMaximumHeight(26)
        self.btn_clear_log.setStyleSheet("padding: 2px 10px; font-size: 8.5pt;")
        self.btn_clear_log.clicked.connect(self._clear_log)

        log_header_row.addWidget(log_title)
        log_header_row.addSpacing(8)
        log_header_row.addWidget(self.lbl_error_count)
        log_header_row.addStretch()
        log_header_row.addWidget(self.btn_clear_log)
        log_vbox.addLayout(log_header_row)

        self.log_box = QPlainTextEdit()
        self.log_box.setObjectName("logBox")
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumBlockCount(3000)
        self.log_box.setMinimumHeight(90)
        log_vbox.addWidget(self.log_box)

        splitter.addWidget(log_container)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([430, 125])
        main_layout.addWidget(splitter, stretch=1)

    # -----------------------------------------------------------------------
    # Pengelolaan Daftar Folder
    # -----------------------------------------------------------------------

    def _add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            "Pilih Folder untuk Dipindai",
            "",
            QFileDialog.Option.ShowDirsOnly,
        )
        if not folder:
            return
        clean_folder = strip_long_path_prefix(os.path.normpath(folder))
        norm_new = normalize_key_path(clean_folder)

        for idx in range(self.folder_list.count()):
            existing = self.folder_list.item(idx).text()
            if normalize_key_path(existing) == norm_new:
                self._append_log("WARN", f"Folder sudah ada di daftar: {clean_folder}")
                return

        item = QListWidgetItem(clean_folder)
        item.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        self.folder_list.addItem(item)
        self._append_log("INFO", f"Folder ditambahkan: {clean_folder}")
        self._update_controls_state()

    def _remove_selected_folders(self) -> None:
        selected = self.folder_list.selectedItems()
        if not selected:
            return
        for item in selected:
            row = self.folder_list.row(item)
            self.folder_list.takeItem(row)
        self._update_controls_state()

    def _clear_folders(self) -> None:
        self.folder_list.clear()
        self._update_controls_state()

    # -----------------------------------------------------------------------
    # Kontrol Pemindaian & Threading
    # -----------------------------------------------------------------------

    def _is_busy(self) -> bool:
        scan_running = self._scan_worker is not None and self._scan_worker.isRunning()
        action_running = self._action_worker is not None and self._action_worker.isRunning()
        return scan_running or action_running

    def _get_min_size_bytes(self) -> int:
        val = self.spin_min_size.value()
        idx = self.combo_size_unit.currentIndex()
        multiplier = SIZE_UNIT_MULTIPLIERS[idx][1] if 0 <= idx < len(SIZE_UNIT_MULTIPLIERS) else 1
        return int(round(val * multiplier))

    def _start_scan(self) -> None:
        if self._is_busy():
            return

        folders = [self.folder_list.item(i).text() for i in range(self.folder_list.count())]
        if not folders:
            QMessageBox.warning(
                self,
                "Daftar Folder Kosong",
                "Silakan tambahkan minimal satu folder terlebih dahulu sebelum memindai.",
            )
            return

        config = ScanConfig(
            folders=folders,
            min_size_bytes=self._get_min_size_bytes(),
            skip_system_folders=self.chk_skip_system.isChecked(),
            ignored_extensions=parse_ignored_extensions(self.edit_ignored_ext.text()),
        )

        # Reset tampilan hasil sebelumnya
        self._groups = []
        self._total_scanned = 0
        self._updating_checks = True
        self.tree_results.clear()
        self._updating_checks = False
        self._update_summary_cards(0, 0, 0, 0)
        self._update_checked_summary()

        self.progress_bar.setRange(0, 0)  # Indeterminate saat tahap 1
        self.lbl_status.setText("Status: Memulai pemindaian...")
        self.lbl_count.setText("0 file terproses")
        self.lbl_current_file.setText("File saat ini: -")

        self._scan_worker = DuplicateScanWorker(config, self)
        self._scan_worker.progress_changed.connect(self._on_scan_progress)
        self._scan_worker.log_message.connect(self._append_log)
        self._scan_worker.scan_finished.connect(self._on_scan_finished)
        self._scan_worker.start()
        self._update_controls_state()

    def _cancel_operation(self) -> None:
        if self._scan_worker is not None and self._scan_worker.isRunning():
            self._scan_worker.cancel()
            self.lbl_status.setText("Status: Membatalkan pemindaian...")
            self.btn_cancel.setEnabled(False)
        elif self._action_worker is not None and self._action_worker.isRunning():
            self._action_worker.cancel()
            self.lbl_status.setText("Status: Membatalkan operasi file...")
            self.btn_cancel.setEnabled(False)

    def _on_scan_progress(self, current: int, total: int, stage: str, filename: str) -> None:
        self.lbl_status.setText(f"Status: {stage}")
        if total <= 0:
            if self.progress_bar.maximum() != 0:
                self.progress_bar.setRange(0, 0)
            self.lbl_count.setText(f"{current:,} file terproses".replace(",", "."))
        else:
            if self.progress_bar.maximum() != total:
                self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(current)
            self.lbl_count.setText(
                f"{current:,} / {total:,} file".replace(",", ".")
            )
        self.lbl_current_file.setText(f"File saat ini: {filename or '-'}")

    def _on_scan_finished(self, groups: List[List[FileRecord]], summary: ScanSummary) -> None:
        self._groups = groups
        self._total_scanned = summary.total_scanned

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0 if summary.cancelled else 100)
        self.lbl_current_file.setText("File saat ini: -")

        if summary.cancelled:
            self.lbl_status.setText("Status: Pemindaian dibatalkan")
        else:
            self.lbl_status.setText("Status: Pemindaian selesai")
            self.lbl_count.setText(
                f"{summary.total_scanned:,} file dipindai".replace(",", ".")
            )

        self._populate_tree(groups)
        self._update_summary_cards(
            summary.total_scanned,
            summary.duplicate_groups,
            summary.duplicate_files,
            summary.reclaimable_bytes,
        )
        self._update_checked_summary()

        if self._scan_worker is not None:
            self._scan_worker.deleteLater()
            self._scan_worker = None
        self._update_controls_state()

    # -----------------------------------------------------------------------
    # Menampilkan & Mengelola Tree Hasil Duplikat
    # -----------------------------------------------------------------------

    def _populate_tree(self, groups: List[List[FileRecord]]) -> None:
        self._updating_checks = True
        sorting_was_enabled = self.tree_results.isSortingEnabled()
        self.tree_results.setSortingEnabled(False)
        self.tree_results.clear()

        group_bg = QColor("#EFF6FF")
        group_font = QFont(self.font())
        group_font.setBold(True)

        for group_idx, files in enumerate(groups, start=1):
            if len(files) < 2:
                continue
            file_size = files[0].size
            savings = file_size * (len(files) - 1)
            latest_mtime = max(f.mtime for f in files)
            digest = files[0].full_hash

            group_item = SortableTreeWidgetItem(self.tree_results)
            group_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            )
            group_item.setData(COL_NAME, ROLE_IS_GROUP, True)
            group_item.setData(COL_NAME, ROLE_GROUP_ID, group_idx)

            group_item.setText(
                COL_NAME, f"Grup #{group_idx}  ({len(files)} file)"
            )
            group_item.setData(COL_NAME, ROLE_SORT_KEY, group_idx)

            group_item.setText(
                COL_PATH, f"Potensi hemat: {format_size(savings)}"
            )
            group_item.setData(COL_PATH, ROLE_SORT_KEY, savings)

            group_item.setText(COL_SIZE, format_size(file_size))
            group_item.setData(COL_SIZE, ROLE_SORT_KEY, file_size)

            group_item.setText(COL_MODIFIED, format_timestamp(latest_mtime))
            group_item.setData(COL_MODIFIED, ROLE_SORT_KEY, latest_mtime)

            group_item.setText(COL_HASH, digest)
            group_item.setData(COL_HASH, ROLE_SORT_KEY, digest)

            for col in range(5):
                group_item.setBackground(col, group_bg)
                group_item.setFont(col, group_font)
                group_item.setForeground(col, QColor("#1E3A8A"))

            for rec in files:
                child = SortableTreeWidgetItem(group_item)
                child.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsUserCheckable
                )
                child.setCheckState(COL_NAME, Qt.CheckState.Unchecked)
                child.setData(COL_NAME, ROLE_IS_GROUP, False)
                child.setData(COL_NAME, ROLE_FILE_INFO, rec)

                child.setText(COL_NAME, rec.name)
                child.setData(COL_NAME, ROLE_SORT_KEY, rec.name.lower())

                child.setText(COL_PATH, rec.path)
                child.setData(COL_PATH, ROLE_SORT_KEY, rec.path.lower())
                child.setToolTip(COL_PATH, rec.path)

                child.setText(COL_SIZE, format_size(rec.size))
                child.setData(COL_SIZE, ROLE_SORT_KEY, rec.size)
                child.setTextAlignment(COL_SIZE, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                child.setText(COL_MODIFIED, format_timestamp(rec.mtime))
                child.setData(COL_MODIFIED, ROLE_SORT_KEY, rec.mtime)

                child.setText(COL_HASH, rec.full_hash)
                child.setData(COL_HASH, ROLE_SORT_KEY, rec.full_hash)
                child.setToolTip(COL_HASH, rec.full_hash)

            group_item.setExpanded(True)

        self.tree_results.setSortingEnabled(sorting_was_enabled)
        self._updating_checks = False

    def _refresh_group_headers_and_summary(self) -> None:
        """Memperbarui label grup, menghapus grup yang tersisa < 2 file, dan hitung ulang ringkasan."""
        self._updating_checks = True
        self.tree_results.setSortingEnabled(False)

        remaining_groups: List[List[FileRecord]] = []
        top_index = 0
        while top_index < self.tree_results.topLevelItemCount():
            g_item = self.tree_results.topLevelItem(top_index)
            child_count = g_item.childCount()
            if child_count < 2:
                self.tree_results.takeTopLevelItem(top_index)
                continue

            files_in_group: List[FileRecord] = []
            for c_idx in range(child_count):
                rec: Optional[FileRecord] = g_item.child(c_idx).data(COL_NAME, ROLE_FILE_INFO)
                if rec is not None:
                    files_in_group.append(rec)
            remaining_groups.append(files_in_group)

            group_num = top_index + 1
            file_size = files_in_group[0].size
            savings = file_size * (len(files_in_group) - 1)
            latest_mtime = max(f.mtime for f in files_in_group)

            g_item.setText(COL_NAME, f"Grup #{group_num}  ({len(files_in_group)} file)")
            g_item.setData(COL_NAME, ROLE_SORT_KEY, group_num)
            g_item.setData(COL_NAME, ROLE_GROUP_ID, group_num)
            g_item.setText(COL_PATH, f"Potensi hemat: {format_size(savings)}")
            g_item.setData(COL_PATH, ROLE_SORT_KEY, savings)
            g_item.setText(COL_SIZE, format_size(file_size))
            g_item.setData(COL_SIZE, ROLE_SORT_KEY, file_size)
            g_item.setText(COL_MODIFIED, format_timestamp(latest_mtime))
            g_item.setData(COL_MODIFIED, ROLE_SORT_KEY, latest_mtime)

            top_index += 1

        self._groups = remaining_groups
        dup_files = sum(len(g) - 1 for g in remaining_groups)
        reclaimable = sum(g[0].size * (len(g) - 1) for g in remaining_groups)

        self.tree_results.setSortingEnabled(True)
        self._updating_checks = False

        self._update_summary_cards(
            self._total_scanned, len(remaining_groups), dup_files, reclaimable
        )
        self._update_checked_summary()

    def _update_summary_cards(
        self,
        total_scanned: int,
        dup_groups: int,
        dup_files: int,
        reclaimable_bytes: int,
    ) -> None:
        self.card_scanned.set_value(f"{total_scanned:,}".replace(",", "."))
        self.card_groups.set_value(f"{dup_groups:,}".replace(",", "."))
        self.card_dup_files.set_value(f"{dup_files:,}".replace(",", "."))
        self.card_savings.set_value(format_size(reclaimable_bytes))

    def _get_checked_items(self) -> List[Tuple[QTreeWidgetItem, FileRecord]]:
        checked: List[Tuple[QTreeWidgetItem, FileRecord]] = []
        for g_idx in range(self.tree_results.topLevelItemCount()):
            g_item = self.tree_results.topLevelItem(g_idx)
            for c_idx in range(g_item.childCount()):
                child = g_item.child(c_idx)
                if child.checkState(COL_NAME) == Qt.CheckState.Checked:
                    rec = child.data(COL_NAME, ROLE_FILE_INFO)
                    if rec is not None:
                        checked.append((child, rec))
        return checked

    def _find_fully_checked_groups(self) -> int:
        """Menghitung jumlah grup di mana SEMUA file di dalamnya tercentang."""
        full_count = 0
        for g_idx in range(self.tree_results.topLevelItemCount()):
            g_item = self.tree_results.topLevelItem(g_idx)
            if g_item.childCount() == 0:
                continue
            all_checked = all(
                g_item.child(c_idx).checkState(COL_NAME) == Qt.CheckState.Checked
                for c_idx in range(g_item.childCount())
            )
            if all_checked:
                full_count += 1
        return full_count

    def _update_checked_summary(self) -> None:
        checked = self._get_checked_items()
        total_bytes = sum(rec.size for _, rec in checked)
        count_str = f"{len(checked):,}".replace(",", ".")
        self.lbl_checked_info.setText(
            f"Tercentang: {count_str} file ({format_size(total_bytes)})"
        )
        self._update_controls_state()

    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._updating_checks or column != COL_NAME:
            return
        if item.data(COL_NAME, ROLE_IS_GROUP):
            return
        self._update_checked_summary()

    # -----------------------------------------------------------------------
    # Pilih Otomatis & Interaksi Baris
    # -----------------------------------------------------------------------

    def _auto_select(self, strategy: str) -> None:
        if self.tree_results.topLevelItemCount() == 0:
            return

        self._updating_checks = True
        for g_idx in range(self.tree_results.topLevelItemCount()):
            g_item = self.tree_results.topLevelItem(g_idx)
            children: List[Tuple[QTreeWidgetItem, FileRecord]] = []
            for c_idx in range(g_item.childCount()):
                child = g_item.child(c_idx)
                rec = child.data(COL_NAME, ROLE_FILE_INFO)
                if rec is not None:
                    children.append((child, rec))
            if len(children) < 2:
                continue

            if strategy == "oldest":
                keep_pair = min(children, key=lambda pair: (pair[1].mtime, pair[1].path.lower()))
            elif strategy == "newest":
                keep_pair = max(children, key=lambda pair: (pair[1].mtime, -len(pair[1].path)))
            else:  # shortest
                keep_pair = min(
                    children, key=lambda pair: (len(pair[1].path), pair[1].mtime, pair[1].path.lower())
                )

            keep_item = keep_pair[0]
            for child, _ in children:
                child.setCheckState(
                    COL_NAME,
                    Qt.CheckState.Unchecked if child is keep_item else Qt.CheckState.Checked,
                )

        self._updating_checks = False
        label_map = {
            "oldest": "Simpan yang tertua",
            "newest": "Simpan yang terbaru",
            "shortest": "Simpan yang path-nya terpendek",
        }
        self._append_log("INFO", f"Pilih otomatis diterapkan: {label_map.get(strategy, strategy)}.")
        self._update_checked_summary()

    def _uncheck_all(self) -> None:
        self._updating_checks = True
        for g_idx in range(self.tree_results.topLevelItemCount()):
            g_item = self.tree_results.topLevelItem(g_idx)
            for c_idx in range(g_item.childCount()):
                g_item.child(c_idx).setCheckState(COL_NAME, Qt.CheckState.Unchecked)
        self._updating_checks = False
        self._update_checked_summary()

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        if item.data(COL_NAME, ROLE_IS_GROUP):
            return
        rec: Optional[FileRecord] = item.data(COL_NAME, ROLE_FILE_INFO)
        if rec is None:
            return
        ok, message = open_in_explorer(rec.path)
        if not ok and message:
            self._append_log("WARN", f"[Explorer] {rec.path} — {message}")
            QMessageBox.information(self, "Informasi", message)

    def _show_tree_context_menu(self, pos: QPoint) -> None:
        item = self.tree_results.itemAt(pos)
        if item is None or item.data(COL_NAME, ROLE_IS_GROUP):
            return
        rec: Optional[FileRecord] = item.data(COL_NAME, ROLE_FILE_INFO)
        if rec is None:
            return

        menu = QMenu(self)
        act_open = menu.addAction("Buka di Windows Explorer")
        act_copy = menu.addAction("Salin Path Lengkap")
        menu.addSeparator()
        is_checked = item.checkState(COL_NAME) == Qt.CheckState.Checked
        act_toggle = menu.addAction("Hapus Centang" if is_checked else "Centang File Ini")

        chosen = menu.exec(self.tree_results.viewport().mapToGlobal(pos))
        if chosen == act_open:
            ok, msg = open_in_explorer(rec.path)
            if not ok and msg:
                self._append_log("WARN", f"[Explorer] {rec.path} — {msg}")
        elif chosen == act_copy:
            QApplication.clipboard().setText(rec.path)
            self._append_log("INFO", f"Path disalin ke clipboard: {rec.path}")
        elif chosen == act_toggle:
            item.setCheckState(
                COL_NAME, Qt.CheckState.Unchecked if is_checked else Qt.CheckState.Checked
            )

    # -----------------------------------------------------------------------
    # Eksekusi Hapus ke Recycle Bin & Pindahkan File
    # -----------------------------------------------------------------------

    def _confirm_file_action(
        self,
        action_title: str,
        action_desc: str,
        records: List[FileRecord],
        size_label: str = "Total ukuran ruang yang akan dibebaskan",
    ) -> bool:
        total_bytes = sum(r.size for r in records)
        count_str = f"{len(records):,}".replace(",", ".")
        all_checked_groups = self._find_fully_checked_groups()

        warning_extra = ""
        if all_checked_groups > 0:
            warning_extra = (
                f"\n\nPERINGATAN: Pada {all_checked_groups} grup duplikat, SEMUA file "
                "tercentang sehingga tidak ada salinan tersisa di grup tersebut!"
            )

        dialog = QDialog(self)
        dialog.setWindowTitle(action_title)
        dialog.setMinimumWidth(430)
        vbox = QVBoxLayout(dialog)
        vbox.setSpacing(12)

        msg = QLabel(
            f"{action_desc}\n\n"
            f"• Jumlah file: {count_str} file\n"
            f"• {size_label}: {format_size(total_bytes)}"
            f"{warning_extra}"
        )
        msg.setWordWrap(True)
        vbox.addWidget(msg)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Yes | QDialogButtonBox.StandardButton.No
        )
        yes_btn = buttons.button(QDialogButtonBox.StandardButton.Yes)
        no_btn = buttons.button(QDialogButtonBox.StandardButton.No)
        yes_btn.setText("Lanjutkan")
        no_btn.setText("Batal")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        vbox.addWidget(buttons)

        return dialog.exec() == QDialog.DialogCode.Accepted

    def _trash_checked_files(self) -> None:
        if self._is_busy():
            return
        if send2trash is None:
            QMessageBox.critical(
                self,
                "Library Belum Terpasang",
                "Library 'send2trash' wajib terpasang agar penghapusan aman ke Recycle Bin.\n"
                "Jalankan perintah:\n\npip install send2trash",
            )
            return

        checked = self._get_checked_items()
        if not checked:
            QMessageBox.information(
                self,
                "Belum Ada File Tercentang",
                "Silakan centang minimal satu file terlebih dahulu.",
            )
            return

        records = [rec for _, rec in checked]
        confirmed = self._confirm_file_action(
            "Konfirmasi Hapus ke Recycle Bin",
            "File yang dicentang akan dikirim ke Recycle Bin Windows (tidak dihapus permanen).",
            records,
        )
        if not confirmed:
            return

        self._run_file_action("trash", records, "")

    def _move_checked_files(self) -> None:
        if self._is_busy():
            return
        checked = self._get_checked_items()
        if not checked:
            QMessageBox.information(
                self,
                "Belum Ada File Tercentang",
                "Silakan centang minimal satu file terlebih dahulu.",
            )
            return

        dest_folder = QFileDialog.getExistingDirectory(
            self,
            "Pilih Folder Tujuan Pemindahan",
            "",
            QFileDialog.Option.ShowDirsOnly,
        )
        if not dest_folder:
            return
        clean_dest = strip_long_path_prefix(os.path.normpath(dest_folder))

        records = [rec for _, rec in checked]
        confirmed = self._confirm_file_action(
            "Konfirmasi Pindahkan File",
            f"File yang dicentang akan dipindahkan ke:\n{clean_dest}",
            records,
            size_label="Total ukuran file yang dipindahkan",
        )
        if not confirmed:
            return

        self._run_file_action("move", records, clean_dest)

    def _run_file_action(self, mode: str, records: List[FileRecord], dest_folder: str) -> None:
        self.progress_bar.setRange(0, len(records))
        self.progress_bar.setValue(0)
        label = "Menghapus ke Recycle Bin..." if mode == "trash" else "Memindahkan file..."
        self.lbl_status.setText(f"Status: {label}")
        self.lbl_count.setText(f"0 / {len(records)} file")

        self._action_worker = FileActionWorker(mode, records, dest_folder, self)
        self._action_worker.progress_changed.connect(self._on_action_progress)
        self._action_worker.log_message.connect(self._append_log)
        self._action_worker.action_finished.connect(self._on_action_finished)
        self._action_worker.start()
        self._update_controls_state()

    def _on_action_progress(self, current: int, total: int, filename: str) -> None:
        self.progress_bar.setValue(current)
        self.lbl_count.setText(f"{current:,} / {total:,} file".replace(",", "."))
        self.lbl_current_file.setText(f"File saat ini: {filename}")

    def _on_action_finished(
        self, mode: str, succeeded_paths: List[str], errors: int
    ) -> None:
        succeeded_set = set(succeeded_paths)

        # Hapus baris file yang berhasil diproses dari tree
        self._updating_checks = True
        for g_idx in range(self.tree_results.topLevelItemCount()):
            g_item = self.tree_results.topLevelItem(g_idx)
            c_idx = g_item.childCount() - 1
            while c_idx >= 0:
                child = g_item.child(c_idx)
                rec: Optional[FileRecord] = child.data(COL_NAME, ROLE_FILE_INFO)
                if rec is not None and rec.path in succeeded_set:
                    g_item.removeChild(child)
                c_idx -= 1
        self._updating_checks = False

        self._refresh_group_headers_and_summary()

        action_name = "dihapus ke Recycle Bin" if mode == "trash" else "dipindahkan"
        self.lbl_status.setText(
            f"Status: Selesai ({len(succeeded_paths)} file {action_name})"
        )
        self.lbl_current_file.setText("File saat ini: -")

        if self._action_worker is not None:
            self._action_worker.deleteLater()
            self._action_worker = None
        self._update_controls_state()

        summary_msg = f"Berhasil: {len(succeeded_paths)} file {action_name}."
        if errors > 0:
            summary_msg += f"\nGagal: {errors} file (lihat panel Log untuk detail)."
            QMessageBox.warning(self, "Operasi Selesai dengan Catatan", summary_msg)
        else:
            QMessageBox.information(self, "Operasi Selesai", summary_msg)

    # -----------------------------------------------------------------------
    # Ekspor CSV
    # -----------------------------------------------------------------------

    def _export_csv(self) -> None:
        if self.tree_results.topLevelItemCount() == 0:
            QMessageBox.information(
                self,
                "Tidak Ada Data",
                "Belum ada hasil duplikat untuk diekspor.",
            )
            return

        default_name = f"hasil_duplikat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Hasil ke CSV",
            default_name,
            "File CSV (*.csv);;Semua File (*.*)",
        )
        if not save_path:
            return

        try:
            with open(to_long_path(save_path), "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Grup",
                    "Status Centang",
                    "Nama File",
                    "Path Lengkap",
                    "Ukuran (Byte)",
                    "Ukuran",
                    "Tanggal Modifikasi",
                    "Hash SHA-256",
                ])
                for g_idx in range(self.tree_results.topLevelItemCount()):
                    g_item = self.tree_results.topLevelItem(g_idx)
                    group_num = g_idx + 1
                    for c_idx in range(g_item.childCount()):
                        child = g_item.child(c_idx)
                        rec: Optional[FileRecord] = child.data(COL_NAME, ROLE_FILE_INFO)
                        if rec is None:
                            continue
                        status = (
                            "Tercentang"
                            if child.checkState(COL_NAME) == Qt.CheckState.Checked
                            else "Disimpan"
                        )
                        writer.writerow([
                            group_num,
                            status,
                            rec.name,
                            rec.path,
                            rec.size,
                            format_size(rec.size),
                            format_timestamp(rec.mtime),
                            rec.full_hash,
                        ])
            self._append_log("INFO", f"Hasil berhasil diekspor ke CSV: {save_path}")
            QMessageBox.information(
                self, "Ekspor Berhasil", f"File CSV berhasil disimpan di:\n{save_path}"
            )
        except Exception as exc:
            err_msg = describe_os_error(exc)
            self._append_log("ERROR", f"[Ekspor CSV] {save_path} — {err_msg}")
            QMessageBox.critical(
                self, "Gagal Ekspor CSV", f"Tidak dapat menyimpan file CSV:\n{err_msg}"
            )

    # -----------------------------------------------------------------------
    # Panel Log & State Tombol
    # -----------------------------------------------------------------------

    def _append_log(self, level: str, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        tag = level.upper()
        if tag == "ERROR":
            self._error_count += 1
            self.lbl_error_count.setText(f"{self._error_count} error")
        self.log_box.appendPlainText(f"[{timestamp}] [{tag}] {message}")

    def _clear_log(self) -> None:
        self.log_box.clear()
        self._error_count = 0
        self.lbl_error_count.setText("0 error")

    def _update_controls_state(self) -> None:
        busy = self._is_busy()
        has_folders = self.folder_list.count() > 0
        has_results = self.tree_results.topLevelItemCount() > 0
        has_checked = len(self._get_checked_items()) > 0

        self.btn_scan.setEnabled((not busy) and has_folders)
        self.btn_cancel.setEnabled(busy)

        self.btn_add_folder.setEnabled(not busy)
        self.btn_remove_folder.setEnabled((not busy) and has_folders)
        self.btn_clear_folders.setEnabled((not busy) and has_folders)
        self.spin_min_size.setEnabled(not busy)
        self.combo_size_unit.setEnabled(not busy)
        self.edit_ignored_ext.setEnabled(not busy)
        self.chk_skip_system.setEnabled(not busy)

        self.btn_auto_select.setEnabled((not busy) and has_results)
        self.btn_uncheck_all.setEnabled((not busy) and has_results)
        self.btn_expand_all.setEnabled((not busy) and has_results)
        self.btn_collapse_all.setEnabled((not busy) and has_results)
        self.btn_export_csv.setEnabled((not busy) and has_results)

        self.btn_move_checked.setEnabled((not busy) and has_checked)
        self.btn_trash_checked.setEnabled((not busy) and has_checked)

    # -----------------------------------------------------------------------
    # Penutupan Jendela Secara Aman
    # -----------------------------------------------------------------------

    def closeEvent(self, event) -> None:
        if self._is_busy():
            reply = QMessageBox.question(
                self,
                "Proses Masih Berjalan",
                "Pemindaian atau operasi file masih berlangsung. Batalkan proses dan keluar?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

            if self._scan_worker is not None and self._scan_worker.isRunning():
                self._scan_worker.cancel()
                self._scan_worker.wait(5000)
            if self._action_worker is not None and self._action_worker.isRunning():
                self._action_worker.cancel()
                self._action_worker.wait(5000)

        event.accept()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> int:
    # Menjaga skalabilitas DPI tinggi pada monitor Windows modern
    if hasattr(Qt.HighDpiScaleFactorRoundingPolicy, "PassThrough"):
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setStyle("Fusion")

    window = DuplicateFinderWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
