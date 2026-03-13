<template>
  <div>
    <div class="page-header">
      <h2>Search</h2>
    </div>

    <div class="card search-card">
      <form @submit.prevent="doSearch" class="search-form">
        <div class="search-input-wrapper">
          <span class="search-input-icon">⌕</span>
          <input
            v-model="queryText"
            placeholder="Search your knowledge base..."
            autofocus
            class="search-input"
          />
        </div>
        <button class="btn-primary" type="submit" :disabled="!queryText.trim() || store.searching">
          {{ store.searching ? 'Searching...' : 'Search' }}
        </button>
      </form>
      <p class="search-hint">
        Searches across all active collections using hybrid vector + keyword search.
      </p>
    </div>

    <div v-if="store.searching" class="empty-state"><span class="spinner"></span></div>

    <div v-else-if="store.results.length > 0" class="results-section">
      <div class="results-meta">
        {{ store.total }} result{{ store.total !== 1 ? 's' : '' }}
        <span class="meta-sep">·</span>
        {{ store.searchTime.toFixed(0) }}ms
      </div>
      <div class="results-list">
        <div
          v-for="(r, idx) in store.results"
          :key="r.chunk_id"
          class="card result-card"
          :class="{ 'result-expanded': expanded === idx }"
          @click="toggleExpand(idx)"
        >
          <div class="result-header">
            <div class="result-source">
              <span class="badge badge-accent">{{ r.collection_name }}</span>
              <span class="result-doc-name">{{ r.document_name }}</span>
            </div>
            <div class="result-score">
              <div class="score-bar"><div class="score-bar-fill" :style="{ width: (r.score * 100) + '%' }"></div></div>
              <span class="score-label">{{ (r.score * 100).toFixed(1) }}%</span>
            </div>
          </div>
          <p class="result-text" :class="{ expanded: expanded === idx }">{{ r.text }}</p>
          <div class="result-expand-hint" v-if="expanded !== idx">Click to expand</div>
        </div>
      </div>
    </div>

    <div v-else-if="searched && !store.searching" class="empty-state">
      <div class="empty-icon">⌕</div>
      <h3>No results found</h3>
      <p>Try different keywords or check that collections are active.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useSearchStore } from '@/stores/search'

const store = useSearchStore()
const queryText = ref('')
const searched = ref(false)
const expanded = ref<number | null>(null)
const route = useRoute()

function toggleExpand(idx: number) {
  expanded.value = expanded.value === idx ? null : idx
}

async function doSearch() {
  if (!queryText.value.trim()) return
  searched.value = true
  expanded.value = null
  await store.search(queryText.value)
}

onMounted(() => {
  const q = route.query.q as string
  if (q) {
    queryText.value = q
    doSearch()
  }
})
</script>

<style scoped>
.search-card {
  padding: 24px;
}
.search-form {
  display: flex;
  gap: 10px;
  align-items: stretch;
}
.search-input-wrapper {
  flex: 1;
  position: relative;
}
.search-input-icon {
  position: absolute;
  left: 14px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 16px;
  color: var(--text-muted);
  pointer-events: none;
}
.search-input {
  width: 100%;
  padding-left: 40px;
}
.search-hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-muted);
}

.results-section {
  margin-top: 24px;
}
.results-meta {
  font-size: 13px;
  color: var(--text-muted);
  margin-bottom: 14px;
  font-weight: 500;
}
.meta-sep { margin: 0 4px; }

.results-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.result-card {
  cursor: pointer;
  padding: 18px 22px;
  position: relative;
}
.result-card:hover {
  border-color: var(--accent);
}
.result-card.result-expanded {
  border-color: var(--accent);
  box-shadow: 0 4px 20px rgba(99, 102, 241, 0.08);
}
.result-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.result-source {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
}
.result-doc-name {
  font-weight: 600;
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.result-score {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}
.score-label {
  font-size: 12px;
  color: var(--text-muted);
  font-weight: 600;
  min-width: 40px;
  text-align: right;
}
.result-text {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.7;
  max-height: 60px;
  overflow: hidden;
  transition: max-height 0.3s ease;
}
.result-text.expanded {
  max-height: 2000px;
}
.result-expand-hint {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 8px;
  font-weight: 500;
}
.empty-icon {
  font-size: 48px;
  opacity: 0.3;
  margin-bottom: 16px;
}
</style>
