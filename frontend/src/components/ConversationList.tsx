import { MessageSquare, Trash2 } from 'lucide-react';
import type { Conversation } from '../types/chat';

interface ConversationListProps {
  conversations: Conversation[];
  activeConversationId: number | null;
  onSelect: (id: number) => void;
  onDelete: (id: number) => void;
  searchQuery: string;
}

export function ConversationList({
  conversations,
  activeConversationId,
  onSelect,
  onDelete,
  searchQuery,
}: ConversationListProps) {
  if (conversations.length === 0) {
    return (
      <div className="px-3 py-8 text-center">
        <MessageSquare className="w-7 h-7 mx-auto mb-2 text-[var(--text-subtle)] opacity-50" />
        <p className="text-xs text-[var(--text-subtle)]">
          {searchQuery.trim()
            ? 'No conversations match your search.'
            : 'No conversations yet. Start a new chat!'}
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-1">
      {conversations.map((conv) => {
        const isActive = conv.id === activeConversationId;

        return (
          <div
            key={conv.id}
            className={`group flex items-center gap-2 px-2.5 py-2 rounded-xl transition-colors ${
              isActive
                ? 'bg-[#8B5CF6]/15 text-[var(--text-main)] border border-[#8B5CF6]/35'
                : 'text-[var(--text-muted)] hover:bg-[var(--bg-card-hover)] border border-transparent'
            }`}
          >
            <button
              type="button"
              onClick={() => onSelect(conv.id)}
              className="flex-1 min-w-0 text-left flex items-start gap-2.5 cursor-pointer"
            >
              <MessageSquare
                className={`w-4 h-4 shrink-0 mt-0.5 ${
                  isActive ? 'text-[#8B5CF6]' : 'text-[var(--text-subtle)]'
                }`}
              />
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium truncate text-[var(--text-main)]">
                  {conv.title}
                </div>
                {conv.preview && (
                  <div className="text-[11px] text-[var(--text-subtle)] truncate mt-0.5">
                    {conv.preview}
                  </div>
                )}
              </div>
            </button>

            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onDelete(conv.id);
              }}
              title="Delete conversation"
              aria-label={`Delete ${conv.title}`}
              className="p-1.5 rounded-lg text-[var(--text-subtle)] hover:text-rose-400 hover:bg-rose-500/10 opacity-70 sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 transition-all cursor-pointer shrink-0"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
