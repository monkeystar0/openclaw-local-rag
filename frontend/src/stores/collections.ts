import { defineStore } from 'pinia'
import { ref } from 'vue'
import { collectionsApi, type Collection } from '@/api/client'

export const useCollectionsStore = defineStore('collections', () => {
  const collections = ref<Collection[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetchCollections(activeOnly = false) {
    loading.value = true
    error.value = null
    try {
      const { data } = await collectionsApi.list(activeOnly)
      collections.value = data
    } catch (e: any) {
      error.value = e?.response?.data?.detail || e.message
    } finally {
      loading.value = false
    }
  }

  async function createCollection(payload: Partial<Collection>) {
    const { data } = await collectionsApi.create(payload)
    collections.value.unshift(data)
    return data
  }

  async function updateCollection(id: string, payload: Partial<Collection>) {
    const { data } = await collectionsApi.update(id, payload)
    const idx = collections.value.findIndex(c => c.id === id)
    if (idx >= 0) collections.value[idx] = data
    return data
  }

  async function deleteCollection(id: string) {
    await collectionsApi.delete(id)
    collections.value = collections.value.filter(c => c.id !== id)
  }

  async function toggleCollection(id: string) {
    const { data } = await collectionsApi.toggle(id)
    const idx = collections.value.findIndex(c => c.id === id)
    if (idx >= 0) collections.value[idx] = data
    return data
  }

  return { collections, loading, error, fetchCollections, createCollection, updateCollection, deleteCollection, toggleCollection }
})
