export interface Citation {
  index: number
  chunk_id: string
  doc_id: string
  title: string
  source_file: string
  file_type: string
  category: string
  section_heading: string
  page_or_slide: number
  version: string
  effective_date: string
  relevance_score: number
  excerpt: string
}

export interface UserProfile {
  email: string
  name: string
  department: string
  picture?: string | null
  auth_mode: 'google_oauth' | 'dev_bypass'
}

export interface ChatResponse {
  session_id: string
  message_id: string
  answer: string
  citations: Citation[]
  confidence: number
  guardrail_status: 'passed' | 'sanitized' | 'blocked' | 'out_of_scope'
  guardrail_mode: string
  guardrail_flags: string[]
  cache_hit: boolean
  model_used: string
  reranker_used: string
  retrieval_mode: string
  rewritten_query?: string | null
  latency_ms: number
  created_at: string
}

export interface MessageItem {
  message_id: string
  role: 'user' | 'assistant'
  content: string
  citations: Citation[]
  metadata?: {
    confidence?: number
    guardrail_status?: 'passed' | 'sanitized' | 'blocked' | 'out_of_scope'
    guardrail_mode?: string
    guardrail_flags?: string[]
    cache_hit?: boolean
    model_used?: string
    reranker_used?: string
    latency_ms?: number
    rewritten_query?: string | null
  }
  feedback?: 'up' | 'down' | null
  created_at: string
}

export interface SessionSummary {
  session_id: string
  title: string
  message_count: number
  updated_at: string
}

export interface DocumentSummary {
  doc_id: string
  title: string
  source_file: string
  file_type: string
  category: string
  version: string
  effective_date: string
  chunk_count: number
  doc_hash: string
}

export interface IngestionReport {
  scanned_files: number
  indexed_files: number
  skipped_unchanged: number
  deleted_stale_docs: number
  total_chunks_upserted: number
  corpus_version: string
  errors: string[]
  duration_ms: number
}

export interface SystemStatus {
  app_name: string
  version: string
  env: string
  oauth_configured: boolean
  dev_bypass_enabled: boolean
  embedding_provider: string
  embedding_dim: number
  reranker_provider: string
  model_armor_mode: string
  configured_llms: string[]
  qdrant_mode: string
  indexed_documents: number
  indexed_chunks: number
  cache: {
    enabled: boolean
    entries: number
    threshold: number
    ttl_seconds: number
    corpus_version: string
  }
  langsmith_tracing: boolean
}
