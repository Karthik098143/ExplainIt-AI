import { BrainCircuit, PanelLeftClose, Plus, Search, Settings } from 'lucide-react';
import type { Conversation, ThemeMode } from '../types/chat';
import { ConversationList } from './ConversationList';
import { ThemeToggle } from './ThemeToggle';

interface SidebarProps {
  conversations: Conversation[];
  activeConversationId: number | null;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onNewChat: () => void;
  onSelectConversation: (id: number) => void;
  onDeleteConversation: (id: number) => void;
  onOpenSettings: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  isOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  conversations,
  activeConversationId,
  searchQuery,
  onSearchChange,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  onOpenSettings,
  theme,
  onToggleTheme,
  isOpen,
  onCloseMobile,
}: SidebarProps) {
  const recent = conversations.slice(0, 4);
  const older = conversations.slice(4);

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 flex flex-col w-72 shrink-0 bg-[var(--bg-sidebar)] border-r border-[var(--border-color)] transition-all duration-200 ease-in-out ${
          isOpen
            ? 'translate-x-0'
            : '-translate-x-full lg:translate-x-0 lg:w-0 lg:overflow-hidden lg:border-r-0'
        }`}
      >
        {/* Logo & Collapse */}
        <div className="flex items-center justify-between px-4 py-4 border-b border-[var(--border-color)]">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#6366F1] flex items-center justify-center text-white shadow-sm shrink-0">
              <BrainCircuit className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="text-sm font-bold tracking-tight text-[var(--text-main)] truncate">
                ExplainIt AI
              </div>
              <div className="text-[11px] text-[var(--text-subtle)] truncate">
                Understand Anything
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Collapse sidebar"
            className="p-1.5 rounded-lg text-[var(--text-subtle)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card-hover)] cursor-pointer"
          >
            <PanelLeftClose className="w-4 h-4" />
          </button>
        </div>

        {/* New Chat + Search */}
        <div className="p-3 space-y-2.5">
          <button
            type="button"
            onClick={onNewChat}
            className="flex items-center justify-center gap-2 w-full px-3.5 py-2.5 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] hover:opacity-95 text-white text-sm font-semibold shadow-sm shadow-[#8B5CF6]/20 transition-opacity cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>New Chat</span>
          </button>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[var(--text-subtle)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search conversations..."
              aria-label="Search conversations"
              className="w-full pl-8 pr-3 py-2 rounded-xl text-xs bg-[var(--bg-card)] border border-[var(--border-color)] text-[var(--text-main)] placeholder:text-[var(--text-subtle)] outline-none focus:border-[#8B5CF6]"
            />
          </div>
        </div>

        {/* Conversations */}
        <div className="flex-1 overflow-y-auto px-3 pb-3 space-y-4">
          {recent.length > 0 && (
            <div>
              <div className="px-2 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-subtle)]">
                Recent
              </div>
              <ConversationList
                conversations={recent}
                activeConversationId={activeConversationId}
                onSelect={onSelectConversation}
                onDelete={onDeleteConversation}
                searchQuery={searchQuery}
              />
            </div>
          )}

          {older.length > 0 && (
            <div>
              <div className="px-2 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-subtle)]">
                History
              </div>
              <ConversationList
                conversations={older}
                activeConversationId={activeConversationId}
                onSelect={onSelectConversation}
                onDelete={onDeleteConversation}
                searchQuery={searchQuery}
              />
            </div>
          )}

          {conversations.length === 0 && (
            <ConversationList
              conversations={[]}
              activeConversationId={activeConversationId}
              onSelect={onSelectConversation}
              onDelete={onDeleteConversation}
              searchQuery={searchQuery}
            />
          )}
        </div>

        {/* Footer Settings & Theme */}
        <div className="p-3 border-t border-[var(--border-color)] space-y-2">
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />

          <button
            type="button"
            onClick={onOpenSettings}
            className="flex items-center gap-2.5 w-full px-3 py-2 rounded-xl text-sm font-medium text-[var(--text-main)] border border-[var(--border-color)] hover:bg-[var(--bg-card-hover)] transition-colors cursor-pointer"
          >
            <Settings className="w-4 h-4 text-[#8B5CF6]" />
            <span>Settings</span>
          </button>
        </div>
      </aside>
    </>
  );
}
