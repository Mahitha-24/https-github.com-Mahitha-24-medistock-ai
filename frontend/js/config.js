/* ============================================================================
   MediStock AI — Frontend Configuration
   Automatically detects whether served by Flask (:5000) or Live Server (:5500)
   ============================================================================ */

(function () {
  const isLocalFile = window.location.protocol === "file:";
  const isLiveServer = ["5500", "5501"].includes(window.location.port);

  window.MEDISTOCK_CONFIG = {
    API_BASE: isLocalFile || isLiveServer ? "http://localhost:5000/api" : "/api",
    TOKEN_KEY: "medistock_auth_token",
    USER_KEY: "medistock_user",
    CURRENCY_SYMBOL: "₹",
  };
})();
