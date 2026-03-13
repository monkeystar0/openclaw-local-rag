import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' }
})

export interface Collection {
  id: string
  name: string
  description: string
  embedding_model: string
  embedding_provider: string
  embedding_dimensions: number | null
  chunk_size: number
  chunk_overlap: number
  chunking_strategy: string
  is_active: boolean
  document_count: number
  created_at: string
  updated_at: string
}

export interface Document {
  id: string
  collection_id: string
  file_name: string
  file_type: string | null
  file_size: number | null
  file_hash: string | null
  chunk_count: number
  status: string
  error_message: string | null
  created_at: string
  updated_at: string
}

export interface DocumentDetail extends Document {
  chunks: { id: string; text: string; chunk_index: number }[]
}

export interface SearchResult {
  chunk_id: string
  text: string
  score: number
  document_id: string | null
  document_name: string | null
  collection_id: string | null
  collection_name: string | null
  metadata: Record<string, unknown>
}

export interface SearchResponse {
  query: string
  results: SearchResult[]
  total: number
  search_time_ms: number
}

export interface Stats {
  collections: number
  documents: number
  chunks: number
  database_size_bytes: number
  vec_available: boolean
}

export const collectionsApi = {
  list: (activeOnly = false) => api.get<Collection[]>('/collections', { params: { active_only: activeOnly } }),
  get: (id: string) => api.get<Collection>(`/collections/${id}`),
  create: (data: Partial<Collection>) => api.post<Collection>('/collections', data),
  update: (id: string, data: Partial<Collection>) => api.put<Collection>(`/collections/${id}`, data),
  delete: (id: string) => api.delete(`/collections/${id}`),
  toggle: (id: string) => api.patch<Collection>(`/collections/${id}/toggle`),
}

export const documentsApi = {
  list: (collectionId: string, limit = 50, offset = 0) =>
    api.get<Document[]>(`/collections/${collectionId}/documents`, { params: { limit, offset } }),
  get: (id: string) => api.get<DocumentDetail>(`/documents/${id}`),
  upload: (collectionId: string, files: File[]) => {
    const formData = new FormData()
    files.forEach(f => formData.append('files', f))
    return api.post<Document[]>(`/collections/${collectionId}/documents/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 300000,
    })
  },
  delete: (id: string) => api.delete(`/documents/${id}`),
  reindex: (id: string) => api.post<Document>(`/documents/${id}/reindex`),
}

export const searchApi = {
  search: (query: string, collectionIds?: string[], k = 10) =>
    api.post<SearchResponse>('/search', { query, collection_ids: collectionIds, k }),
  stats: () => api.get<Stats>('/search/stats'),
}

export const healthApi = {
  check: () => axios.get('/health'),
}

export default api
