<template>
  <div>
    <div class="page-header">
      <div class="header-left">
        <router-link to="/collections" class="back-link">&larr; Collections</router-link>
        <h2>{{ collection?.name ?? 'Documents' }}</h2>
        <span v-if="collection" class="badge" :class="collection.is_active ? 'badge-success' : 'badge-muted'">
          {{ collection.is_active ? 'Active' : 'Inactive' }}
        </span>
      </div>
    </div>

    <!-- Upload area -->
    <div class="upload-zone"
         @dragover.prevent="dragActive = true"
         @dragleave="dragActive = false"
         @drop.prevent="handleDrop"
         :class="{ 'drag-active': dragActive }">
      <div class="upload-icon">⇪</div>
      <div class="upload-text">
        <p class="upload-title">Drag & drop files here</p>
        <p class="upload-hint">or</p>
      </div>
      <button class="btn-primary" @click="triggerFileInput">Browse Files</button>
      <input
        ref="fileInputRef"
        type="file"
        multiple
        @change="handleFileSelect"
        style="display: none"
        accept=".pdf,.docx,.pptx,.xlsx,.html,.md,.csv,.txt,.py,.js,.ts"
      />
      <p class="upload-formats">
        PDF, DOCX, PPTX, XLSX, HTML, Markdown, CSV, TXT, Code
      </p>
    </div>

    <!-- Upload progress -->
    <div v-if="uploading" class="card upload-progress">
      <span class="spinner"></span>
      <span>Uploading {{ uploadCount }} file(s)...</span>
    </div>

    <!-- Document list -->
    <div v-if="docStore.loading" class="empty-state"><span class="spinner"></span></div>

    <div v-else-if="docStore.documents.length === 0" class="empty-state">
      <div class="empty-icon">📄</div>
      <h3>No documents yet</h3>
      <p>Upload your first document above.</p>
    </div>

    <div v-else class="doc-list">
      <div class="section-label">{{ docStore.documents.length }} document{{ docStore.documents.length !== 1 ? 's' : '' }}</div>
      <div v-for="doc in docStore.documents" :key="doc.id" class="card doc-row">
        <div class="doc-info">
          <span class="doc-icon">{{ fileIcon(doc.file_type) }}</span>
          <div class="doc-details">
            <div class="doc-name">{{ doc.file_name }}</div>
            <div class="doc-meta">
              {{ formatSize(doc.file_size) }}
              <span class="meta-sep">·</span>
              {{ doc.chunk_count }} chunks
              <span class="meta-sep">·</span>
              {{ formatDate(doc.created_at) }}
            </div>
          </div>
        </div>
        <div class="doc-actions">
          <span class="badge" :class="statusClass(doc.status)">
            <span v-if="doc.status === 'processing'" class="spinner" style="width: 10px; height: 10px; border-width: 1.5px; margin-right: 4px"></span>
            {{ doc.status }}
          </span>
          <button class="btn-danger btn-sm" @click="confirmDeleteDoc(doc)">Delete</button>
        </div>
      </div>
    </div>

    <!-- Delete confirm -->
    <div v-if="deleteTarget" class="modal-overlay" @click.self="deleteTarget = null">
      <div class="modal">
        <h2>Delete Document</h2>
        <p style="color: var(--text-secondary); line-height: 1.6">
          Delete <strong style="color: var(--text-primary)">{{ deleteTarget.file_name }}</strong>?
          This will remove all associated chunks and embeddings.
        </p>
        <div class="actions">
          <button class="btn-secondary" @click="deleteTarget = null">Cancel</button>
          <button class="btn-danger" @click="doDeleteDoc">Delete</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { collectionsApi, type Collection, type Document } from '@/api/client'
import { useDocumentsStore } from '@/stores/documents'

const props = defineProps<{ id: string }>()
const docStore = useDocumentsStore()
const collection = ref<Collection | null>(null)
const dragActive = ref(false)
const uploading = ref(false)
const uploadCount = ref(0)
const deleteTarget = ref<Document | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)

onMounted(async () => {
  const { data } = await collectionsApi.get(props.id)
  collection.value = data
  docStore.fetchDocuments(props.id)
})

onBeforeUnmount(() => {
  docStore.stopPolling()
})

function triggerFileInput() {
  fileInputRef.value?.click()
}

function fileIcon(type: string | null): string {
  const icons: Record<string, string> = { '.pdf': '📄', '.docx': '📝', '.md': '📋', '.csv': '📊', '.html': '🌐', '.py': '🐍', '.js': '📦' }
  return icons[type ?? ''] ?? '📁'
}

function formatSize(bytes: number | null): string {
  if (!bytes) return '—'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function formatDate(iso: string): string {
  if (!iso) return ''
  return new Date(iso + 'Z').toLocaleDateString()
}

function statusClass(s: string): string {
  return { pending: 'badge-warning', processing: 'badge-info', indexed: 'badge-success', error: 'badge-error' }[s] ?? 'badge-muted'
}

async function handleDrop(e: DragEvent) {
  dragActive.value = false
  const files = Array.from(e.dataTransfer?.files ?? [])
  if (files.length) await doUpload(files)
}

function handleFileSelect(e: Event) {
  const files = Array.from((e.target as HTMLInputElement).files ?? [])
  if (files.length) doUpload(files)
}

async function doUpload(files: File[]) {
  uploading.value = true
  uploadCount.value = files.length
  try {
    await docStore.uploadFiles(props.id, files)
  } finally {
    uploading.value = false
  }
}

function confirmDeleteDoc(d: Document) { deleteTarget.value = d }

async function doDeleteDoc() {
  if (deleteTarget.value) {
    await docStore.deleteDocument(deleteTarget.value.id)
    deleteTarget.value = null
  }
}
</script>

<style scoped>
.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
}
.back-link {
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 500;
  transition: color var(--transition);
}
.back-link:hover { color: var(--accent); }

.upload-zone {
  border: 2px dashed var(--border);
  border-radius: var(--radius-xl);
  text-align: center;
  padding: 40px 24px;
  transition: all var(--transition);
  background: var(--bg-card);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.upload-zone:hover {
  border-color: var(--border-hover);
}
.upload-zone.drag-active {
  border-color: var(--accent);
  background: var(--accent-subtle);
  box-shadow: 0 0 0 4px var(--accent-glow);
}
.upload-icon {
  font-size: 32px;
  color: var(--text-muted);
  opacity: 0.6;
  margin-bottom: 4px;
}
.upload-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-secondary);
}
.upload-hint {
  font-size: 13px;
  color: var(--text-muted);
}
.upload-formats {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 4px;
}

.upload-progress {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 20px;
  font-size: 13px;
  color: var(--text-secondary);
}

.doc-list {
  margin-top: 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.doc-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
}
.doc-info {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}
.doc-icon {
  font-size: 26px;
  flex-shrink: 0;
}
.doc-details {
  min-width: 0;
}
.doc-name {
  font-weight: 600;
  font-size: 14px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.doc-meta {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 3px;
}
.meta-sep { margin: 0 4px; }
.doc-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
.empty-icon {
  font-size: 48px;
  opacity: 0.3;
  margin-bottom: 16px;
}
</style>
