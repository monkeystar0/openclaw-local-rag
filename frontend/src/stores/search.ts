import { defineStore } from 'pinia'
import { ref } from 'vue'
import { searchApi, type SearchResult } from '@/api/client'

export const useSearchStore = defineStore('search', () => {
  const results = ref<SearchResult[]>([])
  const query = ref('')
  const searching = ref(false)
  const searchTime = ref(0)
  const total = ref(0)

  async function search(q: string, collectionIds?: string[], k = 10) {
    query.value = q
    searching.value = true
    try {
      const { data } = await searchApi.search(q, collectionIds, k)
      results.value = data.results
      searchTime.value = data.search_time_ms
      total.value = data.total
    } finally {
      searching.value = false
    }
  }

  function clear() {
    results.value = []
    query.value = ''
    total.value = 0
    searchTime.value = 0
  }

  return { results, query, searching, searchTime, total, search, clear }
})
