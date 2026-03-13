<template>
  <div class="app-layout">
    <nav class="sidebar">
      <div class="sidebar-brand">
        <div class="brand-logo">
          <span class="brand-icon">◈</span>
          <div>
            <h1>Local RAG</h1>
            <span class="version">Knowledge Manager</span>
          </div>
        </div>
      </div>
      <div class="sidebar-section-label">Navigation</div>
      <div class="sidebar-nav">
        <router-link to="/" class="nav-item" active-class="active" exact>
          <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>
          <span>Dashboard</span>
        </router-link>
        <router-link to="/collections" class="nav-item" active-class="active">
          <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
          <span>Collections</span>
        </router-link>
        <router-link to="/search" class="nav-item" active-class="active">
          <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <span>Search</span>
        </router-link>
      </div>
      <div class="sidebar-footer">
        <div class="sidebar-divider"></div>
        <div class="sidebar-info">
          <span class="badge badge-accent">v0.1.0</span>
          <span class="footer-text">Self-hosted RAG</span>
        </div>
        <div class="sidebar-copyright">
          &copy; {{ new Date().getFullYear() }} Designed by quantumbreak0
        </div>
      </div>
    </nav>
    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.app-layout {
  display: flex;
  min-height: 100vh;
}
.sidebar {
  width: 240px;
  background: var(--bg-secondary);
  border-right: 1px solid var(--border);
  padding: 0;
  flex-shrink: 0;
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}
.sidebar-brand {
  padding: 24px 20px 20px;
  border-bottom: 1px solid var(--border);
}
.brand-logo {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand-icon {
  font-size: 28px;
  color: var(--accent);
  line-height: 1;
}
.sidebar-brand h1 {
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.2;
}
.sidebar-brand .version {
  font-size: 11px;
  color: var(--text-muted);
  font-weight: 500;
}
.sidebar-section-label {
  font-size: 10px;
  font-weight: 700;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 1.2px;
  padding: 20px 20px 8px;
}
.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 0 8px;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 500;
  transition: all var(--transition);
  border-radius: var(--radius);
  text-decoration: none;
}
.nav-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}
.nav-item.active {
  color: var(--accent);
  background: var(--accent-subtle);
}
.nav-icon {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
}
.sidebar-footer {
  margin-top: auto;
  padding: 16px 20px;
}
.sidebar-divider {
  height: 1px;
  background: var(--border);
  margin-bottom: 16px;
}
.sidebar-info {
  display: flex;
  align-items: center;
  gap: 8px;
}
.footer-text {
  font-size: 11px;
  color: var(--text-muted);
}
.sidebar-copyright {
  font-size: 10px;
  color: var(--text-muted);
  margin-top: 12px;
  opacity: 0.6;
}
.main-content {
  flex: 1;
  padding: 32px 40px;
  margin-left: 240px;
  max-width: 1200px;
}
</style>
