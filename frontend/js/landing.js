/* ============================================================================
   MediStock AI — Landing Page Script
   ============================================================================ */

document.addEventListener("DOMContentLoaded", () => {
  const menuToggle = document.getElementById("menuToggle");
  const mainNav = document.getElementById("mainNav");

  if (menuToggle && mainNav) {
    menuToggle.addEventListener("click", () => {
      const isOpen = mainNav.classList.toggle("open");
      menuToggle.setAttribute("aria-expanded", String(isOpen));
    });

    mainNav.querySelectorAll(".nav-links a").forEach((link) => {
      link.addEventListener("click", () => {
        mainNav.classList.remove("open");
        menuToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  // If already logged in, swap header buttons to open Dashboard directly
  const token = localStorage.getItem(window.MEDISTOCK_CONFIG.TOKEN_KEY);
  const navActions = document.getElementById("navActions");
  const heroPrimaryCta = document.getElementById("heroPrimaryCta");

  if (token && navActions) {
    navActions.innerHTML = `<a href="dashboard.html" class="btn btn-primary">Open Dashboard</a>`;
    if (heroPrimaryCta) {
      heroPrimaryCta.href = "dashboard.html";
      heroPrimaryCta.textContent = "Go to Dashboard →";
    }
  }
});
