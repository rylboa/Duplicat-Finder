import { useMemo, useRef, useState } from 'react';
import { Check, Copy, Download, Search, X } from 'lucide-react';
import { copyToClipboard, downloadTextFile } from '../utils/download';

interface CodeViewerProps {
  filename: string;
  content: string;
  subtitle: string;
  showSections?: boolean;
}

interface CodeSection {
  label: string;
  line: number;
}

const SECTION_REGEX = /^(class|def)\s+([A-Za-z_][A-Za-z0-9_]*)/;

export function CodeViewer({ filename, content, subtitle, showSections = false }: CodeViewerProps) {
  const [searchTerm, setSearchTerm] = useState('');
  const [copied, setCopied] = useState(false);
  const [activeLine, setActiveLine] = useState<number | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const lines = useMemo(() => content.split('\n'), [content]);

  const sections = useMemo<CodeSection[]>(() => {
    if (!showSections) return [];
    const found: CodeSection[] = [];
    lines.forEach((line, index) => {
      const match = line.match(SECTION_REGEX);
      if (match) {
        found.push({
          label: `${match[1] === 'class' ? 'class' : 'def'} ${match[2]}`,
          line: index + 1,
        });
      }
    });
    return found;
  }, [lines, showSections]);

  const matchLines = useMemo(() => {
    const query = searchTerm.trim().toLowerCase();
    if (!query) return new Set<number>();
    const hits = new Set<number>();
    lines.forEach((line, idx) => {
      if (line.toLowerCase().includes(query)) {
        hits.add(idx + 1);
      }
    });
    return hits;
  }, [lines, searchTerm]);

  const jumpToLine = (lineNumber: number) => {
    setActiveLine(lineNumber);
    const el = scrollRef.current?.querySelector(`[data-line="${lineNumber}"]`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const handleCopy = async () => {
    const ok = await copyToClipboard(content);
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }
  };

  const handleDownload = () => {
    const mime = filename.endsWith('.py') ? 'text/x-python;charset=utf-8' : 'text/plain;charset=utf-8';
    downloadTextFile(filename, content, mime);
  };

  const firstMatchLine = useMemo(() => {
    if (matchLines.size === 0) return null;
    return Array.from(matchLines)[0];
  }, [matchLines]);

  return (
    <div className="flex flex-col lg:flex-row gap-4 items-stretch min-h-[580px]">
      {showSections && sections.length > 0 && (
        <aside className="lg:w-64 shrink-0 bg-white border border-slate-200 rounded-lg overflow-hidden flex flex-col">
          <div className="px-4 py-3 border-b border-slate-200">
            <h3 className="text-xs font-semibold text-slate-700">Daftar Kelas & Fungsi</h3>
            <p className="text-xs text-slate-500 mt-0.5 tabular-nums">{sections.length} simbol utama</p>
          </div>
          <nav className="overflow-y-auto max-h-[560px] p-2 space-y-0.5">
            {sections.map((section) => (
              <button
                key={`${section.label}-${section.line}`}
                type="button"
                onClick={() => jumpToLine(section.line)}
                className={`w-full text-left px-2.5 py-1.5 rounded text-xs font-mono flex items-center justify-between gap-2 transition-colors whitespace-nowrap ${
                  activeLine === section.line
                    ? 'bg-blue-50 text-blue-700 font-semibold'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <span className="truncate">{section.label}</span>
                <span className="text-[11px] text-slate-400 tabular-nums shrink-0">{section.line}</span>
              </button>
            ))}
          </nav>
        </aside>
      )}

      <div className="flex-1 min-w-0 bg-white border border-slate-200 rounded-lg overflow-hidden flex flex-col">
        <div className="px-4 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-sm">
              <span className="font-mono font-semibold text-slate-900">{filename}</span>
              <span className="text-slate-300" aria-hidden="true">·</span>
              <span className="text-xs text-slate-500 tabular-nums">
                {lines.length.toLocaleString('id-ID')} baris
              </span>
              <span className="text-slate-300" aria-hidden="true">·</span>
              <span className="text-xs text-slate-500">{subtitle}</span>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <div className="relative flex items-center">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 pointer-events-none" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && firstMatchLine !== null) {
                    jumpToLine(firstMatchLine);
                  }
                }}
                placeholder="Cari di dalam kode..."
                className="pl-8 pr-7 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md w-48 focus:outline-none focus:border-blue-600 focus:bg-white transition-colors"
              />
              {searchTerm && (
                <button
                  type="button"
                  aria-label="Hapus pencarian"
                  onClick={() => setSearchTerm('')}
                  className="absolute right-2 text-slate-400 hover:text-slate-600"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {searchTerm && (
              <button
                type="button"
                disabled={firstMatchLine === null}
                onClick={() => firstMatchLine !== null && jumpToLine(firstMatchLine)}
                className="px-2.5 py-1.5 text-xs text-slate-600 hover:text-slate-900 bg-slate-100 rounded-md tabular-nums whitespace-nowrap shrink-0 disabled:opacity-50"
              >
                {matchLines.size} cocok
              </button>
            )}

            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Tersalin' : 'Salin Semua'}
            </button>

            <button
              type="button"
              onClick={handleDownload}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0"
            >
              <Download className="w-3.5 h-3.5" />
              Unduh {filename}
            </button>
          </div>
        </div>

        <div
          ref={scrollRef}
          className="flex-1 overflow-auto bg-[#0f172a] text-slate-100 font-mono text-xs leading-relaxed max-h-[640px]"
        >
          <table className="w-full border-collapse">
            <tbody>
              {lines.map((line, index) => {
                const lineNum = index + 1;
                const isHit = matchLines.has(lineNum);
                const isActive = activeLine === lineNum;
                return (
                  <tr
                    key={lineNum}
                    data-line={lineNum}
                    className={
                      isActive
                        ? 'bg-blue-900/50'
                        : isHit
                        ? 'bg-amber-900/35'
                        : 'hover:bg-slate-800/50'
                    }
                  >
                    <td className="select-none text-right pr-4 pl-3 py-px text-slate-500 border-r border-slate-800 align-top w-12 tabular-nums">
                      {lineNum}
                    </td>
                    <td className="pl-4 pr-4 py-px whitespace-pre text-slate-100">{line || ' '}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
