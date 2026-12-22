/* ============================================================================
   MediStock AI — Zero-Dependency Crisp SVG Charts
   Works completely offline without external charting CDNs!
   ============================================================================ */

window.MediCharts = (function () {
  const { escapeHtml, formatCurrency } = window.MediStock;

  const PALETTE = [
    "#0d9488",
    "#0284c7",
    "#10b981",
    "#f59e0b",
    "#6366f1",
    "#ec4899",
    "#14b8a6",
    "#f97316",
    "#64748b",
  ];

  function renderStockFlowChart(container, flow) {
    if (!container) return;
    if (!Array.isArray(flow) || flow.length === 0) {
      container.innerHTML = `<div class="empty-state"><p>No stock movement recorded in the last 7 days.</p></div>`;
      return;
    }

    const maxVal = Math.max(
      10,
      ...flow.map((d) => Math.max(d.stock_in || 0, d.stock_out || 0))
    );

    const width = 560;
    const height = 230;
    const padLeft = 38;
    const padRight = 12;
    const padTop = 18;
    const padBottom = 34;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;
    const groupW = plotW / flow.length;
    const barW = Math.min(20, groupW * 0.28);

    const gridLines = [0, 0.25, 0.5, 0.75, 1]
      .map((ratio) => {
        const y = padTop + plotH - ratio * plotH;
        const label = Math.round(maxVal * ratio);
        return `
          <line x1="${padLeft}" y1="${y}" x2="${width - padRight}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3 3" />
          <text x="${padLeft - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#64748b">${label}</text>
        `;
      })
      .join("");

    const bars = flow
      .map((item, idx) => {
        const cx = padLeft + idx * groupW + groupW / 2;
        const inH = ((item.stock_in || 0) / maxVal) * plotH;
        const outH = ((item.stock_out || 0) / maxVal) * plotH;
        const dObj = new Date(item.date + "T00:00:00");
        const dayLabel = Number.isNaN(dObj.getTime())
          ? item.date.slice(5)
          : dObj.toLocaleDateString("en-IN", { day: "numeric", month: "short" });

        return `
          <g>
            <rect x="${cx - barW - 2}" y="${padTop + plotH - inH}" width="${barW}" height="${Math.max(inH, 1)}" rx="4" fill="#0d9488">
              <title>${escapeHtml(dayLabel)} — Stock In: ${item.stock_in}</title>
            </rect>
            <rect x="${cx + 2}" y="${padTop + plotH - outH}" width="${barW}" height="${Math.max(outH, 1)}" rx="4" fill="#0284c7">
              <title>${escapeHtml(dayLabel)} — Stock Out: ${item.stock_out}</title>
            </rect>
            <text x="${cx}" y="${height - 12}" text-anchor="middle" font-size="11" fill="#475569">${escapeHtml(dayLabel)}</text>
          </g>
        `;
      })
      .join("");

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" style="width:100%;height:auto;max-height:250px;" role="img" aria-label="7-day stock flow bar chart">
        ${gridLines}
        ${bars}
      </svg>
    `;
  }

  function renderCategoryDonut(container, categories) {
    if (!container) return;
    if (!Array.isArray(categories) || categories.length === 0) {
      container.innerHTML = `<div class="empty-state"><p>Add medicines to view category distribution.</p></div>`;
      return;
    }

    const total = categories.reduce((sum, c) => sum + Number(c.value || 0), 0);
    if (total <= 0) {
      container.innerHTML = `<div class="empty-state"><p>No valued stock available yet.</p></div>`;
      return;
    }

    const radius = 64;
    const circumference = 2 * Math.PI * radius;
    let offset = 0;

    const slices = categories
      .slice(0, 8)
      .map((cat, idx) => {
        const val = Number(cat.value || 0);
        const fraction = val / total;
        const dash = fraction * circumference;
        const color = PALETTE[idx % PALETTE.length];
        const seg = `
          <circle
            cx="90" cy="90" r="${radius}"
            fill="transparent"
            stroke="${color}"
            stroke-width="24"
            stroke-dasharray="${dash} ${circumference}"
            stroke-dashoffset="${-offset}"
            transform="rotate(-90 90 90)">
            <title>${escapeHtml(cat.category)}: ${formatCurrency(val)} (${Math.round(fraction * 100)}%)</title>
          </circle>
        `;
        offset += dash;
        return seg;
      })
      .join("");

    const legend = categories
      .slice(0, 6)
      .map((cat, idx) => {
        const color = PALETTE[idx % PALETTE.length];
        const pct = Math.round((Number(cat.value || 0) / total) * 100);
        return `
          <div class="legend-item">
            <span class="legend-left">
              <i class="legend-dot" style="background:${color};"></i>
              <span>${escapeHtml(cat.category)}</span>
            </span>
            <strong class="tabular">${pct}%</strong>
          </div>
        `;
      })
      .join("");

    container.innerHTML = `
      <div class="donut-wrap">
        <svg viewBox="0 0 180 180" width="180" height="180" role="img" aria-label="Inventory value by category donut chart">
          <circle cx="90" cy="90" r="${radius}" fill="transparent" stroke="#f1f5f9" stroke-width="24"/>
          ${slices}
          <text x="90" y="86" text-anchor="middle" font-size="11" fill="#64748b" font-weight="600">Total Value</text>
          <text x="90" y="106" text-anchor="middle" font-size="15" fill="#0f172a" font-weight="800">${escapeHtml(formatCurrency(total))}</text>
        </svg>
        <div class="donut-legend">${legend}</div>
      </div>
    `;
  }

  return {
    renderStockFlowChart,
    renderCategoryDonut,
  };
})();
