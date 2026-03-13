<template>
  <div>
    <div class="page-header">
      <h2>Collections</h2>
      <button class="btn-primary" @click="showCreate = true">
        <span>+</span> New Collection
      </button>
    </div>

    <div v-if="store.loading" class="empty-state"><span class="spinner"></span></div>

    <div v-else-if="store.collections.length === 0" class="empty-state">
      <div class="empty-icon">❐</div>
      <h3>No collections yet</h3>
      <p>Create your first collection to start organising documents.</p>
      <button class="btn-primary" style="margin-top: 16px" @click="showCreate = true">
        <span>+</span> Create Collection
      </button>
    </div>

    <div v-else class="collections-grid">
      <div v-for="coll in store.collections" :key="coll.id" class="card card-interactive collection-card">
        <div class="card-header">
          <router-link :to="`/collections/${coll.id}`" class="card-title">{{ coll.name }}</router-link>
          <div class="toggle" :class="{ active: coll.is_active }" @click="store.toggleCollection(coll.id)"></div>
        </div>
        <p class="card-desc">{{ coll.description || 'No description' }}</p>
        <div class="card-meta">
          <span class="badge badge-info">{{ coll.document_count }} docs</span>
          <span class="badge badge-muted">{{ coll.chunking_strategy }}</span>
          <span class="badge" :class="coll.is_active ? 'badge-success' : 'badge-muted'">
            {{ coll.is_active ? 'Active' : 'Inactive' }}
          </span>
        </div>
        <div class="card-actions">
          <button class="btn-secondary btn-sm" @click="startEdit(coll)">Edit</button>
          <button class="btn-danger btn-sm" @click="confirmDelete(coll)">Delete</button>
        </div>
      </div>
    </div>

    <!-- Create Modal -->
    <div v-if="showCreate" class="modal-overlay" @click.self="showCreate = false">
      <div class="modal">
        <h2>New Collection</h2>
        <div class="form-group">
          <label>Name *</label>
          <input v-model="form.name" placeholder="e.g. legal-documents" required />
        </div>
        <div class="form-group">
          <label>Description</label>
          <textarea v-model="form.description" rows="2" placeholder="What kind of documents?"></textarea>
        </div>
        <div class="form-group">
          <label>Chunking Strategy</label>
          <select v-model="form.chunking_strategy">
            <option value="sentence">Sentence</option>
            <option value="semantic">Semantic</option>
            <option value="code">Code</option>
            <option value="row_based">Row-based (CSV)</option>
          </select>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>Chunk Size</label>
            <input v-model.number="form.chunk_size" type="number" min="64" max="4096" />
          </div>
          <div class="form-group">
            <label>Chunk Overlap</label>
            <input v-model.number="form.chunk_overlap" type="number" min="0" max="2048" />
          </div>
        </div>
        <div class="form-group">
          <label>Embedding Model</label>
          <input v-model="form.embedding_model" />
        </div>
        <div class="actions">
          <button class="btn-secondary" @click="showCreate = false">Cancel</button>
          <button class="btn-primary" @click="doCreate" :disabled="!form.name">Create</button>
        </div>
      </div>
    </div>

    <!-- Edit Modal -->
    <div v-if="editTarget" class="modal-overlay" @click.self="editTarget = null">
      <div class="modal">
        <h2>Edit Collection</h2>
        <div class="form-group">
          <label>Name</label>
          <input v-model="editForm.name" />
        </div>
        <div class="form-group">
          <label>Description</label>
          <textarea v-model="editForm.description" rows="2"></textarea>
        </div>
        <div class="actions">
          <button class="btn-secondary" @click="editTarget = null">Cancel</button>
          <button class="btn-primary" @click="doEdit">Save</button>
        </div>
      </div>
    </div>

    <!-- Delete confirm -->
    <div v-if="deleteTarget" class="modal-overlay" @click.self="deleteTarget = null">
      <div class="modal">
        <h2>Delete Collection</h2>
        <p style="color: var(--text-secondary); line-height: 1.6">
          Are you sure you want to delete <strong style="color: var(--text-primary)">{{ deleteTarget.name }}</strong>
          and all its documents? This action cannot be undone.
        </p>
        <div class="actions">
          <button class="btn-secondary" @click="deleteTarget = null">Cancel</button>
          <button class="btn-danger" @click="doDelete">Delete</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useCollectionsStore } from '@/stores/collections'
import type { Collection } from '@/api/client'

const store = useCollectionsStore()
const showCreate = ref(false)
const editTarget = ref<Collection | null>(null)
const deleteTarget = ref<Collection | null>(null)

const form = reactive({
  name: '', description: '', chunking_strategy: 'sentence',
  chunk_size: 512, chunk_overlap: 128, embedding_model: 'nomic-embed-text',
})
const editForm = reactive({ name: '', description: '' })

onMounted(() => store.fetchCollections())

async function doCreate() {
  await store.createCollection(form)
  showCreate.value = false
  Object.assign(form, { name: '', description: '', chunking_strategy: 'sentence', chunk_size: 512, chunk_overlap: 128, embedding_model: 'nomic-embed-text' })
}

function startEdit(c: Collection) {
  editTarget.value = c
  editForm.name = c.name
  editForm.description = c.description
}

async function doEdit() {
  if (editTarget.value) {
    await store.updateCollection(editTarget.value.id, editForm)
    editTarget.value = null
  }
}

function confirmDelete(c: Collection) { deleteTarget.value = c }

async function doDelete() {
  if (deleteTarget.value) {
    await store.deleteCollection(deleteTarget.value.id)
    deleteTarget.value = null
  }
}
</script>

<style scoped>
.collections-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
}
.collection-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.card-title {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.card-desc {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.5;
}
.card-meta {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.card-actions {
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}
.empty-icon {
  font-size: 48px;
  opacity: 0.3;
  margin-bottom: 16px;
}
.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
</style>
