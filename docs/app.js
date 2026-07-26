(() => {
  "use strict";

  const config = window.APP_CONFIG || {};
  const API = String(config.API_BASE_URL || "").replace(/\/$/, "");
  const PAGE_SIZE = Number(config.PAGE_SIZE || 10);
  const ACTOR = config.ACTOR_NAME || "練習使用者";

  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];

  const state = {
    page: 1,
    pages: 1,
    total: 0,
    query: "",
    categoryId: "",
    status: "",
    sort: "newest",
    categories: [],
    documents: [],
    activeDocument: null,
    apiOnline: false,
  };

  const els = {
    sidebar: $("#sidebar"),
    sidebarScrim: $("#sidebarScrim"),
    menuBtn: $("#menuBtn"),
    apiPill: $("#apiPill"),
    apiStatusText: $("#apiStatusText"),
    searchInput: $("#searchInput"),
    categoryFilter: $("#categoryFilter"),
    statusFilter: $("#statusFilter"),
    sortSelect: $("#sortSelect"),
    loading: $("#loadingBlock"),
    error: $("#errorBlock"),
    errorMessage: $("#errorMessage"),
    empty: $("#emptyState"),
    tableWrap: $("#tableWrap"),
    rows: $("#documentRows"),
    pagination: $("#pagination"),
    pageIndicator: $("#pageIndicator"),
    paginationSummary: $("#paginationSummary"),
    prev: $("#prevPageBtn"),
    next: $("#nextPageBtn"),
    uploadModal: $("#uploadModal"),
    uploadForm: $("#uploadForm"),
    uploadError: $("#uploadError"),
    uploadSubmit: $("#uploadSubmitBtn"),
    fileInput: $("#fileInput"),
    dropZone: $("#dropZone"),
    dropTitle: $("#dropTitle"),
    editModal: $("#editModal"),
    editForm: $("#editForm"),
    editError: $("#editError"),
    editSubmit: $("#editSubmitBtn"),
    deleteModal: $("#deleteModal"),
    confirmDelete: $("#confirmDeleteBtn"),
    detailDrawer: $("#detailDrawer"),
    drawerScrim: $("#drawerScrim"),
    detailBody: $("#detailBody"),
    toastRegion: $("#toastRegion"),
  };

  function escapeHtml(value = "") {
    return String(value).replace(/[&<>'"]/g, char => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;"
    }[char]));
  }

  function icon(id) {
    return `<svg class="icon" aria-hidden="true"><use href="#${id}"/></svg>`;
  }

  function formatBytes(bytes) {
    const number = Number(bytes || 0);
    if (number < 1024) return `${number} B`;
    const units = ["KB", "MB", "GB", "TB"];
    let value = number / 1024;
    let index = 0;
    while (value >= 1024 && index < units.length - 1) {
      value /= 1024;
      index += 1;
    }
    return `${value >= 10 ? value.toFixed(0) : value.toFixed(1)} ${units[index]}`;
  }

  function formatDate(value, includeTime = true) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat("zh-TW", {
      year: "numeric", month: "2-digit", day: "2-digit",
      ...(includeTime ? { hour: "2-digit", minute: "2-digit", hour12: false } : {})
    }).format(date);
  }

  function apiUrl(path = "") {
    return `${API}${path.startsWith("/") ? path : `/${path}`}`;
  }

  async function apiRequest(path, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    headers.set("X-Actor", ACTOR);
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    let response;
    try {
      response = await fetch(apiUrl(path), { ...options, headers });
    } catch (networkError) {
      const error = new Error("無法連線到後端 API。請確認 Flask 是否已啟動，以及 frontend/config.js 的 API_BASE_URL 是否正確。");
      error.cause = networkError;
      error.code = "network_error";
      throw error;
    }

    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await response.json() : null;
    if (!response.ok || payload?.ok === false) {
      const error = new Error(payload?.error?.message || `API 回應錯誤（HTTP ${response.status}）。`);
      error.status = response.status;
      error.code = payload?.error?.code || "api_error";
      error.details = payload?.error?.details;
      throw error;
    }
    return payload;
  }

  function setApiStatus(status, text) {
    els.apiPill.classList.remove("checking", "online", "offline");
    els.apiPill.classList.add(status);
    els.apiStatusText.textContent = text;
    state.apiOnline = status === "online";
  }

  function toast(title, message, type = "success") {
    const node = document.createElement("div");
    node.className = `toast ${type === "error" ? "error" : ""}`;
    node.style.position = "relative";
    node.innerHTML = `${icon(type === "error" ? "i-alert" : "i-check")}<div><strong>${escapeHtml(title)}</strong><p>${escapeHtml(message)}</p></div><button aria-label="關閉">×</button>`;
    $("button", node).addEventListener("click", () => node.remove());
    els.toastRegion.append(node);
    setTimeout(() => node.remove(), 5200);
  }

  function setLoading(loading) {
    els.loading.hidden = !loading;
    if (loading) {
      els.error.hidden = true;
      els.empty.hidden = true;
      els.tableWrap.hidden = true;
      els.pagination.hidden = true;
    }
  }

  function showError(message) {
    els.loading.hidden = true;
    els.error.hidden = false;
    els.errorMessage.textContent = message;
    els.empty.hidden = true;
    els.tableWrap.hidden = true;
    els.pagination.hidden = true;
  }

  function showDocuments() {
    els.loading.hidden = true;
    els.error.hidden = true;
    const isEmpty = state.documents.length === 0;
    els.empty.hidden = !isEmpty;
    els.tableWrap.hidden = isEmpty;
    els.pagination.hidden = isEmpty;
  }

  async function checkHealth() {
    setApiStatus("checking", "API 檢查中");
    try {
      const payload = await apiRequest("/health");
      const connected = payload.data?.database === "connected";
      setApiStatus(connected ? "online" : "offline", connected ? "API 已連線" : "資料庫未連線");
      return connected;
    } catch (error) {
      setApiStatus("offline", "API 未連線");
      return false;
    }
  }

  async function loadCategories() {
    const payload = await apiRequest("/categories");
    state.categories = payload.data || [];
    const options = state.categories.map(category => `<option value="${category.id}">${escapeHtml(category.code)} ${escapeHtml(category.name)}</option>`).join("");
    [$("#categoryFilter"), $("#uploadCategory"), $("#editCategory")].forEach((select, index) => {
      const first = index === 0 ? '<option value="">全部分類</option>' : '<option value="">暫不分類</option>';
      select.innerHTML = first + options;
    });
  }

  async function loadStats() {
    const payload = await apiRequest("/stats");
    const data = payload.data || {};
    $("#statTotal").textContent = data.total ?? 0;
    $("#statPending").textContent = data.pending_review ?? 0;
    $("#statConfirmed").textContent = data.confirmed ?? 0;
    $("#statToday").textContent = data.added_today ?? 0;
    $("#statPercent").textContent = `${data.classified_percent ?? 0}% 完成`;
  }

  function buildQueryString() {
    const params = new URLSearchParams({
      page: String(state.page),
      page_size: String(PAGE_SIZE),
      sort: state.sort,
    });
    if (state.query) params.set("q", state.query);
    if (state.categoryId) params.set("category_id", state.categoryId);
    if (state.status) params.set("status", state.status);
    return params.toString();
  }

  async function loadDocuments({ keepScroll = false } = {}) {
    setLoading(true);
    try {
      const payload = await apiRequest(`/documents?${buildQueryString()}`);
      state.documents = payload.data || [];
      state.total = payload.meta?.total || 0;
      state.pages = Math.max(payload.meta?.pages || 1, 1);
      if (state.page > state.pages) {
        state.page = state.pages;
        return loadDocuments({ keepScroll });
      }
      renderDocuments();
      showDocuments();
      if (!keepScroll) $("#libraryView").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      showError(error.message);
      setApiStatus("offline", "API 未連線");
    }
  }

  function renderDocuments() {
    els.rows.innerHTML = state.documents.map(document => {
      const extension = (document.extension || "file").toLowerCase();
      const statusClass = document.status === "classified" ? "classified" : "pending";
      const statusLabel = document.status === "classified" ? "已分類" : "待確認";
      const tags = (document.tags || []).length
        ? document.tags.slice(0, 4).map(tag => `<span class="tag-chip">${escapeHtml(tag)}</span>`).join("")
        : '<span class="muted">未設定</span>';
      return `
        <tr data-document-id="${document.id}">
          <td><div class="file-cell"><span class="file-badge ${escapeHtml(extension)}">${escapeHtml(extension.slice(0, 4))}</span><div><div class="file-title" title="${escapeHtml(document.title)}">${escapeHtml(document.title)}</div><div class="file-sub">${escapeHtml(document.original_name)} · ${escapeHtml(document.created_by || "—")}</div></div></div></td>
          <td><div class="category-cell"><span class="case-code">${escapeHtml(document.case_code || "未綁定案件")}</span><span class="category-chip">${escapeHtml(document.category?.name || "尚未分類")}</span><span class="status-chip ${statusClass}">${statusLabel}</span></div></td>
          <td><div class="tags-wrap">${tags}</div></td>
          <td><span class="muted">${formatBytes(document.size_bytes)}</span></td>
          <td><span class="muted">${formatDate(document.created_at)}</span></td>
          <td><div class="actions">
            <button class="action-btn" data-action="view" title="查看詳細資料" aria-label="查看詳細資料">${icon("i-eye")}</button>
            <button class="action-btn" data-action="download" title="下載" aria-label="下載">${icon("i-download")}</button>
            <button class="action-btn" data-action="edit" title="編輯 Metadata" aria-label="編輯">${icon("i-edit")}</button>
            <button class="action-btn delete" data-action="delete" title="刪除" aria-label="刪除">${icon("i-trash")}</button>
          </div></td>
        </tr>`;
    }).join("");

    const start = state.total ? (state.page - 1) * PAGE_SIZE + 1 : 0;
    const end = Math.min(state.page * PAGE_SIZE, state.total);
    els.paginationSummary.textContent = `第 ${start}–${end} 筆，共 ${state.total} 筆`;
    els.pageIndicator.textContent = `${state.page} / ${state.pages}`;
    els.prev.disabled = state.page <= 1;
    els.next.disabled = state.page >= state.pages;
  }

  function findDocument(id) {
    return state.documents.find(item => item.id === id) || null;
  }

  function openModal(layer) {
    layer.classList.add("open");
    layer.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function closeModal(layer) {
    layer.classList.remove("open");
    layer.setAttribute("aria-hidden", "true");
    if (!els.detailDrawer.classList.contains("open") && !els.sidebar.classList.contains("open")) {
      document.body.style.overflow = "";
    }
  }

  function closeAllModals() {
    $$(".modal-layer.open").forEach(closeModal);
  }

  function setButtonLoading(button, loading, text) {
    if (!button.dataset.originalHtml) button.dataset.originalHtml = button.innerHTML;
    button.disabled = loading;
    button.innerHTML = loading ? `<span class="spinner" style="width:15px;height:15px;border-width:2px"></span>${escapeHtml(text)}` : button.dataset.originalHtml;
  }

  function openUpload() {
    els.uploadForm.reset();
    els.uploadError.hidden = true;
    els.dropTitle.textContent = "選擇檔案或拖曳至此";
    openModal(els.uploadModal);
  }

  async function submitUpload(event) {
    event.preventDefault();
    els.uploadError.hidden = true;
    const file = els.fileInput.files[0];
    if (!file) {
      els.uploadError.textContent = "請先選擇檔案。";
      els.uploadError.hidden = false;
      return;
    }
    const data = new FormData(els.uploadForm);
    setButtonLoading(els.uploadSubmit, true, "上傳中");
    try {
      await apiRequest("/documents", { method: "POST", body: data });
      closeModal(els.uploadModal);
      toast("上傳完成", `${file.name} 已建立文件索引並寫入 PostgreSQL。`);
      state.page = 1;
      await Promise.all([loadStats(), loadDocuments({ keepScroll: true })]);
    } catch (error) {
      els.uploadError.textContent = error.message;
      els.uploadError.hidden = false;
    } finally {
      setButtonLoading(els.uploadSubmit, false);
    }
  }

  async function openDetails(document) {
    state.activeDocument = document;
    $("#detailTitle").textContent = document.title;
    $("#detailSubtitle").textContent = `${document.case_code || "未綁定案件"} · ${document.original_name}`;
    els.detailBody.innerHTML = '<div class="loading-block" style="min-height:240px"><span class="spinner"></span><p>讀取文件詳細資料與稽核紀錄…</p></div>';
    els.detailDrawer.classList.add("open");
    els.detailDrawer.setAttribute("aria-hidden", "false");
    els.drawerScrim.classList.add("open");
    documentBodyLock(true);

    try {
      const [detailPayload, auditPayload] = await Promise.all([
        apiRequest(`/documents/${document.id}`),
        apiRequest(`/documents/${document.id}/audit-logs`),
      ]);
      state.activeDocument = detailPayload.data;
      renderDetail(detailPayload.data, auditPayload.data || []);
    } catch (error) {
      els.detailBody.innerHTML = `<div class="error-block">${icon("i-alert")}<div><strong>讀取失敗</strong><p>${escapeHtml(error.message)}</p></div></div>`;
    }
  }

  function renderDetail(document, logs) {
    const extension = (document.extension || "file").toLowerCase();
    const tags = (document.tags || []).length ? document.tags.map(tag => `<span class="tag-chip">${escapeHtml(tag)}</span>`).join("") : "未設定";
    const auditHtml = logs.length ? logs.map(log => `
      <div class="audit-item"><strong>${escapeHtml(auditActionLabel(log.action))}</strong><p>${escapeHtml(log.actor)} · ${formatDate(log.created_at)}</p></div>`).join("") : '<p class="muted">目前沒有稽核紀錄。</p>';
    els.detailBody.innerHTML = `
      <div class="detail-hero"><span class="file-badge ${escapeHtml(extension)}">${escapeHtml(extension.slice(0,4))}</span><div><strong>${escapeHtml(document.title)}</strong><div class="file-sub">${escapeHtml(document.original_name)}</div></div></div>
      <dl class="detail-grid">
        <div class="detail-card"><dt>案件代碼</dt><dd>${escapeHtml(document.case_code || "未設定")}</dd></div>
        <div class="detail-card"><dt>分類</dt><dd>${escapeHtml(document.category?.name || "尚未分類")}</dd></div>
        <div class="detail-card"><dt>狀態</dt><dd>${document.status === "classified" ? "已完成分類" : "待人工確認"}</dd></div>
        <div class="detail-card"><dt>檔案大小</dt><dd>${formatBytes(document.size_bytes)}</dd></div>
        <div class="detail-card"><dt>上傳者</dt><dd>${escapeHtml(document.created_by || "—")}</dd></div>
        <div class="detail-card"><dt>上傳時間</dt><dd>${formatDate(document.created_at)}</dd></div>
        <div class="detail-card full"><dt>標籤</dt><dd><div class="tags-wrap">${tags}</div></dd></div>
        <div class="detail-card full"><dt>文件說明</dt><dd>${escapeHtml(document.description || "未填寫")}</dd></div>
        <div class="detail-card full"><dt>SHA-256</dt><dd style="font-family:monospace;font-size:9px">${escapeHtml(document.checksum_sha256 || "—")}</dd></div>
      </dl>
      <div class="audit-list"><h3>稽核紀錄</h3>${auditHtml}</div>`;
  }

  function auditActionLabel(action) {
    const labels = {
      document_uploaded: "文件已上傳",
      sample_document_created: "建立範例文件",
      document_metadata_updated: "文件 Metadata 已更新",
      classification_confirmed: "分類已人工確認",
      document_soft_deleted: "文件已軟刪除",
    };
    return labels[action] || action;
  }

  function closeDrawer() {
    els.detailDrawer.classList.remove("open");
    els.detailDrawer.setAttribute("aria-hidden", "true");
    els.drawerScrim.classList.remove("open");
    documentBodyLock(false);
  }

  function documentBodyLock(lock) {
    document.body.style.overflow = lock ? "hidden" : "";
  }

  function openEdit(document) {
    state.activeDocument = document;
    $("#editTitle").value = document.title || "";
    $("#editCaseCode").value = document.case_code || "";
    $("#editCategory").value = document.category?.id || "";
    $("#editTags").value = (document.tags || []).join(", ");
    $("#editDescription").value = document.description || "";
    els.editError.hidden = true;
    openModal(els.editModal);
  }

  async function submitEdit(event) {
    event.preventDefault();
    if (!state.activeDocument) return;
    const formData = new FormData(els.editForm);
    const payload = {
      title: formData.get("title"),
      case_code: formData.get("case_code"),
      category_id: formData.get("category_id") ? Number(formData.get("category_id")) : null,
      tags: formData.get("tags"),
      description: formData.get("description"),
    };
    els.editError.hidden = true;
    setButtonLoading(els.editSubmit, true, "儲存中");
    try {
      const result = await apiRequest(`/documents/${state.activeDocument.id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      state.activeDocument = result.data;
      closeModal(els.editModal);
      closeDrawer();
      toast("修改完成", "文件 Metadata 已更新，原始檔案沒有被覆寫。");
      await Promise.all([loadStats(), loadDocuments({ keepScroll: true })]);
    } catch (error) {
      els.editError.textContent = error.message;
      els.editError.hidden = false;
    } finally {
      setButtonLoading(els.editSubmit, false);
    }
  }

  function openDelete(document) {
    state.activeDocument = document;
    $("#deleteDocumentName").textContent = document.title;
    openModal(els.deleteModal);
  }

  async function confirmDelete() {
    if (!state.activeDocument) return;
    setButtonLoading(els.confirmDelete, true, "刪除中");
    try {
      await apiRequest(`/documents/${state.activeDocument.id}`, { method: "DELETE" });
      closeModal(els.deleteModal);
      closeDrawer();
      toast("文件已刪除", "此文件已從有效清單移除，稽核資料仍保留。", "success");
      await Promise.all([loadStats(), loadDocuments({ keepScroll: true })]);
    } catch (error) {
      toast("刪除失敗", error.message, "error");
    } finally {
      setButtonLoading(els.confirmDelete, false);
    }
  }

  function downloadDocument(document) {
    const anchor = window.document.createElement("a");
    anchor.href = apiUrl(`/documents/${document.id}/download`);
    anchor.rel = "noopener";
    window.document.body.append(anchor);
    anchor.click();
    anchor.remove();
  }

  function showView(view) {
    const map = { library: $("#libraryView"), audit: $("#auditView"), api: $("#apiView") };
    Object.values(map).forEach(section => section.hidden = true);
    (map[view] || map.library).hidden = false;
    $$(".nav-item").forEach(item => item.classList.remove("active"));
    const active = $(`[data-view="${view}"]`) || $('[data-view="library"]');
    active?.classList.add("active");
    if (view === "api") {
      $("#apiBaseUrl").textContent = API;
      $("#healthUrl").textContent = apiUrl("/health");
    }
    (map[view] || map.library).scrollIntoView({ behavior: "smooth", block: "start" });
    setSidebar(false);
  }

  function setSidebar(open) {
    els.sidebar.classList.toggle("open", open);
    els.sidebarScrim.style.display = open ? "block" : "";
    documentBodyLock(open);
  }

  function debounce(fn, wait = 350) {
    let timer;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), wait);
    };
  }

  function bindEvents() {
    els.menuBtn.addEventListener("click", () => setSidebar(!els.sidebar.classList.contains("open")));
    els.sidebarScrim.addEventListener("click", () => setSidebar(false));
    $$("[data-view]").forEach(button => button.addEventListener("click", () => showView(button.dataset.view)));
    $$("[data-status-filter]").forEach(button => button.addEventListener("click", () => {
      state.status = button.dataset.statusFilter;
      els.statusFilter.value = state.status;
      state.page = 1;
      showView("library");
      loadDocuments();
    }));

    const search = debounce(() => {
      state.query = els.searchInput.value.trim();
      state.page = 1;
      loadDocuments();
    });
    els.searchInput.addEventListener("input", search);
    els.categoryFilter.addEventListener("change", () => { state.categoryId = els.categoryFilter.value; state.page = 1; loadDocuments(); });
    els.statusFilter.addEventListener("change", () => { state.status = els.statusFilter.value; state.page = 1; loadDocuments(); });
    els.sortSelect.addEventListener("change", () => { state.sort = els.sortSelect.value; state.page = 1; loadDocuments(); });
    $("#clearFiltersBtn").addEventListener("click", () => {
      state.query = ""; state.categoryId = ""; state.status = ""; state.sort = "newest"; state.page = 1;
      els.searchInput.value = ""; els.categoryFilter.value = ""; els.statusFilter.value = ""; els.sortSelect.value = "newest";
      loadDocuments();
    });
    $("#refreshBtn").addEventListener("click", () => Promise.all([checkHealth(), loadStats(), loadDocuments({ keepScroll: true })]));
    $("#retryBtn").addEventListener("click", () => Promise.all([checkHealth(), loadCategories(), loadStats(), loadDocuments({ keepScroll: true })]));

    [$("#openUploadBtn"), $("#emptyUploadBtn")].forEach(button => button.addEventListener("click", openUpload));
    els.uploadForm.addEventListener("submit", submitUpload);
    els.editForm.addEventListener("submit", submitEdit);
    els.confirmDelete.addEventListener("click", confirmDelete);

    els.fileInput.addEventListener("change", () => {
      const file = els.fileInput.files[0];
      els.dropTitle.textContent = file ? file.name : "選擇檔案或拖曳至此";
      if (file && !$("#uploadTitle").value) $("#uploadTitle").value = file.name.replace(/\.[^.]+$/, "");
    });
    ["dragenter", "dragover"].forEach(name => els.dropZone.addEventListener(name, event => { event.preventDefault(); els.dropZone.classList.add("dragover"); }));
    ["dragleave", "drop"].forEach(name => els.dropZone.addEventListener(name, event => { event.preventDefault(); els.dropZone.classList.remove("dragover"); }));
    els.dropZone.addEventListener("drop", event => {
      if (event.dataTransfer.files.length) {
        const transfer = new DataTransfer();
        transfer.items.add(event.dataTransfer.files[0]);
        els.fileInput.files = transfer.files;
        els.fileInput.dispatchEvent(new Event("change"));
      }
    });

    els.rows.addEventListener("click", event => {
      const button = event.target.closest("[data-action]");
      if (!button) return;
      const row = button.closest("[data-document-id]");
      const document = findDocument(row.dataset.documentId);
      if (!document) return;
      const action = button.dataset.action;
      if (action === "view") openDetails(document);
      if (action === "download") downloadDocument(document);
      if (action === "edit") openEdit(document);
      if (action === "delete") openDelete(document);
    });

    els.prev.addEventListener("click", () => { if (state.page > 1) { state.page -= 1; loadDocuments(); } });
    els.next.addEventListener("click", () => { if (state.page < state.pages) { state.page += 1; loadDocuments(); } });

    $$('[data-close-modal]').forEach(button => button.addEventListener("click", () => closeModal(button.closest(".modal-layer"))));
    $$(".modal-layer").forEach(layer => layer.addEventListener("mousedown", event => { if (event.target === layer) closeModal(layer); }));
    $("[data-close-drawer]").addEventListener("click", closeDrawer);
    els.drawerScrim.addEventListener("click", closeDrawer);
    $("#detailEditBtn").addEventListener("click", () => state.activeDocument && openEdit(state.activeDocument));
    $("#detailDownloadBtn").addEventListener("click", () => state.activeDocument && downloadDocument(state.activeDocument));

    document.addEventListener("keydown", event => {
      if (event.key !== "Escape") return;
      const modal = $$(".modal-layer.open").pop();
      if (modal) closeModal(modal);
      else if (els.detailDrawer.classList.contains("open")) closeDrawer();
      else if (els.sidebar.classList.contains("open")) setSidebar(false);
    });
  }

  async function init() {
    bindEvents();
    $("#apiBaseUrl").textContent = API;
    $("#healthUrl").textContent = apiUrl("/health");
    await checkHealth();
    try {
      await loadCategories();
      await Promise.all([loadStats(), loadDocuments({ keepScroll: true })]);
    } catch (error) {
      showError(error.message);
    }
  }

  init();
})();
