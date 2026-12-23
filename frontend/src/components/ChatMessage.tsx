import React from 'react'
import { AlertTriangle, Clock, ShieldAlert, ShieldCheck, Sparkles, ThumbsDown, ThumbsUp, Zap } from 'lucide-react'
import type { Citation, MessageItem } from '../types'

interface Props {
  message: MessageItem
  onCitationClick: (citations: Citation[], index: number) => void
  onFeedback: (messageId: string, rating: 'up' | 'down') => void
}

function renderInline(text: string, citations: Citation[], onClick: (c: Citation[], i: number) => void) {
  return text.split(/(\[\d+\]|\*\*[^*]+\*\*|_[^_]+_|`[^`]+`)/g).map((part, i) => {
    const m = part.match(/^\[(\d+)\]$/)
    if (m && citations.some((c) => c.index === Number(m[1]))) {
      const idx = Number(m[1])
      return (
        <button
          key={i}
          onClick={() => onClick(citations, idx)}
          className="mx-0.5 inline-flex items-center rounded bg-indigo-100 px-1.5 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-200"
        >
          {idx}
        </button>
      )
    }
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={i} className="font-semibold text-slate-900">{part.slice(2, -2)}</strong>
    if (part.startsWith('_') && part.endsWith('_')) return <em key={i} className="text-xs italic text-slate-500">{part.slice(1, -1)}</em>
    if (part.startsWith('`') && part.endsWith('`')) return <code key={i} className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px] text-slate-800">{part.slice(1, -1)}</code>
    return <React.Fragment key={i}>{part}</React.Fragment>
  })
}

export function ChatMessage({ message, onCitationClick, onFeedback }: Props) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-2xl rounded-2xl rounded-tr-sm bg-indigo-600 px-4 py-3 text-sm text-white shadow-sm">
          {message.content}
        </div>
      </div>
    )
  }

  const meta = message.metadata ?? {}
  const guard = meta.guardrail_status ?? 'passed'
  const blocked = guard === 'blocked'
  const oos = guard === 'out_of_scope'

  return (
    <div className="flex items-start gap-3">
      <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl text-white ${blocked ? 'bg-rose-600' : oos ? 'bg-amber-500' : 'bg-slate-800'}`}>
        {blocked ? <ShieldAlert className="h-4 w-4" /> : oos ? <AlertTriangle className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
      </div>

      <div className="min-w-0 flex-1 space-y-2">
        <div className={`rounded-2xl rounded-tl-sm border px-4 py-3 text-sm leading-relaxed shadow-sm ${blocked ? 'border-rose-200 bg-rose-50 text-rose-900' : oos ? 'border-amber-200 bg-amber-50 text-amber-900' : 'border-slate-200 bg-white text-slate-800'}`}>
          <div className="space-y-1.5">
            {message.content.split('\n').map((line, idx) => {
              const t = line.trim()
              if (!t) return <div key={idx} className="h-1" />
              if (t.startsWith('- ') || t.startsWith('• ')) {
                return (
                  <div key={idx} className="flex gap-2 pl-1">
                    <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500" />
                    <span>{renderInline(t.slice(2), message.citations, onCitationClick)}</span>
                  </div>
                )
              }
              return <p key={idx}>{renderInline(t, message.citations, onCitationClick)}</p>
            })}
          </div>

          {message.citations.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-100 pt-2.5">
              {message.citations.map((c) => (
                <button
                  key={c.chunk_id}
                  onClick={() => onCitationClick(message.citations, c.index)}
                  className="inline-flex max-w-xs items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                >
                  <span className="rounded bg-indigo-600 px-1 py-0.5 text-[10px] font-bold leading-none text-white">{c.index}</span>
                  <span className="truncate">{c.source_file}</span>
                  <span className="shrink-0 text-slate-400">{c.file_type === 'pptx' ? `S${c.page_or_slide}` : `p.${c.page_or_slide}`}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-slate-500">
          <div className="flex flex-wrap items-center gap-2">
            {guard === 'passed' && <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-700"><ShieldCheck className="h-3 w-3" /> Verified</span>}
            {guard === 'sanitized' && <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-amber-700"><ShieldCheck className="h-3 w-3" /> PII Redacted</span>}
            {blocked && <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-rose-700"><ShieldAlert className="h-3 w-3" /> Blocked</span>}
            {meta.cache_hit && <span className="inline-flex items-center gap-1 rounded-full bg-sky-50 px-2 py-0.5 text-sky-700"><Zap className="h-3 w-3" /> Cache Hit</span>}
            {meta.model_used && <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">{meta.model_used}</span>}
            {typeof meta.confidence === 'number' && meta.confidence > 0 && <span>{Math.round(meta.confidence * 100)}%</span>}
            {typeof meta.latency_ms === 'number' && <span className="inline-flex items-center gap-0.5"><Clock className="h-3 w-3" /> {meta.latency_ms}ms</span>}
          </div>

          <div className="flex items-center gap-1">
            {(['up', 'down'] as const).map((r) => (
              <button
                key={r}
                onClick={() => onFeedback(message.message_id, r)}
                className={`rounded p-1 ${message.feedback === r ? (r === 'up' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700') : 'text-slate-400 hover:bg-slate-100'}`}
                title={r === 'up' ? 'Helpful' : 'Needs improvement'}
              >
                {r === 'up' ? <ThumbsUp className="h-3.5 w-3.5" /> : <ThumbsDown className="h-3.5 w-3.5" />}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
