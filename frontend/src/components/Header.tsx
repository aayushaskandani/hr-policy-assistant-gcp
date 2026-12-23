import { BookOpen, FileText, ShieldCheck, Zap } from 'lucide-react'
import type { SystemStatus } from '../types'

interface HeaderProps {
  status: SystemStatus | null
  citationCount: number
  onOpenDocs: () => void
  onToggleCitations: () => void
}

export function Header({ status, citationCount, onOpenDocs, onToggleCitations }: HeaderProps) {
  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-5">
      <div className="flex items-center gap-3 min-w-0">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <h1 className="truncate text-sm font-semibold text-slate-900">
            {status?.app_name ?? 'HR Policy Assistant'}
          </h1>
          <div className="flex items-center gap-2 text-[11px] text-slate-500">
            <span className="inline-flex items-center gap-1">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Hybrid RRF · {status?.indexed_documents ?? 0} docs ({status?.indexed_chunks ?? 0} chunks)
            </span>
            {status && (
              <>
                <span className="text-slate-300">|</span>
                <span className="hidden sm:inline">
                  Guard:{' '}
                  <strong className="font-medium text-slate-700">
                    {status.model_armor_mode === 'gcp_model_armor' ? 'Model Armor' : 'Local Armor'}
                  </strong>
                </span>
                <span className="hidden md:inline text-slate-300">|</span>
                <span className="hidden md:inline inline-flex items-center gap-1">
                  <Zap className="h-3 w-3 text-amber-500" />
                  {status.configured_llms[0]}
                </span>
              </>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button
          onClick={onOpenDocs}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
        >
          <FileText className="h-3.5 w-3.5 text-slate-500" />
          <span className="hidden sm:inline">Policies</span>
        </button>
        <button
          onClick={onToggleCitations}
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 transition hover:bg-indigo-100"
        >
          <BookOpen className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Sources</span>
          {citationCount > 0 && (
            <span className="rounded-full bg-indigo-600 px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white">
              {citationCount}
            </span>
          )}
        </button>
      </div>
    </header>
  )
}
