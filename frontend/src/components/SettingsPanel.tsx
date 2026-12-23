import { CheckCircle2, Cpu, Database, KeyRound, X, XCircle } from 'lucide-react';
import type {
  ExplanationMode,
  HealthStatus,
  SupportedLanguage,
  UserSettings,
} from '../types/chat';
import { EXPLANATION_MODES, SUPPORTED_LANGUAGES } from '../utils/constants';

interface SettingsPanelProps {
  isOpen: boolean;
  onClose: () => void;
  settings: UserSettings;
  onUpdateSettings: (next: UserSettings) => void;
  health: HealthStatus | null;
}

export function SettingsPanel({
  isOpen,
  onClose,
  settings,
  onUpdateSettings,
  health,
}: SettingsPanelProps) {
  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-title"
    >
      <div className="w-full max-w-lg rounded-2xl bg-[var(--bg-sidebar)] border border-[var(--border-color)] shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-[var(--border-color)]">
          <div>
            <h2 id="settings-title" className="text-base font-semibold text-[var(--text-main)]">
              ExplainIt AI Settings
            </h2>
            <p className="text-xs text-[var(--text-subtle)]">
              Configure defaults and inspect backend system status
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="p-1.5 rounded-lg text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-5 space-y-5 max-h-[75vh] overflow-y-auto">
          {/* System Status */}
          <div className="p-4 rounded-xl bg-[var(--bg-card)] border border-[var(--border-color)] space-y-2.5">
            <div className="text-xs font-semibold uppercase tracking-wider text-[var(--text-subtle)]">
              System Diagnostics
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2 text-[var(--text-muted)]">
                <KeyRound className="w-4 h-4 text-[#8B5CF6]" />
                Gemini API Key
              </span>
              {health?.ai_configured ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Configured
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-400">
                  <XCircle className="w-3.5 h-3.5" /> Missing in backend/.env
                </span>
              )}
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2 text-[var(--text-muted)]">
                <Cpu className="w-4 h-4 text-[#6366F1]" />
                Active Model (GEMINI_MODEL)
              </span>
              <span className="font-mono text-xs px-2 py-0.5 rounded bg-[#8B5CF6]/15 text-[#8B5CF6]">
                {health?.model || 'Unavailable'}
              </span>
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2 text-[var(--text-muted)]">
                <Database className="w-4 h-4 text-emerald-400" />
                SQLite Database
              </span>
              {health?.database_connected ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Connected
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-rose-400">
                  <XCircle className="w-3.5 h-3.5" /> Disconnected
                </span>
              )}
            </div>
          </div>

          {/* Default Mode */}
          <div>
            <label
              htmlFor="default-mode-select"
              className="block text-sm font-medium text-[var(--text-main)] mb-1.5"
            >
              Default Explanation Mode
            </label>
            <select
              id="default-mode-select"
              value={settings.defaultMode}
              onChange={(e) =>
                onUpdateSettings({
                  ...settings,
                  defaultMode: e.target.value as ExplanationMode,
                })
              }
              className="w-full px-3 py-2 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] text-sm text-[var(--text-main)] outline-none focus:border-[#8B5CF6]"
            >
              {EXPLANATION_MODES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label} — {m.description}
                </option>
              ))}
            </select>
          </div>

          {/* Default Language */}
          <div>
            <label
              htmlFor="default-language-select"
              className="block text-sm font-medium text-[var(--text-main)] mb-1.5"
            >
              Default Response Language
            </label>
            <select
              id="default-language-select"
              value={settings.defaultLanguage}
              onChange={(e) =>
                onUpdateSettings({
                  ...settings,
                  defaultLanguage: e.target.value as SupportedLanguage,
                })
              }
              className="w-full px-3 py-2 rounded-xl border border-[var(--border-color)] bg-[var(--bg-card)] text-sm text-[var(--text-main)] outline-none focus:border-[#8B5CF6]"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.id} value={lang.id}>
                  {lang.id} ({lang.nativeLabel})
                </option>
              ))}
            </select>
          </div>

          {/* Toggles */}
          <div className="space-y-3">
            <label className="flex items-center justify-between gap-3 cursor-pointer">
              <div>
                <div className="text-sm font-medium text-[var(--text-main)]">
                  Suggested Follow-Up Questions
                </div>
                <div className="text-xs text-[var(--text-subtle)]">
                  Generate 3 clickable follow-up questions after each explanation
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.includeFollowUps}
                onChange={(e) =>
                  onUpdateSettings({
                    ...settings,
                    includeFollowUps: e.target.checked,
                  })
                }
                className="w-4 h-4 accent-[#8B5CF6]"
              />
            </label>

            <label className="flex items-center justify-between gap-3 cursor-pointer">
              <div>
                <div className="text-sm font-medium text-[var(--text-main)]">
                  Compact Message Spacing
                </div>
                <div className="text-xs text-[var(--text-subtle)]">
                  Reduce vertical spacing between chat bubbles
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.compactMessages}
                onChange={(e) =>
                  onUpdateSettings({
                    ...settings,
                    compactMessages: e.target.checked,
                  })
                }
                className="w-4 h-4 accent-[#8B5CF6]"
              />
            </label>
          </div>
        </div>

        <div className="px-5 py-3.5 border-t border-[var(--border-color)] flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-[#8B5CF6] hover:bg-[#7c3aed] text-white text-sm font-medium transition-colors cursor-pointer"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
