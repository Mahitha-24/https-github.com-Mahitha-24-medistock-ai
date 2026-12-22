/* ============================================================================
   MediStock AI — Shared API Client, Auth Helpers, Toasts & Formatting
   ============================================================================ */

window.MediStock = (function () {
  const cfg = window.MEDISTOCK_CONFIG;

  function getToken() {
    return localStorage.getItem(cfg.TOKEN_KEY) || "";
  }

  function setSession(token, user) {
    localStorage.setItem(cfg.TOKEN_KEY, token);
    localStorage.setItem(cfg.USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    localStorage.removeItem(cfg.TOKEN_KEY);
    localStorage.removeItem(cfg.USER_KEY);
  }

  function getStoredUser() {
    try {
      return JSON.parse(localStorage.getItem(cfg.USER_KEY) || "null");
    } catch {
      return null;
    }
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatCurrency(amount) {
    const num = Number(amount || 0);
    return (
      cfg.CURRENCY_SYMBOL +
      num.toLocaleString("en-IN", {
        minimumFractionDigits: num % 1 === 0 ? 0 : 2,
        maximumFractionDigits: 2,
      })
    );
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr.length === 10 ? isoStr + "T00:00:00" : isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }

  function formatDateTime(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;

    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.setAttribute("role", "status");
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(8px)";
      toast.style.transition = "all 180ms ease";
      setTimeout(() => toast.remove(), 200);
    }, 3600);
  }

  async function apiRequest(endpoint, options = {}) {
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };

    const token = getToken();
    if (token && !options.skipAuth) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(`${cfg.API_BASE}${endpoint}`, {
        ...options,
        headers,
      });
    } catch {
      const err = new Error(
        "Cannot reach the Flask backend. Make sure `python backend/app.py` is running on port 5000."
      );
      err.status = 0;
      throw err;
    }

    const data = await response.json().catch(() => ({}));

    if (response.status === 401 && !options.skipAuthRedirect) {
      clearSession();
      window.location.href = "login.html?reason=expired";
      throw new Error(data.error || "Session expired. Please sign in again.");
    }

    if (!response.ok) {
      const err = new Error(data.error || `Request failed (${response.status})`);
      err.status = response.status;
      err.data = data;
      throw err;
    }

    return data;
  }

  return {
    getToken,
    setSession,
    clearSession,
    getStoredUser,
    escapeHtml,
    formatCurrency,
    formatDate,
    formatDateTime,
    showToast,
    apiRequest,
  };
})();
