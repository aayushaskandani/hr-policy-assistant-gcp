import { LogOut, MessageSquare, Plus, Trash2 } from 'lucide-react'
import type { SessionSummary, UserProfile } from '../types'

interface SidebarProps {
  user: UserProfile | null
  sessions: SessionSummary[]
  activeSessionId: string | null
  categories: string[]
  selectedCategory: string
  onNewChat: () => void
  onSelectSession: (id: string) => void
  onDeleteSession: (id: string) => void
  onSelectCategory: (cat: string) => void
  onLogout: () => void
}

export function Sidebar({
  user,
  sessions,
  activeSessionId,
  categories,
  selectedCategory,
  onNewChat,
  onSelectSession,
  onDeleteSession,
  onSelectCategory,
  onLogout,
}: SidebarProps) {
  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-900 text-slate-100 lg:flex">
      <div className="p-4">
        <button
          onClick={onNewChat}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-3 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-indigo-500"
        >
          <Plus className="h-4 w-4" />
          New conversation
        </button>
      </div>

      {/* Category Filter */}
      <div className="px-4 pb-3">
        <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Policy Filter
        </div>
        <div className="flex flex-wrap gap-1.5">
          {['All', ...categories].map((cat) => {
            const active = selectedCategory === cat
            return (
              <button
                key={cat}
                onClick={() => onSelectCategory(cat)}
                className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
                  active
                    ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40'
                    : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                }`}
              >
                {cat}
              </button>
            )
          })}
        </div>
      </div>

      {/* Conversation History */}
      <div className="flex-1 overflow-y-auto px-3 py-2">
        <div className="mb-2 px-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Recent Chats
        </div>
        {sessions.length === 0 ? (
          <p className="px-2 py-4 text-xs text-slate-500">No conversations yet.</p>
        ) : (
          <div className="space-y-1">
            {sessions.map((s) => {
              const active = s.session_id === activeSessionId
              return (
                <div
                  key={s.session_id}
                  onClick={() => onSelectSession(s.session_id)}
                  className={`group flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs transition ${
                    active ? 'bg-slate-800 text-white' : 'text-slate-300 hover:bg-slate-800/60'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    <span className="truncate">{s.title}</span>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      onDeleteSession(s.session_id)
                    }}
                    className="hidden rounded p-1 text-slate-400 hover:bg-slate-700 hover:text-rose-400 group-hover:block"
                    title="Delete chat"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* User Footer */}
      {user && (
        <div className="border-t border-slate-800 p-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-500/20 text-xs font-semibold text-indigo-300">
                {user.name
                  .split(' ')
                  .map((p) => p[0])
                  .join('')
                  .slice(0, 2)
                  .toUpperCase()}
              </div>
              <div className="min-w-0">
                <div className="truncate text-xs font-medium text-white">{user.name}</div>
                <div className="truncate text-[10px] text-slate-400">
                  {user.auth_mode === 'google_oauth' ? 'Google OAuth' : 'Local Dev Mode'}
                </div>
              </div>
            </div>
            <button
              onClick={onLogout}
              className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-white"
              title="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </aside>
  )
}
