import { useState } from 'react';
import { Download } from 'lucide-react';
import mainPyCode from '../main.py?raw';
import requirementsCode from '../requirements.txt?raw';
import { CodeViewer } from './components/CodeViewer';
import { DesktopPreview } from './components/DesktopPreview';
import { SetupGuide } from './components/SetupGuide';
import { downloadTextFile } from './utils/download';

type TabKey = 'preview' | 'main' | 'requirements' | 'guide';

const NAV_ITEMS: { key: TabKey; label: string }[] = [
  { key: 'preview', label: 'Pratinjau GUI' },
  { key: 'main', label: 'Kode main.py' },
  { key: 'requirements', label: 'requirements.txt' },
  { key: 'guide', label: 'Panduan Build' },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('preview');

  return (
    <div className="min-h-screen flex flex-col bg-[#f4f6f9] text-slate-900">
      {/* 3-Zone Top Bar Contract */}
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200">
        <div className="max-w-[1280px] mx-auto px-6 h-16 flex items-center justify-between gap-8">
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              setActiveTab('preview');
            }}
            className="text-base font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0"
          >
            Pencari File Duplikat
          </a>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => setActiveTab(item.key)}
                className={`whitespace-nowrap shrink-0 py-1 transition-colors border-b-2 ${
                  activeTab === item.key
                    ? 'text-blue-700 border-blue-700'
                    : 'text-slate-600 border-transparent hover:text-slate-900'
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>

          <div className="flex items-center shrink-0">
            <button
              type="button"
              onClick={() => downloadTextFile('main.py', mainPyCode, 'text/x-python;charset=utf-8')}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0"
            >
              <Download className="w-3.5 h-3.5" />
              Unduh main.py
            </button>
          </div>
        </div>

        {/* Mobile navigation row */}
        <div className="md:hidden border-t border-slate-100 px-4 py-2 flex items-center gap-4 overflow-x-auto">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setActiveTab(item.key)}
              className={`text-xs font-medium whitespace-nowrap shrink-0 pb-1 border-b-2 ${
                activeTab === item.key
                  ? 'text-blue-700 border-blue-700'
                  : 'text-slate-600 border-transparent'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </header>

      <main id="top" className="flex-1 max-w-[1280px] w-full mx-auto px-6 py-8 space-y-6">
        <section className="space-y-2">
          <h1
            className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 max-w-3xl"
            style={{ textWrap: 'balance' }}
          >
            Aplikasi Desktop Windows Pencari File Duplikat
          </h1>
          <p className="text-sm text-slate-600 max-w-3xl leading-relaxed">
            Ditulis utuh dalam satu file <span className="font-mono text-slate-800">main.py</span> menggunakan Python 3.12 dan PySide6 tanpa database maupun koneksi internet, siap dikemas menjadi <span className="font-mono text-slate-800">.exe</span> dengan PyInstaller.
          </p>
        </section>

        {activeTab === 'preview' && <DesktopPreview />}
        {activeTab === 'main' && (
          <CodeViewer
            filename="main.py"
            content={mainPyCode}
            subtitle="Python 3.12 · PySide6 · Tanpa database"
            showSections
          />
        )}
        {activeTab === 'requirements' && (
          <CodeViewer
            filename="requirements.txt"
            content={requirementsCode}
            subtitle="Daftar paket open-source Windows"
          />
        )}
        {activeTab === 'guide' && (
          <SetupGuide mainPy={mainPyCode} requirementsTxt={requirementsCode} />
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white mt-auto">
        <div className="max-w-[1280px] mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
          <span>Python 3.12 · PySide6 · send2trash · PyInstaller</span>
          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={() => downloadTextFile('requirements.txt', requirementsCode)}
              className="hover:text-slate-900 whitespace-nowrap shrink-0"
            >
              Unduh requirements.txt
            </button>
            <button
              type="button"
              onClick={() => downloadTextFile('main.py', mainPyCode, 'text/x-python;charset=utf-8')}
              className="hover:text-slate-900 whitespace-nowrap shrink-0"
            >
              Unduh main.py
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
