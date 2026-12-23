import { useState, type ReactNode } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { BrainCircuit, Check, Copy, Sparkles, User } from 'lucide-react';
import type { FeedbackRating, Message, UtilityAction } from '../types/chat';
import { EXPLANATION_MODES } from '../utils/constants';
import { ResponseActions } from './ResponseActions';

interface MessageBubbleProps {
  message: Message;
  compact?: boolean;
  onCopy: (content: string) => void;
  onRegenerate: (messageId: number) => void;
  onQuickFollowUp: (prompt: string, action?: UtilityAction) => void;
  onFeedback: (messageId: number, rating: FeedbackRating) => void;
  disabled?: boolean;
}

function CodeBlock({
  className,
  children,
}: {
  className?: string;
  children?: ReactNode;
}) {
  const [copied, setCopied] = useState(false);
  const codeText = String(children ?? '').replace(/\n$/, '');
  const match = /language-(\w+)/.exec(className || '');
  const lang = match ? match[1] : 'code';

  const handleCopyCode = async () => {
    try {
      await navigator.clipboard.writeText(codeText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Ignore clipboard failures
    }
  };

  return (
    <div className="my-3 rounded-xl overflow-hidden border border-[var(--border-color)] bg-[#0f172a] text-slate-100">
      <div className="flex items-center justify-between px-3 py-1.5 bg-slate-900/90 border-b border-slate-800 text-xs text-slate-400">
        <span className="font-mono uppercase tracking-wide text-[11px]">{lang}</span>
        <button
          type="button"
          onClick={handleCopyCode}
          className="inline-flex items-center gap-1 hover:text-white transition-colors cursor-pointer"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="p-3.5 overflow-x-auto text-xs sm:text-sm leading-relaxed m-0">
        <code className={className}>{codeText}</code>
      </pre>
    </div>
  );
}

export function MessageBubble({
  message,
  compact = false,
  onCopy,
  onRegenerate,
  onQuickFollowUp,
  onFeedback,
  disabled,
}: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const modeLabel =
    EXPLANATION_MODES.find((m) => m.id === message.mode)?.shortLabel || message.mode;

  if (isUser) {
    return (
      <div className={`flex justify-end max-w-3xl mx-auto w-full px-4 ${compact ? 'py-1.5' : 'py-2.5'}`}>
        <div className="flex items-start gap-3 max-w-[85%] sm:max-w-[78%]">
          <div className="px-4 py-3 rounded-2xl rounded-tr-sm bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] text-white shadow-sm text-sm sm:text-[15px] leading-relaxed whitespace-pre-wrap break-words">
            {message.content}
          </div>
          <div className="w-8 h-8 rounded-xl bg-[var(--bg-card)] border border-[var(--border-color)] flex items-center justify-center text-[var(--text-main)] shrink-0 mt-0.5">
            <User className="w-4 h-4" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={`flex items-start gap-3.5 max-w-3xl mx-auto w-full px-4 ${compact ? 'py-2' : 'py-3'}`}>
      <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] flex items-center justify-center text-white shrink-0 mt-0.5 shadow-sm">
        <BrainCircuit className="w-4 h-4" />
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1.5">
          <span className="text-xs font-semibold text-[var(--text-main)]">ExplainIt AI</span>
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-[#8B5CF6]/15 text-[#8B5CF6]">
            {modeLabel}
          </span>
          {message.language !== 'English' && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-[#6366F1]/15 text-[#6366F1]">
              {message.language}
            </span>
          )}
        </div>

        <div className="p-4 sm:p-5 rounded-2xl rounded-tl-sm bg-[var(--bg-card)] border border-[var(--border-color)] shadow-sm">
          <div className="markdown-body text-[var(--text-main)]">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                code({ className, children, ...props }) {
                  const isBlock = Boolean(className) || String(children).includes('\n');
                  if (isBlock) {
                    return <CodeBlock className={className}>{children}</CodeBlock>;
                  }
                  return (
                    <code className={className} {...props}>
                      {children}
                    </code>
                  );
                },
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>

          <ResponseActions
            messageId={message.id}
            content={message.content}
            feedbackRating={message.feedback_rating}
            onCopy={onCopy}
            onRegenerate={onRegenerate}
            onQuickFollowUp={onQuickFollowUp}
            onFeedback={onFeedback}
            disabled={disabled}
          />
        </div>

        {message.follow_ups && message.follow_ups.length > 0 && (
          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--text-subtle)]">
              <Sparkles className="w-3 h-3 text-[#8B5CF6]" />
              Follow-up:
            </span>
            {message.follow_ups.map((q) => (
              <button
                key={q}
                type="button"
                disabled={disabled}
                onClick={() => onQuickFollowUp(q)}
                className="text-left text-xs px-3 py-1.5 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] hover:border-[#8B5CF6]/60 hover:bg-[var(--bg-card-hover)] text-[var(--text-muted)] hover:text-[var(--text-main)] transition-colors cursor-pointer disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
