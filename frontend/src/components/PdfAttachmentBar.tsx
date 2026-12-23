import {
  AlertTriangle,
  BookOpenText,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquareText,
  Sparkles,
  Trash2,
} from 'lucide-react';
import type { PdfDocument } from '../types/chat';

interface PdfAttachmentBarProps {
  document: PdfDocument | null;
  uploadProgress: number | null;
  uploadingFileName: string | null;
  askPdfActive: boolean;
  isSummarizing: boolean;
  onToggleAskPdf: () => void;
  onOpenSummaryPanel: () => void;
  onRemoveDocument: () => void;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function PdfAttachmentBar({
  document,
  uploadProgress,
  uploadingFileName,
  askPdfActive,
  isSummarizing,
  onToggleAskPdf,
  onOpenSummaryPanel,
  onRemoveDocument,
}: PdfAttachmentBarProps) {
  if (uploadProgress !== null) {
    return (
      <div className="p-2.5 rounded-xl bg-[var(--bg-card)] border border-[#8B5CF6]/40 space-y-1.5">
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="flex items-center gap-2 font-medium text-[var(--text-main)] truncate">
            <Loader2 className="w-3.5 h-3.5 text-[#8B5CF6] animate-spin shrink-0" />
            <span className="truncate">Processing {uploadingFileName || 'PDF'}...</span>
          </span>
          <span className="text-[var(--text-subtle)] shrink-0">{uploadProgress}%</span>
        </div>
        <div className="w-full h-1.5 rounded-full bg-[var(--border-color)] overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] transition-all duration-200"
            style={{ width: `${uploadProgress}%` }}
          />
        </div>
      </div>
    );
  }

  if (!document) return null;

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-[var(--bg-card)] border border-[var(--border-color)]">
      <div className="flex items-center gap-2.5 min-w-0">
        <div
          className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
            document.is_scanned
              ? 'bg-amber-500/15 text-amber-400'
              : 'bg-[#8B5CF6]/15 text-[#8B5CF6]'
          }`}
        >
          {document.is_scanned ? (
            <AlertTriangle className="w-4 h-4" />
          ) : (
            <FileText className="w-4 h-4" />
          )}
        </div>

        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-[var(--text-main)] truncate max-w-[200px] sm:max-w-[280px]">
              {document.original_filename}
            </span>
            {document.is_scanned ? (
              <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-amber-500/15 text-amber-400">
                OCR Required
              </span>
            ) : document.status === 'partial' ? (
              <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-amber-500/15 text-amber-400">
                Partial ({document.extraction_report ? document.extraction_report.pages_extracted + document.extraction_report.pages_ocr_processed : '?'}/{document.page_count} pages)
              </span>
            ) : (
              <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] font-medium bg-emerald-500/15 text-emerald-400">
                <CheckCircle2 className="w-2.5 h-2.5" /> Ready ({document.page_count}/{document.page_count} pages)
              </span>
            )}
          </div>
          <div className="text-[11px] text-[var(--text-subtle)]">
            {formatBytes(document.file_size)} • {document.page_count}{' '}
            {document.page_count === 1 ? 'page' : 'pages'}
            {document.chapters.length > 0 && ` • ${document.chapters.length} sections`}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {!document.is_scanned && (
          <>
            <button
              type="button"
              onClick={onToggleAskPdf}
              title="Toggle answering questions from this PDF"
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors cursor-pointer ${
                askPdfActive
                  ? 'bg-[#6366F1]/20 text-[#8B5CF6] border-[#6366F1]/50'
                  : 'bg-transparent text-[var(--text-subtle)] border-[var(--border-color)] hover:text-[var(--text-main)]'
              }`}
            >
              <MessageSquareText className="w-3.5 h-3.5" />
              <span>{askPdfActive ? 'Asking PDF' : 'General Chat'}</span>
            </button>

            <button
              type="button"
              disabled={isSummarizing}
              onClick={onOpenSummaryPanel}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white hover:opacity-95 transition-opacity cursor-pointer disabled:opacity-50"
            >
              {isSummarizing ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Sparkles className="w-3.5 h-3.5" />
              )}
              <span>
                <BookOpenText className="w-3.5 h-3.5 inline mr-1" />
                Summarize PDF
              </span>
            </button>
          </>
        )}

        <button
          type="button"
          onClick={onRemoveDocument}
          title="Remove PDF"
          aria-label="Remove uploaded PDF"
          className="p-1.5 rounded-lg text-[var(--text-subtle)] hover:text-rose-400 hover:bg-rose-500/10 transition-colors cursor-pointer"
        >
          <Trash2 className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
