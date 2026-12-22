/* ============================================================================
   MediStock AI — Main Dashboard Controller
   Handles Overview, Medicines CRUD, Suppliers CRUD, Stock Ledger, Alerts & AI
   Reorder Insights, CSV Export, Profile Settings, and Health Diagnostics.
   ============================================================================ */

document.addEventListener("DOMContentLoaded", () => {
  const {
    getToken,
    clearSession,
    getStoredUser,
    setSession,
    escapeHtml,
    formatCurrency,
    formatDate,
    formatDateTime,
    showToast,
    apiRequest,
  } = window.MediStock;

  if (!getToken()) {
    window.location.href = "login.html";
    return;
  }

  const state = {
    activeView: "overview",
    user: getStoredUser(),
    categories: [
      "Antibiotics",
      "Analgesics",
      "Cardiovascular",
      "Diabetes",
      "Respiratory",
      "Vitamins & Supplements",
      "Gastrointestinal",
      "First Aid",
      "Vaccines",
      "Other",
    ],
    units: [
      "Tablets",
      "Capsules",
      "Bottles",
      "Vials",
      "Syrups",
      "Strips",
      "Boxes",
      "Inhalers",
      "Tubes",
      "Packs",
    ],
    medicines: [],
    allMedicines: [],
    suppliers: [],
    transactions: [],
    summary: null,
    confirmCallback: null,
  };

  const VIEW_META = {
    overview: ["Dashboard Overview", "Real-time pharmacy stock health & analytics"],
    medicines: ["Medicine Inventory", "Manage batches, pricing, stock levels & expiry dates"],
    suppliers: ["Suppliers & Distributors", "Keep pharmaceutical vendor contacts organized"],
    transactions: ["Stock In / Out Ledger", "Track every restock and dispensed movement"],
    alerts: ["Alerts & AI Insights", "Low-stock alerts, expiry watchlist & reorder plan"],
    settings: ["Profile & Settings", "Manage your account and inspect MongoDB status"],
  };

  // ==================== UI HELPERS ====================

  function badgeClassForStatus(status) {
    switch (status) {
      case "In Stock":
        return "badge-success";
      case "Low Stock":
        return "badge-warning";
      case "Expiring Soon":
        return "badge-orange";
      case "Out of Stock":
      case "Expired":
        return "badge-danger";
      default:
        return "badge-neutral";
    }
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("hidden");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  }

  function showFormError(id, msg) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  function clearFormError(id) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = "";
    el.classList.add("hidden");
  }

  function askConfirm(title, message, onConfirm, btnLabel = "Delete") {
    document.getElementById("confirmTitle").textContent = title;
    document.getElementById("confirmMessage").textContent = message;
    const actionBtn = document.getElementById("confirmActionBtn");
    actionBtn.textContent = btnLabel;
    state.confirmCallback = onConfirm;
    openModal("confirmModal");
  }

  function updateSidebarUser(user) {
    if (!user) return;
    state.user = user;
    const name = user.full_name || "Pharmacist";
    const initials = name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0].toUpperCase())
      .join("");

    document.getElementById("userAvatar").textContent = initials || "MS";
    document.getElementById("sidebarUserName").textContent = name;
    document.getElementById("sidebarPharmacy").textContent = user.pharmacy_name || "My Pharmacy";

    // Sync settings form
    document.getElementById("profName").value = user.full_name || "";
    document.getElementById("profRole").value = user.role || "Pharmacist";
    document.getElementById("profPharmacy").value = user.pharmacy_name || "";
    document.getElementById("profEmail").value = user.email || "";
    document.getElementById("profPhone").value = user.phone || "";
  }

  function populateSelectOptions() {
    const catFilter = document.getElementById("medCategoryFilter");
    const medCat = document.getElementById("medCategory");
    const medUnit = document.getElementById("medUnit");

    const currentFilter = catFilter.value || "all";
    catFilter.innerHTML =
      `<option value="all">All Categories</option>` +
      state.categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
    catFilter.value = currentFilter;

    medCat.innerHTML = state.categories
      .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
      .join("");

    medUnit.innerHTML = state.units
      .map((u) => `<option value="${escapeHtml(u)}">${escapeHtml(u)}</option>`)
      .join("");
  }

  function populateSupplierSelect() {
    const sel = document.getElementById("medSupplier");
    const prev = sel.value;
    sel.innerHTML =
      `<option value="">— No Supplier —</option>` +
      state.suppliers
        .map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.name)}</option>`)
        .join("");
    sel.value = prev;
  }

  function populateTxMedicineSelect(preselectId = "") {
    const sel = document.getElementById("txMedicine");
    if (!state.allMedicines.length) {
      sel.innerHTML = `<option value="">No medicines in inventory</option>`;
      document.getElementById("txStockHint").textContent = "Add a medicine first before recording stock movement.";
      return;
    }
    sel.innerHTML = state.allMedicines
      .map(
        (m) =>
          `<option value="${escapeHtml(m.id)}">${escapeHtml(m.name)} (${escapeHtml(m.batch_number)}) — ${m.quantity} ${escapeHtml(m.unit)}</option>`
      )
      .join("");
    if (preselectId) sel.value = preselectId;
    updateTxStockHint();
  }

  function updateTxStockHint() {
    const sel = document.getElementById("txMedicine");
    const med = state.allMedicines.find((m) => m.id === sel.value);
    const hint = document.getElementById("txStockHint");
    if (!med) {
      hint.textContent = "Select a medicine to view available stock.";
      return;
    }
    hint.textContent = `Current balance: ${med.quantity} ${med.unit} | Reorder level: ${med.reorder_level}`;
  }

  // ==================== NAVIGATION ====================

  function switchView(view) {
    if (!VIEW_META[view]) return;
    state.activeView = view;

    document.querySelectorAll(".dashboard-view").forEach((el) => {
      el.classList.toggle("hidden", el.id !== `view-${view}`);
    });
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === view);
    });

    const [title, subtitle] = VIEW_META[view];
    document.getElementById("pageTitle").textContent = title;
    document.getElementById("pageSubtitle").textContent = subtitle;

    // Close mobile sidebar
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebarBackdrop").classList.remove("show");

    if (view === "overview") loadSummary();
    if (view === "medicines") loadMedicines();
    if (view === "suppliers") loadSuppliers();
    if (view === "transactions") loadTransactions();
    if (view === "alerts") loadSummary();
    if (view === "settings") checkHealth();
  }

  // ==================== DATA LOADERS ====================

  async function refreshAll() {
    await Promise.all([loadSuppliers(), loadAllMedicines(), loadSummary()]);
    if (state.activeView === "medicines") await loadMedicines();
    if (state.activeView === "transactions") await loadTransactions();
  }

  async function loadProfile() {
    try {
      const data = await apiRequest("/auth/me");
      setSession(getToken(), data.user);
      updateSidebarUser(data.user);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadAllMedicines() {
    try {
      const data = await apiRequest("/medicines");
      state.allMedicines = data.medicines || [];
      if (data.categories) state.categories = data.categories;
      if (data.units) state.units = data.units;
      populateSelectOptions();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadSummary() {
    try {
      const data = await apiRequest("/dashboard/summary");
      state.summary = data;
      renderOverview(data);
      renderAlertsView(data);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadMedicines() {
    const search = document.getElementById("medSearchInput").value.trim();
    const category = document.getElementById("medCategoryFilter").value;
    const status = document.getElementById("medStatusFilter").value;
    const sort = document.getElementById("medSortSelect").value;

    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (category && category !== "all") params.set("category", category);
    if (status && status !== "all") params.set("status", status);
    if (sort) params.set("sort", sort);

    try {
      const data = await apiRequest(`/medicines?${params.toString()}`);
      state.medicines = data.medicines || [];
      renderMedicinesTable(state.medicines);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadSuppliers() {
    const search = document.getElementById("supplierSearchInput").value.trim();
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    try {
      const data = await apiRequest(`/suppliers${qs}`);
      state.suppliers = data.suppliers || [];
      populateSupplierSelect();
      renderSuppliersGrid(state.suppliers);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadTransactions() {
    const search = document.getElementById("txSearchInput").value.trim();
    const type = document.getElementById("txTypeFilter").value;
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (type && type !== "all") params.set("type", type);

    try {
      const data = await apiRequest(`/transactions?${params.toString()}`);
      state.transactions = data.transactions || [];
      renderTransactionsTable(state.transactions);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function checkHealth() {
    const badge = document.getElementById("healthBadge");
    const statusEl = document.getElementById("diagDbStatus");
    const dbNameEl = document.getElementById("diagDbName");

    try {
      const data = await apiRequest("/health", { skipAuth: true, skipAuthRedirect: true });
      badge.textContent = "Connected";
      badge.className = "badge badge-success";
      statusEl.textContent = "Online";
      dbNameEl.textContent = data.database?.name || "medistock_ai";
    } catch (err) {
      badge.textContent = "Disconnected";
      badge.className = "badge badge-danger";
      statusEl.textContent = "Offline";
      showToast(err.message, "warning");
    }
  }

  // ==================== RENDERERS ====================

  function renderInsightCards(items, limit = null) {
    const list = limit ? items.slice(0, limit) : items;
    if (!list.length) {
      return `
        <div class="empty-state" style="padding:26px 14px;">
          <div class="empty-icon">&#10003;</div>
          <h4>All stock looks healthy!</h4>
          <p>No urgent reorder or expiry recommendations right now.</p>
        </div>
      `;
    }

    return `<div class="insight-list">` + list.map((item) => `
      <div class="insight-card ${escapeHtml(item.urgency)}">
        <div class="insight-info">
          <h4>
            ${escapeHtml(item.medicine_name)}
            <span class="badge ${item.urgency === "critical" ? "badge-danger" : item.urgency === "high" ? "badge-warning" : "badge-info"}" style="margin-left:6px;">
              ${escapeHtml(item.urgency.toUpperCase())}
            </span>
          </h4>
          <p>${escapeHtml(item.reason)}</p>
          <div class="insight-tags">
            <span>Batch: <strong>${escapeHtml(item.batch_number)}</strong></span>
            <span>Stock: <strong>${item.current_quantity} ${escapeHtml(item.unit)}</strong></span>
            <span>Supplier: <strong>${escapeHtml(item.supplier_name)}</strong></span>
          </div>
        </div>
        <div class="insight-action">
          <strong class="tabular">Order +${item.recommended_order_qty} ${escapeHtml(item.unit)}</strong>
          <small style="display:block;color:var(--text-muted);margin-bottom:8px;">Est. ${formatCurrency(item.estimated_cost)}</small>
          <button class="btn btn-soft btn-sm" data-restock-id="${escapeHtml(item.medicine_id)}" data-restock-qty="${item.recommended_order_qty}">
            Quick Restock
          </button>
        </div>
      </div>
    `).join("") + `</div>`;
  }

  function renderOverview(data) {
    const k = data.kpis;
    document.getElementById("emptySampleBanner").classList.toggle("hidden", k.total_skus > 0);

    document.getElementById("kpiTotalSkus").textContent = k.total_skus;
    document.getElementById("kpiTotalUnits").textContent = `${k.total_units.toLocaleString("en-IN")} total units in stock`;
    document.getElementById("kpiTotalValue").textContent = formatCurrency(k.total_value);
    document.getElementById("kpiSuppliers").textContent = `${k.supplier_count} active supplier${k.supplier_count === 1 ? "" : "s"}`;
    document.getElementById("kpiLowStock").textContent = k.low_stock_count + k.out_of_stock_count;
    document.getElementById("kpiOutStock").textContent = `${k.out_of_stock_count} out of stock`;
    document.getElementById("kpiExpiring").textContent = k.expiring_soon_count + k.expired_count;
    document.getElementById("kpiRiskValue").textContent = `${formatCurrency(k.value_at_risk)} value at risk`;

    const badge = document.getElementById("alertsNavBadge");
    badge.textContent = k.alert_count;
    badge.classList.toggle("hidden", k.alert_count === 0);

    window.MediCharts.renderStockFlowChart(
      document.getElementById("stockFlowChart"),
      data.stock_flow
    );
    window.MediCharts.renderCategoryDonut(
      document.getElementById("categoryDonutChart"),
      data.category_breakdown
    );

    const overviewInsights = document.getElementById("overviewInsightsList");
    overviewInsights.innerHTML = renderInsightCards(data.insights || [], 3);
    bindQuickRestockButtons(overviewInsights);

    const recentWrap = document.getElementById("overviewRecentTx");
    const txs = data.recent_transactions || [];
    if (!txs.length) {
      recentWrap.innerHTML = `<div class="empty-state" style="padding:30px 14px;"><p>No transactions recorded yet.</p></div>`;
    } else {
      recentWrap.innerHTML = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Medicine</th>
              <th>Type</th>
              <th>Qty</th>
              <th>Date</th>
            </tr>
          </thead>
          <tbody>
            ${txs.map((t) => `
              <tr>
                <td>
                  <span class="cell-primary">${escapeHtml(t.medicine_name)}</span>
                  <span class="cell-sub">${escapeHtml(t.reason)}</span>
                </td>
                <td>
                  <span class="badge ${t.type === "in" ? "badge-success" : "badge-info"}">
                    ${t.type === "in" ? "Stock In" : "Stock Out"}
                  </span>
                </td>
                <td class="qty-pill" style="color:${t.type === "in" ? "var(--success)" : "var(--accent)"};">
                  ${t.type === "in" ? "+" : "−"}${t.quantity}
                </td>
                <td style="white-space:nowrap;font-size:0.8rem;color:var(--text-muted);">${escapeHtml(formatDateTime(t.created_at))}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
    }
  }

  function renderAlertsView(data) {
    const insights = data.insights || [];
    document.getElementById("insightsCountBadge").textContent = `${insights.length} recommendation${insights.length === 1 ? "" : "s"}`;

    const fullInsights = document.getElementById("fullInsightsList");
    fullInsights.innerHTML = renderInsightCards(insights);
    bindQuickRestockButtons(fullInsights);

    const lowItems = data.alerts?.low_stock || [];
    document.getElementById("lowAlertsBadge").textContent = lowItems.length;
    document.getElementById("lowStockTableWrap").innerHTML = !lowItems.length
      ? `<div class="empty-state" style="padding:28px;"><p>No low-stock or out-of-stock medicines.</p></div>`
      : `
        <table class="data-table">
          <thead><tr><th>Medicine</th><th>Stock</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${lowItems.map((m) => `
              <tr>
                <td>
                  <span class="cell-primary">${escapeHtml(m.name)}</span>
                  <span class="cell-sub">Reorder at ${m.reorder_level} ${escapeHtml(m.unit)}</span>
                </td>
                <td class="qty-pill">${m.quantity} ${escapeHtml(m.unit)}</td>
                <td><span class="badge ${badgeClassForStatus(m.status)}">${escapeHtml(m.status)}</span></td>
                <td><button class="btn btn-soft btn-sm" data-restock-id="${escapeHtml(m.id)}" data-restock-qty="${Math.max(m.reorder_level * 2 - m.quantity, 10)}">Restock</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
    bindQuickRestockButtons(document.getElementById("lowStockTableWrap"));

    const expiryItems = [...(data.alerts?.expired || []), ...(data.alerts?.expiring_soon || [])];
    document.getElementById("expiryAlertsBadge").textContent = expiryItems.length;
    document.getElementById("expiryTableWrap").innerHTML = !expiryItems.length
      ? `<div class="empty-state" style="padding:28px;"><p>No medicines expired or expiring within 30 days.</p></div>`
      : `
        <table class="data-table">
          <thead><tr><th>Medicine</th><th>Expiry</th><th>Value</th><th>Status</th></tr></thead>
          <tbody>
            ${expiryItems.map((m) => `
              <tr>
                <td>
                  <span class="cell-primary">${escapeHtml(m.name)}</span>
                  <span class="cell-sub">Batch ${escapeHtml(m.batch_number)} &middot; ${m.quantity} ${escapeHtml(m.unit)}</span>
                </td>
                <td style="white-space:nowrap;">
                  ${escapeHtml(formatDate(m.expiry_date))}
                  <span class="cell-sub">${m.days_to_expiry < 0 ? `${Math.abs(m.days_to_expiry)}d ago` : `in ${m.days_to_expiry}d`}</span>
                </td>
                <td class="tabular">${formatCurrency(m.total_value)}</td>
                <td><span class="badge ${m.is_expired ? "badge-danger" : "badge-orange"}">${m.is_expired ? "Expired" : "Expiring"}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
  }

  function renderMedicinesTable(items) {
    document.getElementById("medCountLabel").textContent = `${items.length} item${items.length === 1 ? "" : "s"} listed`;
    const wrap = document.getElementById("medicinesTableWrap");

    if (!items.length) {
      wrap.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M10.5 20.5L3.5 13.5a4.95 4.95 0 1 1 7-7l7 7a4.95 4.95 0 0 1-7 7z"/><path d="M8.5 8.5l7 7"/>
            </svg>
          </div>
          <h4>No medicines found</h4>
          <p>Try clearing your filters or add your first medicine to start tracking inventory.</p>
          <button class="btn btn-primary btn-sm" id="emptyAddMedBtn">+ Add Medicine</button>
        </div>
      `;
      document.getElementById("emptyAddMedBtn")?.addEventListener("click", () => openMedicineModal());
      return;
    }

    wrap.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Medicine</th>
            <th>Category</th>
            <th>Batch &amp; Rack</th>
            <th>Stock</th>
            <th>Unit Price</th>
            <th>Expiry</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          ${items.map((m) => `
            <tr>
              <td>
                <span class="cell-primary">${escapeHtml(m.name)}</span>
                <span class="cell-sub">${escapeHtml(m.generic_name || m.manufacturer || "—")}</span>
              </td>
              <td>${escapeHtml(m.category)}</td>
              <td>
                <span class="cell-primary">${escapeHtml(m.batch_number)}</span>
                <span class="cell-sub">${m.rack_location ? "Rack " + escapeHtml(m.rack_location) : escapeHtml(m.supplier_name || "—")}</span>
              </td>
              <td>
                <span class="qty-pill">${m.quantity} ${escapeHtml(m.unit)}</span>
                <span class="cell-sub">Min: ${m.reorder_level}</span>
              </td>
              <td class="tabular">${formatCurrency(m.unit_price)}</td>
              <td style="white-space:nowrap;">
                ${escapeHtml(formatDate(m.expiry_date))}
                <span class="cell-sub">${m.days_to_expiry < 0 ? `Expired ${Math.abs(m.days_to_expiry)}d ago` : `${m.days_to_expiry}d left`}</span>
              </td>
              <td><span class="badge ${badgeClassForStatus(m.status)}">${escapeHtml(m.status)}</span></td>
              <td>
                <div class="actions-cell">
                  <button class="icon-btn" title="Quick Stock In/Out" data-tx-med="${escapeHtml(m.id)}">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/>
                    </svg>
                  </button>
                  <button class="icon-btn" title="Edit" data-edit-med="${escapeHtml(m.id)}">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                    </svg>
                  </button>
                  <button class="icon-btn danger" title="Delete" data-del-med="${escapeHtml(m.id)}" data-del-name="${escapeHtml(m.name)}">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
                      <path d="M10 11v6M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>
                    </svg>
                  </button>
                </div>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;

    wrap.querySelectorAll("[data-tx-med]").forEach((btn) => {
      btn.addEventListener("click", () => openTxModal(btn.dataset.txMed, "in"));
    });
    wrap.querySelectorAll("[data-edit-med]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const med = state.medicines.find((x) => x.id === btn.dataset.editMed);
        if (med) openMedicineModal(med);
      });
    });
    wrap.querySelectorAll("[data-del-med]").forEach((btn) => {
      btn.addEventListener("click", () => {
        askConfirm(
          "Delete Medicine",
          `Are you sure you want to permanently remove "${btn.dataset.delName}" from your inventory?`,
          async () => {
            await apiRequest(`/medicines/${btn.dataset.delMed}`, { method: "DELETE" });
            showToast("Medicine deleted.", "success");
            await refreshAll();
          }
        );
      });
    });
  }

  function renderSuppliersGrid(items) {
    document.getElementById("supplierCountLabel").textContent = `${items.length} supplier${items.length === 1 ? "" : "s"} saved`;
    const wrap = document.getElementById("suppliersGridWrap");

    if (!items.length) {
      wrap.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>
            </svg>
          </div>
          <h4>No suppliers added yet</h4>
          <p>Add your pharmaceutical distributors to track contact info and lead times.</p>
          <button class="btn btn-primary btn-sm" id="emptyAddSupBtn">+ Add Supplier</button>
        </div>
      `;
      document.getElementById("emptyAddSupBtn")?.addEventListener("click", () => openSupplierModal());
      return;
    }

    wrap.innerHTML = `<div class="suppliers-grid">` + items.map((s) => `
      <article class="supplier-card">
        <div class="supplier-card-top">
          <div>
            <h4>${escapeHtml(s.name)}</h4>
            <span class="cell-sub">${escapeHtml(s.contact_person || "Primary Contact")}</span>
          </div>
          <span class="badge badge-info">${s.medicine_count} SKU${s.medicine_count === 1 ? "" : "s"}</span>
        </div>
        <div class="supplier-meta">
          <span>&#9742; ${escapeHtml(s.phone)}</span>
          ${s.email ? `<span>&#9993; ${escapeHtml(s.email)}</span>` : ""}
          <span>&#128666; Lead time: <strong>${s.lead_time_days} day(s)</strong></span>
          ${s.address ? `<span style="color:var(--text-muted);">${escapeHtml(s.address)}</span>` : ""}
        </div>
        <div class="actions-cell" style="margin-top:auto;padding-top:10px;border-top:1px solid #f1f5f9;">
          <button class="btn btn-secondary btn-sm" data-edit-sup="${escapeHtml(s.id)}">Edit</button>
          <button class="btn btn-ghost btn-sm" style="color:var(--danger);" data-del-sup="${escapeHtml(s.id)}" data-del-name="${escapeHtml(s.name)}">Delete</button>
        </div>
      </article>
    `).join("") + `</div>`;

    wrap.querySelectorAll("[data-edit-sup]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sup = state.suppliers.find((x) => x.id === btn.dataset.editSup);
        if (sup) openSupplierModal(sup);
      });
    });
    wrap.querySelectorAll("[data-del-sup]").forEach((btn) => {
      btn.addEventListener("click", () => {
        askConfirm(
          "Delete Supplier",
          `Remove "${btn.dataset.delName}"? Linked medicines will remain in inventory with no supplier assigned.`,
          async () => {
            await apiRequest(`/suppliers/${btn.dataset.delSup}`, { method: "DELETE" });
            showToast("Supplier deleted.", "success");
            await refreshAll();
          }
        );
      });
    });
  }

  function renderTransactionsTable(items) {
    document.getElementById("txCountLabel").textContent = `${items.length} movement${items.length === 1 ? "" : "s"} recorded`;
    const wrap = document.getElementById("transactionsTableWrap");

    if (!items.length) {
      wrap.innerHTML = `
        <div class="empty-state">
          <h4>No stock transactions found</h4>
          <p>Record restocks and dispensed quantities to maintain a complete audit ledger.</p>
          <button class="btn btn-primary btn-sm" id="emptyTxBtn">+ Record Transaction</button>
        </div>
      `;
      document.getElementById("emptyTxBtn")?.addEventListener("click", () => openTxModal());
      return;
    }

    wrap.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Date &amp; Time</th>
            <th>Medicine</th>
            <th>Type</th>
            <th>Quantity</th>
            <th>Amount</th>
            <th>Balance After</th>
            <th>Reason &amp; Ref</th>
          </tr>
        </thead>
        <tbody>
          ${items.map((t) => `
            <tr>
              <td style="white-space:nowrap;font-size:0.83rem;">${escapeHtml(formatDateTime(t.created_at))}</td>
              <td>
                <span class="cell-primary">${escapeHtml(t.medicine_name)}</span>
                <span class="cell-sub">Batch ${escapeHtml(t.batch_number)}</span>
              </td>
              <td>
                <span class="badge ${t.type === "in" ? "badge-success" : "badge-info"}">
                  ${t.type === "in" ? "Stock In" : "Stock Out"}
                </span>
              </td>
              <td class="qty-pill" style="color:${t.type === "in" ? "var(--success)" : "var(--accent)"};">
                ${t.type === "in" ? "+" : "−"}${t.quantity}
              </td>
              <td class="tabular">${formatCurrency(t.total_amount)}</td>
              <td class="tabular">${t.balance_after}</td>
              <td>
                <span class="cell-primary" style="font-weight:600;">${escapeHtml(t.reason)}</span>
                <span class="cell-sub">${escapeHtml(t.reference)}</span>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  function bindQuickRestockButtons(container) {
    container.querySelectorAll("[data-restock-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openTxModal(btn.dataset.restockId, "in", btn.dataset.restockQty);
      });
    });
  }

  // ==================== MODALS ====================

  function openMedicineModal(med = null) {
    clearFormError("medFormError");
    populateSelectOptions();
    populateSupplierSelect();

    document.getElementById("medModalTitle").textContent = med ? "Edit Medicine" : "Add Medicine";
    document.getElementById("saveMedBtn").textContent = med ? "Update Medicine" : "Save Medicine";

    document.getElementById("medId").value = med ? med.id : "";
    document.getElementById("medName").value = med ? med.name : "";
    document.getElementById("medGeneric").value = med ? med.generic_name : "";
    document.getElementById("medCategory").value = med ? med.category : state.categories[0];
    document.getElementById("medManufacturer").value = med ? med.manufacturer : "";
    document.getElementById("medBatch").value = med ? med.batch_number : "";
    document.getElementById("medExpiry").value = med ? med.expiry_date : "";
    document.getElementById("medQuantity").value = med ? med.quantity : 0;
    document.getElementById("medUnit").value = med ? med.unit : "Strips";
    document.getElementById("medPrice").value = med ? med.unit_price : "";
    document.getElementById("medReorder").value = med ? med.reorder_level : 20;
    document.getElementById("medSupplier").value = med ? med.supplier_id : "";
    document.getElementById("medRack").value = med ? med.rack_location : "";
    document.getElementById("medNotes").value = med ? med.notes : "";

    openModal("medicineModal");
  }

  function openSupplierModal(sup = null) {
    clearFormError("supFormError");
    document.getElementById("supModalTitle").textContent = sup ? "Edit Supplier" : "Add Supplier";
    document.getElementById("saveSupBtn").textContent = sup ? "Update Supplier" : "Save Supplier";

    document.getElementById("supId").value = sup ? sup.id : "";
    document.getElementById("supName").value = sup ? sup.name : "";
    document.getElementById("supContact").value = sup ? sup.contact_person : "";
    document.getElementById("supPhone").value = sup ? sup.phone : "";
    document.getElementById("supEmail").value = sup ? sup.email : "";
    document.getElementById("supLead").value = sup ? sup.lead_time_days : 3;
    document.getElementById("supAddress").value = sup ? sup.address : "";
    document.getElementById("supNotes").value = sup ? sup.notes : "";

    openModal("supplierModal");
  }

  function openTxModal(medId = "", defaultType = "in", defaultQty = "") {
    clearFormError("txFormError");
    populateTxMedicineSelect(medId);
    document.getElementById("txType").value = defaultType;
    document.getElementById("txQuantity").value = defaultQty || "";
    document.getElementById("txReason").value = defaultType === "in" ? "Supplier Restock" : "Patient Dispensed";
    document.getElementById("txReference").value = "";
    openModal("txModal");
  }

  // ==================== CSV EXPORT ====================

  function exportMedicinesCsv() {
    if (!state.medicines.length) {
      showToast("No medicines to export.", "warning");
      return;
    }
    const headers = [
      "Name",
      "Generic Name",
      "Category",
      "Manufacturer",
      "Batch Number",
      "Quantity",
      "Unit",
      "Unit Price",
      "Total Value",
      "Reorder Level",
      "Expiry Date",
      "Status",
      "Supplier",
      "Rack Location",
    ];
    const csvCell = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;
    const rows = state.medicines.map((m) =>
      [
        m.name,
        m.generic_name,
        m.category,
        m.manufacturer,
        m.batch_number,
        m.quantity,
        m.unit,
        m.unit_price,
        m.total_value,
        m.reorder_level,
        m.expiry_date,
        m.status,
        m.supplier_name,
        m.rack_location,
      ]
        .map(csvCell)
        .join(",")
    );

    const blob = new Blob([[headers.map(csvCell).join(","), ...rows].join("\n")], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `medistock-inventory-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    showToast("Inventory exported to CSV.", "success");
  }

  // ==================== EVENT BINDINGS ====================

  // Sidebar navigation
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  document.querySelectorAll("[data-goto]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.goto));
  });

  // Mobile sidebar drawer
  document.getElementById("mobileMenuBtn").addEventListener("click", () => {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebarBackdrop").classList.add("show");
  });
  document.getElementById("sidebarClose").addEventListener("click", () => {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebarBackdrop").classList.remove("show");
  });
  document.getElementById("sidebarBackdrop").addEventListener("click", () => {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebarBackdrop").classList.remove("show");
  });

  // Logout
  document.getElementById("logoutBtn").addEventListener("click", () => {
    clearSession();
    window.location.href = "login.html";
  });

  // Quick header buttons
  document.getElementById("quickAddMedBtn").addEventListener("click", () => openMedicineModal());
  document.getElementById("addMedBtn").addEventListener("click", () => openMedicineModal());
  document.getElementById("quickTxBtn").addEventListener("click", () => openTxModal());
  document.getElementById("newTxBtn").addEventListener("click", () => openTxModal());
  document.getElementById("addSupplierBtn").addEventListener("click", () => openSupplierModal());
  document.getElementById("exportCsvBtn").addEventListener("click", exportMedicinesCsv);
  document.getElementById("checkHealthBtn").addEventListener("click", checkHealth);

  // Sample data loader
  document.getElementById("loadSampleBtn").addEventListener("click", async () => {
    const btn = document.getElementById("loadSampleBtn");
    btn.disabled = true;
    btn.textContent = "Loading...";
    try {
      const res = await apiRequest("/dashboard/load-sample", { method: "POST" });
      showToast(res.message, "success");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Load Sample Data";
    }
  });

  // Close modals
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });
  document.querySelectorAll(".modal-overlay").forEach((overlay) => {
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) overlay.classList.add("hidden");
    });
  });

  // Confirm delete modal button
  document.getElementById("confirmActionBtn").addEventListener("click", async () => {
    if (!state.confirmCallback) return;
    const btn = document.getElementById("confirmActionBtn");
    btn.disabled = true;
    try {
      await state.confirmCallback();
      closeModal("confirmModal");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      state.confirmCallback = null;
    }
  });

  // Medicine Form Submit
  document.getElementById("medicineForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormError("medFormError");

    const id = document.getElementById("medId").value;
    const payload = {
      name: document.getElementById("medName").value.trim(),
      generic_name: document.getElementById("medGeneric").value.trim(),
      category: document.getElementById("medCategory").value,
      manufacturer: document.getElementById("medManufacturer").value.trim(),
      batch_number: document.getElementById("medBatch").value.trim(),
      expiry_date: document.getElementById("medExpiry").value,
      quantity: document.getElementById("medQuantity").value,
      unit: document.getElementById("medUnit").value,
      unit_price: document.getElementById("medPrice").value,
      reorder_level: document.getElementById("medReorder").value,
      supplier_id: document.getElementById("medSupplier").value,
      rack_location: document.getElementById("medRack").value.trim(),
      notes: document.getElementById("medNotes").value.trim(),
    };

    const btn = document.getElementById("saveMedBtn");
    btn.disabled = true;
    try {
      const res = await apiRequest(id ? `/medicines/${id}` : "/medicines", {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      showToast(res.message, "success");
      closeModal("medicineModal");
      await refreshAll();
    } catch (err) {
      showFormError("medFormError", err.message);
    } finally {
      btn.disabled = false;
    }
  });

  // Supplier Form Submit
  document.getElementById("supplierForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormError("supFormError");

    const id = document.getElementById("supId").value;
    const payload = {
      name: document.getElementById("supName").value.trim(),
      contact_person: document.getElementById("supContact").value.trim(),
      phone: document.getElementById("supPhone").value.trim(),
      email: document.getElementById("supEmail").value.trim(),
      lead_time_days: document.getElementById("supLead").value,
      address: document.getElementById("supAddress").value.trim(),
      notes: document.getElementById("supNotes").value.trim(),
    };

    const btn = document.getElementById("saveSupBtn");
    btn.disabled = true;
    try {
      const res = await apiRequest(id ? `/suppliers/${id}` : "/suppliers", {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      showToast(res.message, "success");
      closeModal("supplierModal");
      await refreshAll();
    } catch (err) {
      showFormError("supFormError", err.message);
    } finally {
      btn.disabled = false;
    }
  });

  // Transaction Form Submit
  document.getElementById("txMedicine").addEventListener("change", updateTxStockHint);
  document.getElementById("txType").addEventListener("change", (e) => {
    document.getElementById("txReason").value =
      e.target.value === "in" ? "Supplier Restock" : "Patient Dispensed";
  });

  document.getElementById("txForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormError("txFormError");

    const payload = {
      medicine_id: document.getElementById("txMedicine").value,
      type: document.getElementById("txType").value,
      quantity: document.getElementById("txQuantity").value,
      reason: document.getElementById("txReason").value.trim(),
      reference: document.getElementById("txReference").value.trim(),
    };

    const btn = document.getElementById("saveTxBtn");
    btn.disabled = true;
    try {
      const res = await apiRequest("/transactions", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast(res.message, "success");
      closeModal("txModal");
      await refreshAll();
    } catch (err) {
      showFormError("txFormError", err.message);
    } finally {
      btn.disabled = false;
    }
  });

  // Profile Form Submit
  document.getElementById("profileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("saveProfileBtn");
    btn.disabled = true;
    try {
      const res = await apiRequest("/auth/me", {
        method: "PUT",
        body: JSON.stringify({
          full_name: document.getElementById("profName").value.trim(),
          role: document.getElementById("profRole").value.trim(),
          pharmacy_name: document.getElementById("profPharmacy").value.trim(),
          phone: document.getElementById("profPhone").value.trim(),
        }),
      });
      setSession(getToken(), res.user);
      updateSidebarUser(res.user);
      showToast(res.message, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Debounced search & filter bindings
  let medTimer;
  document.getElementById("medSearchInput").addEventListener("input", () => {
    clearTimeout(medTimer);
    medTimer = setTimeout(loadMedicines, 220);
  });
  document.getElementById("medCategoryFilter").addEventListener("change", loadMedicines);
  document.getElementById("medStatusFilter").addEventListener("change", loadMedicines);
  document.getElementById("medSortSelect").addEventListener("change", loadMedicines);

  let supTimer;
  document.getElementById("supplierSearchInput").addEventListener("input", () => {
    clearTimeout(supTimer);
    supTimer = setTimeout(loadSuppliers, 220);
  });

  let txTimer;
  document.getElementById("txSearchInput").addEventListener("input", () => {
    clearTimeout(txTimer);
    txTimer = setTimeout(loadTransactions, 220);
  });
  document.getElementById("txTypeFilter").addEventListener("change", loadTransactions);

  // ==================== INITIALIZE ====================
  if (state.user) updateSidebarUser(state.user);
  populateSelectOptions();
  loadProfile();
  refreshAll();
});
