import { Moon, Sun } from 'lucide-react';
import type { ThemeMode } from '../types/chat';

interface ThemeToggleProps {
  theme: ThemeMode;
  onToggle: () => void;
}

export function ThemeToggle({ theme, onToggle }: ThemeToggleProps) {
  const isDark = theme === 'dark';

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={`Switch to ${isDark ? 'light' : 'dark'} theme`}
      title={`Switch to ${isDark ? 'light' : 'dark'} theme`}
      className="flex items-center justify-between w-full px-3 py-2 rounded-xl text-sm font-medium transition-colors border border-[var(--border-color)] hover:bg-[var(--bg-card-hover)] text-[var(--text-main)] cursor-pointer"
    >
      <span className="flex items-center gap-2.5">
        {isDark ? (
          <Moon className="w-4 h-4 text-[#8B5CF6]" />
        ) : (
          <Sun className="w-4 h-4 text-amber-500" />
        )}
        <span>{isDark ? 'Dark Theme' : 'Light Theme'}</span>
      </span>
      <span
        className={`w-9 h-5 rounded-full p-0.5 transition-colors flex items-center ${
          isDark ? 'bg-[#8B5CF6] justify-end' : 'bg-slate-300 justify-start'
        }`}
      >
        <span className="w-4 h-4 rounded-full bg-white shadow-sm" />
      </span>
    </button>
  );
}
