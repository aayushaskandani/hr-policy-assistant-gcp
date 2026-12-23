import { BookOpen, FileText, X } from 'lucide-react'
import type { Citation } from '../types'

interface Props {
  open: boolean
  citations: Citation[]
  activeIndex: number | null
  onClose: () => void
  onSelectIndex: (idx: number) => void
}

const BADGE: Record<string, string> = {
  pdf: 'bg-rose-100 text-rose-700',
  docx: 'bg-blue-100 text-blue-700',
  pptx: 'bg-amber-100 text-amber-700',
}

export function CitationsDrawer({ open, citations, activeIndex, onClose, onSelectIndex }: Props) {
  if (!open) return null

  return (
    <aside className="flex w-full shrink-0 flex-col border-l border-slate-200 bg-white sm:w-96">
      <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <BookOpen className="h-4 w-4 text-indigo-600" />
          Sources ({citations.length})
        </div>
        <button onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {citations.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
            Click any citation chip to inspect the exact policy excerpt.
          </p>
        ) : (
          citations.map((c) => {
            const pct = Math.round(c.relevance_score * 100)
            return (
              <div
                key={c.chunk_id}
                onClick={() => onSelectIndex(c.index)}
                className={`cursor-pointer rounded-xl border p-3.5 transition ${activeIndex === c.index ? 'border-indigo-400 bg-indigo-50/40 ring-2 ring-indigo-100' : 'border-slate-200 hover:border-slate-300'}`}
              >
                <div className="mb-2 flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-indigo-600 text-[11px] font-bold text-white">{c.index}</span>
                    <span className="truncate text-xs font-semibold text-slate-900">{c.title}</span>
                  </div>
                  <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${BADGE[c.file_type] ?? 'bg-slate-100 text-slate-700'}`}>{c.file_type}</span>
                </div>

                <div className="mb-2 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-500">
                  <span className="inline-flex items-center gap-1"><FileText className="h-3 w-3" /> {c.section_heading}</span>
                  <span>{c.file_type === 'pptx' ? `Slide ${c.page_or_slide}` : `Page ${c.page_or_slide}`}</span>
                  <span>v{c.version}</span>
                </div>

                <div className="mb-2 flex items-center gap-2">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${Math.max(4, pct)}%` }} />
                  </div>
                  <span className="text-[10px] font-semibold text-slate-600">{pct}%</span>
                </div>

                <blockquote className="rounded-lg border-l-2 border-indigo-300 bg-slate-50 p-2.5 text-xs leading-relaxed text-slate-700">
                  "{c.excerpt}"
                </blockquote>
              </div>
            )
          })
        )}
      </div>
    </aside>
  )
}
