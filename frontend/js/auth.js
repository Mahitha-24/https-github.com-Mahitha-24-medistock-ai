/* ============================================================================
   MediStock AI — Login & Registration Controller
   ============================================================================ */

document.addEventListener("DOMContentLoaded", () => {
  const { apiRequest, setSession, getToken, showToast } = window.MediStock;

  // Redirect already authenticated users
  if (getToken()) {
    window.location.href = "dashboard.html";
    return;
  }

  const tabLogin = document.getElementById("tabLogin");
  const tabRegister = document.getElementById("tabRegister");
  const loginForm = document.getElementById("loginForm");
  const registerForm = document.getElementById("registerForm");
  const authTitle = document.getElementById("authTitle");
  const authSubtitle = document.getElementById("authSubtitle");
  const authAlert = document.getElementById("authAlert");

  function showError(msg) {
    authAlert.textContent = msg;
    authAlert.className = "form-alert error";
    authAlert.classList.remove("hidden");
  }

  function clearAlert() {
    authAlert.classList.add("hidden");
    authAlert.textContent = "";
  }

  function switchTab(mode) {
    clearAlert();
    const isRegister = mode === "register";

    tabLogin.classList.toggle("active", !isRegister);
    tabRegister.classList.toggle("active", isRegister);
    tabLogin.setAttribute("aria-selected", String(!isRegister));
    tabRegister.setAttribute("aria-selected", String(isRegister));

    loginForm.classList.toggle("hidden", isRegister);
    registerForm.classList.toggle("hidden", !isRegister);

    authTitle.textContent = isRegister ? "Create your workspace" : "Welcome back";
    authSubtitle.textContent = isRegister
      ? "Set up your pharmacy account in seconds."
      : "Sign in to access your pharmacy dashboard.";
  }

  tabLogin.addEventListener("click", () => switchTab("login"));
  tabRegister.addEventListener("click", () => switchTab("register"));

  // Check URL parameters (?tab=register or ?reason=expired)
  const params = new URLSearchParams(window.location.search);
  if (params.get("tab") === "register") {
    switchTab("register");
  }
  if (params.get("reason") === "expired") {
    showError("Your session expired. Please sign in again.");
  }

  // Password visibility toggles
  document.querySelectorAll(".password-toggle").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.target);
      if (!target) return;
      target.type = target.type === "password" ? "text" : "password";
    });
  });

  // Handle Login
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearAlert();

    const email = document.getElementById("loginEmail").value.trim();
    const password = document.getElementById("loginPassword").value;
    const submitBtn = document.getElementById("loginSubmitBtn");

    if (!email || !password) {
      showError("Please enter both your email address and password.");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in...";

    try {
      const data = await apiRequest("/auth/login", {
        method: "POST",
        skipAuth: true,
        skipAuthRedirect: true,
        body: JSON.stringify({ email, password }),
      });
      setSession(data.token, data.user);
      showToast("Welcome back! Redirecting...", "success");
      window.location.href = "dashboard.html";
    } catch (err) {
      showError(err.message);
      submitBtn.disabled = false;
      submitBtn.textContent = "Sign In";
    }
  });

  // Handle Register
  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearAlert();

    const full_name = document.getElementById("regName").value.trim();
    const pharmacy_name = document.getElementById("regPharmacy").value.trim();
    const email = document.getElementById("regEmail").value.trim();
    const phone = document.getElementById("regPhone").value.trim();
    const password = document.getElementById("regPassword").value;
    const confirm = document.getElementById("regConfirm").value;
    const submitBtn = document.getElementById("registerSubmitBtn");

    if (full_name.length < 2) {
      showError("Please enter your full name (at least 2 characters).");
      return;
    }
    if (!pharmacy_name) {
      showError("Please enter your pharmacy or clinic name.");
      return;
    }
    if (!email || !email.includes("@")) {
      showError("Please enter a valid email address.");
      return;
    }
    if (password.length < 6) {
      showError("Password must be at least 6 characters long.");
      return;
    }
    if (password !== confirm) {
      showError("Passwords do not match.");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Creating account...";

    try {
      const data = await apiRequest("/auth/register", {
        method: "POST",
        skipAuth: true,
        skipAuthRedirect: true,
        body: JSON.stringify({ full_name, pharmacy_name, email, phone, password }),
      });
      setSession(data.token, data.user);
      showToast("Account created! Opening dashboard...", "success");
      window.location.href = "dashboard.html";
    } catch (err) {
      showError(err.message);
      submitBtn.disabled = false;
      submitBtn.textContent = "Create Account";
    }
  });
});
