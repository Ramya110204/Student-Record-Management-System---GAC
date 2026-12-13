document.addEventListener("DOMContentLoaded", () => {
  const toggleBtn = document.getElementById("togglePasswordBtn");
  const passwordInput = document.getElementById("id_password");
  const toggleIcon = document.getElementById("togglePasswordIcon");

  if (toggleBtn && passwordInput && toggleIcon) {
    toggleBtn.addEventListener("click", () => {
      const isHidden = passwordInput.type === "password";
      passwordInput.type = isHidden ? "text" : "password";
      toggleBtn.setAttribute("aria-pressed", isHidden ? "true" : "false");
      toggleBtn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
      toggleIcon.className = isHidden ? "bi bi-eye" : "bi bi-eye-slash";
    });
  }

  const loginForm = document.getElementById("srmsLoginForm");
  const loginBtn = document.getElementById("srmsLoginSubmitBtn");
  const defaultBtnHtml = loginBtn ? loginBtn.innerHTML : "";

  if (loginForm && loginBtn) {
    loginForm.addEventListener("submit", () => {
      if (!loginBtn.disabled) {
        loginBtn.disabled = true;
        loginBtn.innerHTML =
          '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Signing in...';
      }
    });

    window.addEventListener("pageshow", () => {
      loginBtn.disabled = false;
      loginBtn.innerHTML = defaultBtnHtml;
    });
  }
});
