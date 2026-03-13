import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { documentsApi, type Document } from '@/api/client'

const POLL_INTERVAL_MS = 2000
const ACTIVE_STATUSES = new Set(['pending', 'processing'])

export const useDocumentsStore = defineStore('documents', () => {
  const documents = ref<Document[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  let _pollTimer: ReturnType<typeof setInterval> | null = null
  let _currentCollectionId: string | null = null

  const hasPendingDocuments = computed(() =>
    documents.value.some(d => ACTIVE_STATUSES.has(d.status))
  )

  async function fetchDocuments(collectionId: string) {
    loading.value = true
    error.value = null
    _currentCollectionId = collectionId
    try {
      const { data } = await documentsApi.list(collectionId)
      documents.value = data
      _syncPolling()
    } catch (e: any) {
      error.value = e?.response?.data?.detail || e.message
    } finally {
      loading.value = false
    }
  }

  async function _refreshQuiet() {
    if (!_currentCollectionId) return
    try {
      const { data } = await documentsApi.list(_currentCollectionId)
      documents.value = data
      _syncPolling()
    } catch {
      // silent — next poll will retry
    }
  }

  function _syncPolling() {
    if (hasPendingDocuments.value && !_pollTimer) {
      _pollTimer = setInterval(_refreshQuiet, POLL_INTERVAL_MS)
    } else if (!hasPendingDocuments.value && _pollTimer) {
      clearInterval(_pollTimer)
      _pollTimer = null
    }
  }

  async function uploadFiles(collectionId: string, files: File[]) {
    const { data } = await documentsApi.upload(collectionId, files)
    documents.value.unshift(...data)
    _syncPolling()
    return data
  }

  async function deleteDocument(id: string) {
    await documentsApi.delete(id)
    documents.value = documents.value.filter(d => d.id !== id)
    _syncPolling()
  }

  function stopPolling() {
    if (_pollTimer) {
      clearInterval(_pollTimer)
      _pollTimer = null
    }
    _currentCollectionId = null
  }

  return {
    documents,
    loading,
    error,
    hasPendingDocuments,
    fetchDocuments,
    uploadFiles,
    deleteDocument,
    stopPolling,
  }
})
