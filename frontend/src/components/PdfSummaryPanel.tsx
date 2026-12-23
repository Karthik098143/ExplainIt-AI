import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  AlertTriangle,
  BookOpen,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  FileText,
  Loader2,
  RefreshCw,
  Sparkles,
  X,
} from 'lucide-react';
import type { PdfDocument, PdfSummaryType, SupportedLanguage } from '../types/chat';
import { PDF_SUMMARY_TABS, SUPPORTED_LANGUAGES } from '../utils/constants';
import { formatBytes } from './PdfAttachmentBar';

interface PdfSummaryPanelProps {
  document: PdfDocument;
  isOpen: boolean;
  selectedSummaryType: PdfSummaryType;
  selectedLanguage: SupportedLanguage;
  isLoading: boolean;
  onSelectSummaryType: (type: PdfSummaryType) => void;
  onSelectLanguage: (lang: SupportedLanguage) => void;
  onGenerateSummary: (type: PdfSummaryType, language: SupportedLanguage, forceRefresh?: boolean) => void;
  onAskChapter: (chapterTitle: string, page: number) => void;
  onCopySummary: (text: string) => void;
  onClose: () => void;
}

export function PdfSummaryPanel({
  document,
  isOpen,
  selectedSummaryType,
  selectedLanguage,
  isLoading,
  onSelectSummaryType,
  onSelectLanguage,
  onGenerateSummary,
  onAskChapter,
  onCopySummary,
  onClose,
}: PdfSummaryPanelProps) {
  const [copied, setCopied] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  if (!isOpen) return null;

  const cacheKey = `${selectedSummaryType}:${selectedLanguage}`;
  const activeContent = document.summaries[cacheKey] || '';
  const activeStats = document.summary_stats?.[cacheKey] || null;
  const report = document.extraction_report;
  const activeTabInfo = PDF_SUMMARY_TABS.find((t) => t.id === selectedSummaryType);
  const unprocessedCount =
    (report?.pages_requiring_ocr.length || 0) + (report?.pages_failed.length || 0);

  const handleCopy = () => {
    if (!activeContent) return;
    onCopySummary(activeContent);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  };

  const handleDownload = () => {
    if (!activeContent) return;
    const baseName = document.original_filename.replace(/\.pdf$/i, '');
    const filename = `${baseName}_${selectedSummaryType}_${selectedLanguage.toLowerCase()}.md`;
    const header = `# ${document.original_filename} — ${activeTabInfo?.label || selectedSummaryType} (${selectedLanguage})\n\n`;
    const blob = new Blob([header + activeContent], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = window.document.createElement('a');
    a.href = url;
    a.download = filename;
    window.document.body.appendChild(a);
    a.click();
    window.document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="max-w-3xl mx-auto px-4 pt-4">
      <div className="rounded-2xl border border-[#8B5CF6]/35 bg-[var(--bg-card)] shadow-lg overflow-hidden">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-[var(--border-color)] bg-gradient-to-r from-[#8B5CF6]/10 to-[#6366F1]/10">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] flex items-center justify-center text-white shrink-0">
              <BookOpen className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-sm font-semibold text-[var(--text-main)] truncate">
                PDF Study Studio — {document.original_filename}
              </div>
              <div className="text-[11px] text-[var(--text-subtle)]">
                {document.page_count} pages • {formatBytes(document.file_size)}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <select
              aria-label="Summary language"
              value={selectedLanguage}
              onChange={(e) => {
                const nextLang = e.target.value as SupportedLanguage;
                onSelectLanguage(nextLang);
                if (!document.is_scanned) {
                  onGenerateSummary(selectedSummaryType, nextLang);
                }
              }}
              className="px-2 py-1 rounded-lg border border-[var(--border-color)] bg-[var(--bg-sidebar)] text-xs text-[var(--text-main)] outline-none cursor-pointer"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.id} value={lang.id}>
                  {lang.id} ({lang.nativeLabel})
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              aria-label={collapsed ? 'Expand summary panel' : 'Collapse summary panel'}
              className="p-1.5 rounded-lg text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
            >
              {collapsed ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
            </button>

            <button
              type="button"
              onClick={onClose}
              aria-label="Close PDF summary panel"
              className="p-1.5 rounded-lg text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {!collapsed && (
          <div className="p-4 space-y-3.5">
            {/* Verification Dashboard */}
            {report && (
              <div className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-main)] p-3 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-subtle)]">
                    PDF Extraction &amp; Coverage Verification
                  </span>
                  {report.ocr_engine && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-[#8B5CF6]/15 text-[#8B5CF6]">
                      OCR Engine: {report.ocr_engine}
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">Total Pages</div>
                    <div className="font-semibold text-[var(--text-main)]">{report.total_pages}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">Extracted / OCR</div>
                    <div className="font-semibold text-emerald-400">
                      {report.pages_extracted} / {report.pages_ocr_processed} OCR
                    </div>
                  </div>
                  <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">Failed / Need OCR</div>
                    <div
                      className={`font-semibold ${
                        unprocessedCount > 0 ? 'text-amber-400' : 'text-[var(--text-main)]'
                      }`}
                    >
                      {report.pages_failed.length} failed / {report.pages_requiring_ocr.length} OCR
                    </div>
                  </div>
                  <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">Extracted Chars</div>
                    <div className="font-semibold text-[var(--text-main)]">
                      {report.total_extracted_chars.toLocaleString()}
                    </div>
                  </div>
                  <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">Chunks Created</div>
                    <div className="font-semibold text-[var(--text-main)]">{report.total_chunks}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">Chunks Summarized</div>
                    <div className="font-semibold text-[#8B5CF6]">
                      {activeStats ? `${activeStats.chunks_summarized} / ${activeStats.total_chunks}` : 'Pending'}
                    </div>
                  </div>
                  <div className="col-span-2 p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border-color)]">
                    <div className="text-[10px] text-[var(--text-subtle)]">
                      Pages Covered in Summary {activeStats?.hierarchical_used ? '(Hierarchical)' : ''}
                    </div>
                    <div className="font-semibold text-[var(--text-main)] truncate">
                      {activeStats?.page_range_text || 'Generate a summary to verify'}
                    </div>
                  </div>
                </div>

                {(report.warnings.length > 0 || unprocessedCount > 0) && (
                  <div className="flex items-start gap-2 p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs">
                    <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    <div className="space-y-0.5">
                      {report.warnings.map((w) => (
                        <div key={w}>{w}</div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {document.is_scanned ? (
              <div className="flex items-start gap-3 p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-sm">
                <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold text-amber-200 mb-1">
                    Scanned PDF Detected (OCR Required)
                  </div>
                  <p className="text-xs leading-relaxed">
                    {document.error_message ||
                      'This PDF appears to contain scanned images without selectable text. Optical Character Recognition (OCR) is required before AI summarization.'}
                  </p>
                </div>
              </div>
            ) : (
              <>
                {/* Summary Type Tabs */}
                <div className="flex flex-wrap gap-1.5">
                  {PDF_SUMMARY_TABS.map((tab) => {
                    const active = selectedSummaryType === tab.id;
                    const isCached = Boolean(document.summaries[`${tab.id}:${selectedLanguage}`]);
                    return (
                      <button
                        key={tab.id}
                        type="button"
                        disabled={isLoading}
                        onClick={() => {
                          onSelectSummaryType(tab.id);
                          onGenerateSummary(tab.id, selectedLanguage);
                        }}
                        title={tab.description}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border transition-all cursor-pointer disabled:opacity-50 ${
                          active
                            ? 'bg-[#8B5CF6] text-white border-[#8B5CF6]'
                            : 'bg-[var(--bg-main)] text-[var(--text-muted)] border-[var(--border-color)] hover:text-[var(--text-main)] hover:border-[#8B5CF6]/50'
                        }`}
                      >
                        <span>{tab.label}</span>
                        {isCached && !active && (
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                        )}
                      </button>
                    );
                  })}
                </div>

                {/* Detected Chapters */}
                {document.chapters.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    <span className="text-[11px] font-medium text-[var(--text-subtle)] flex items-center gap-1">
                      <FileText className="w-3 h-3 text-[#8B5CF6]" />
                      Sections:
                    </span>
                    {document.chapters.slice(0, 8).map((ch) => (
                      <button
                        key={`${ch.page}-${ch.title}`}
                        type="button"
                        onClick={() => onAskChapter(ch.title, ch.page)}
                        className="px-2 py-0.5 rounded-md text-[11px] border border-[var(--border-color)] bg-[var(--bg-main)] text-[var(--text-muted)] hover:text-[var(--text-main)] hover:border-[#8B5CF6]/50 cursor-pointer"
                      >
                        {ch.title} (p.{ch.page})
                      </button>
                    ))}
                  </div>
                )}

                {/* Summary Content */}
                <div className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-main)] p-4 max-h-[380px] overflow-y-auto">
                  {isLoading ? (
                    <div className="flex items-center justify-center gap-2.5 py-8 text-sm text-[var(--text-muted)]">
                      <Loader2 className="w-4 h-4 text-[#8B5CF6] animate-spin" />
                      <span>
                        Generating {activeTabInfo?.label} in {selectedLanguage}...
                      </span>
                    </div>
                  ) : activeContent ? (
                    <div className="markdown-body text-[var(--text-main)]">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{activeContent}</ReactMarkdown>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center py-6 text-center gap-3">
                      <p className="text-xs text-[var(--text-subtle)]">
                        Click below to generate <strong>{activeTabInfo?.label}</strong> in{' '}
                        <strong>{selectedLanguage}</strong>.
                      </p>
                      <button
                        type="button"
                        onClick={() => onGenerateSummary(selectedSummaryType, selectedLanguage)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold cursor-pointer"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        <span>Generate {activeTabInfo?.label}</span>
                      </button>
                    </div>
                  )}
                </div>

                {/* Actions */}
                {activeContent && !isLoading && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <span className="text-[11px] text-[var(--text-subtle)]">
                      Tip: You can also ask follow-up questions about this PDF in the chat below.
                    </span>

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          onGenerateSummary(selectedSummaryType, selectedLanguage, true)
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-[var(--border-color)] text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
                      >
                        <RefreshCw className="w-3.5 h-3.5" />
                        <span>Regenerate</span>
                      </button>

                      <button
                        type="button"
                        onClick={handleCopy}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-[var(--border-color)] text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
                      >
                        {copied ? (
                          <Check className="w-3.5 h-3.5 text-emerald-400" />
                        ) : (
                          <Copy className="w-3.5 h-3.5" />
                        )}
                        <span>{copied ? 'Copied' : 'Copy'}</span>
                      </button>

                      <button
                        type="button"
                        onClick={handleDownload}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs bg-[#8B5CF6]/15 text-[#8B5CF6] border border-[#8B5CF6]/35 hover:bg-[#8B5CF6]/25 cursor-pointer font-medium"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download .md</span>
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
