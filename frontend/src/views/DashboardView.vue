<template>
  <div>
    <div class="page-header">
      <h2>Dashboard</h2>
      <span class="badge" :class="health === 'healthy' ? 'badge-success' : 'badge-error'">
        {{ health ?? 'checking...' }}
      </span>
    </div>

    <div class="stats-grid">
      <div class="card stat-card">
        <div class="stat-icon">❐</div>
        <div class="value">{{ stats?.collections ?? '—' }}</div>
        <div class="label">Collections</div>
      </div>
      <div class="card stat-card">
        <div class="stat-icon">📄</div>
        <div class="value">{{ stats?.documents ?? '—' }}</div>
        <div class="label">Documents</div>
      </div>
      <div class="card stat-card">
        <div class="stat-icon">◧</div>
        <div class="value">{{ stats?.chunks ?? '—' }}</div>
        <div class="label">Chunks</div>
      </div>
      <div class="card stat-card">
        <div class="stat-icon">⛁</div>
        <div class="value">{{ formatSize(stats?.database_size_bytes ?? 0) }}</div>
        <div class="label">Database Size</div>
      </div>
    </div>

    <div class="info-row">
      <div class="card info-card">
        <div class="info-label">Vector Search</div>
        <div class="info-value">
          <span :class="['status-dot', stats?.vec_available ? 'dot-success' : 'dot-warning']"></span>
          {{ stats?.vec_available ? 'sqlite-vec loaded' : 'Fallback mode (brute-force)' }}
        </div>
      </div>
    </div>

    <div class="card search-card">
      <div class="section-label">Quick Search</div>
      <form @submit.prevent="doSearch" class="search-form">
        <input v-model="quickQuery" placeholder="Search your knowledge base..." />
        <button class="btn-primary" type="submit">Search</button>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { searchApi, healthApi, type Stats } from '@/api/client'

const stats = ref<Stats | null>(null)
const health = ref<string | null>(null)
const quickQuery = ref('')
const router = useRouter()

function formatSize(bytes: number): string {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

async function doSearch() {
  if (quickQuery.value.trim()) {
    router.push({ name: 'search', query: { q: quickQuery.value } })
  }
}

onMounted(async () => {
  try {
    const [statsRes, healthRes] = await Promise.all([searchApi.stats(), healthApi.check()])
    stats.value = statsRes.data
    health.value = healthRes.data.status
  } catch { health.value = 'unhealthy' }
})
</script>

<style scoped>
.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}
@media (max-width: 900px) { .stats-grid { grid-template-columns: repeat(2, 1fr); } }

.stat-icon {
  font-size: 22px;
  margin-bottom: 10px;
  opacity: 0.6;
}

.info-row {
  margin-bottom: 20px;
}
.info-card {
  padding: 16px 20px;
  display: flex;
  align-items: center;
  gap: 16px;
}
.info-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  flex-shrink: 0;
}
.info-value {
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 8px;
}
.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.dot-success { background: var(--success); box-shadow: 0 0 6px var(--success-subtle); }
.dot-warning { background: var(--warning); box-shadow: 0 0 6px var(--warning-subtle); }

.search-card {
  padding: 24px;
}
.search-form {
  display: flex;
  gap: 10px;
}
.search-form input {
  flex: 1;
}
</style>
