import React, { useRef, useState } from 'react'
import { FileText, RefreshCw, UploadCloud, X } from 'lucide-react'
import type { DocumentSummary, IngestionReport } from '../types'
import { api } from '../api'

interface AdminDocsModalProps {
  open: boolean
  documents: DocumentSummary[]
  onClose: () => void
  onUpdated: () => Promise<void>
}

export function AdminDocsModal({ open, documents, onClose, onUpdated }: AdminDocsModalProps) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [report, setReport] = useState<IngestionReport | null>(null)
  const [error, setError] = useState<string | null>(null)

  if (!open) return null

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setBusy(true)
    setError(null)
    setReport(null)
    try {
      const rep = await api.uploadDocument(file)
      setReport(rep)
      await onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setBusy(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  async function handleReindex(force: boolean) {
    setBusy(true)
    setError(null)
    setReport(null)
    try {
      const rep = await api.reindexDocuments(force)
      setReport(rep)
      await onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Re-index failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Indexed HR Policy Library</h2>
            <p className="text-xs text-slate-500">
              Upload PDF, DOCX, PPTX, MD, or TXT policy files for incremental hybrid vector indexing.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {/* Action bar */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center gap-2">
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.docx,.pptx,.md,.txt"
                className="hidden"
                onChange={handleUpload}
              />
              <button
                disabled={busy}
                onClick={() => fileRef.current?.click()}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white transition hover:bg-indigo-500 disabled:opacity-50"
              >
                <UploadCloud className="h-4 w-4" />
                Upload Policy
              </button>
              <button
                disabled={busy}
                onClick={() => handleReindex(false)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-100 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
                Sync Changes
              </button>
            </div>
            <button
              disabled={busy}
              onClick={() => handleReindex(true)}
              className="text-xs font-medium text-slate-500 underline-offset-2 hover:text-slate-800 hover:underline disabled:opacity-50"
            >
              Force full re-index
            </button>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {error}
            </div>
          )}

          {report && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              Scanned <strong>{report.scanned_files}</strong> files · Indexed{' '}
              <strong>{report.indexed_files}</strong> · Skipped unchanged{' '}
              <strong>{report.skipped_unchanged}</strong> · Upserted{' '}
              <strong>{report.total_chunks_upserted}</strong> chunks in{' '}
              <strong>{report.duration_ms}ms</strong> (corpus <code>{report.corpus_version}</code>).
            </div>
          )}

          {/* Documents Table */}
          <div className="overflow-hidden rounded-xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Document</th>
                  <th className="px-3 py-2.5">Category</th>
                  <th className="px-3 py-2.5">Type</th>
                  <th className="px-3 py-2.5">Version</th>
                  <th className="px-3 py-2.5 text-right">Chunks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {documents.map((doc) => (
                  <tr key={doc.doc_id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2 font-medium text-slate-900">
                        <FileText className="h-3.5 w-3.5 shrink-0 text-indigo-500" />
                        <span>{doc.title}</span>
                      </div>
                      <div className="pl-5 font-mono text-[10px] text-slate-400">
                        {doc.source_file}
                      </div>
                    </td>
                    <td className="px-3 py-3 text-slate-600">{doc.category}</td>
                    <td className="px-3 py-3 uppercase text-slate-500">{doc.file_type}</td>
                    <td className="px-3 py-3 text-slate-600">v{doc.version}</td>
                    <td className="px-3 py-3 text-right font-semibold text-slate-700">
                      {doc.chunk_count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
