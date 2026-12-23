import { Globe } from 'lucide-react';
import type { SupportedLanguage } from '../types/chat';
import { SUPPORTED_LANGUAGES } from '../utils/constants';

interface LanguageSelectorProps {
  selectedLanguage: SupportedLanguage;
  onChange: (language: SupportedLanguage) => void;
  disabled?: boolean;
}

export function LanguageSelector({
  selectedLanguage,
  onChange,
  disabled,
}: LanguageSelectorProps) {
  return (
    <div className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] text-xs text-[var(--text-main)]">
      <Globe className="w-3.5 h-3.5 text-[#8B5CF6] shrink-0" />
      <select
        aria-label="Response language"
        disabled={disabled}
        value={selectedLanguage}
        onChange={(e) => onChange(e.target.value as SupportedLanguage)}
        className="bg-transparent outline-none cursor-pointer text-xs font-medium text-[var(--text-main)] pr-1 disabled:opacity-50"
      >
        {SUPPORTED_LANGUAGES.map((lang) => (
          <option
            key={lang.id}
            value={lang.id}
            className="bg-[var(--bg-sidebar)] text-[var(--text-main)]"
          >
            {lang.id === 'English' ? 'English' : `${lang.id} (${lang.nativeLabel})`}
          </option>
        ))}
      </select>
    </div>
  );
}
