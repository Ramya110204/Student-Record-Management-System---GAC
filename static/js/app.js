document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar toggle
  const sidebar = document.getElementById("srmsSidebar");
  const sidebarToggle = document.getElementById("sidebarToggleBtn");
  const sidebarClose = document.getElementById("sidebarCloseBtn");

  if (sidebar && sidebarToggle) {
    sidebarToggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }
  if (sidebar && sidebarClose) {
    sidebarClose.addEventListener("click", () => {
      sidebar.classList.remove("open");
    });
  }

  // Native <dialog> confirmation for destructive or state-changing forms
  const confirmDialog = document.getElementById("srmsConfirmDialog");
  const confirmTitle = document.getElementById("srmsConfirmTitle");
  const confirmMessage = document.getElementById("srmsConfirmMessage");
  const confirmProceedBtn = document.getElementById("srmsConfirmProceed");
  let pendingForm = null;

  if (confirmDialog && typeof confirmDialog.showModal === "function") {
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        if (form.dataset.confirmed === "true") {
          return;
        }
        event.preventDefault();
        pendingForm = form;
        confirmTitle.textContent = form.dataset.confirmTitle || "Confirm Action";
        confirmMessage.textContent =
          form.dataset.confirm || "Are you sure you want to proceed?";
        confirmDialog.returnValue = "";
        confirmDialog.showModal();
      });
    });

    confirmDialog.addEventListener("close", () => {
      const choice = confirmDialog.returnValue;
      confirmDialog.returnValue = "";
      if (choice === "confirm" && pendingForm) {
        pendingForm.dataset.confirmed = "true";
        pendingForm.submit();
      }
      pendingForm = null;
    });

    if (confirmProceedBtn) {
      confirmProceedBtn.addEventListener("click", () => {
        confirmDialog.close("confirm");
      });
    }
  }

  // Prevent double-POST submission and show spinner feedback on standard forms
  document.querySelectorAll("form[method='post']:not([data-confirm])").forEach((form) => {
    form.addEventListener("submit", () => {
      const submitBtn = form.querySelector("button[type='submit']");
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.dataset.originalText = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML =
          '<span class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span> Processing...';
      }
    });
  });

  // Printable report triggers
  document.querySelectorAll("[data-print-page]").forEach((btn) => {
    btn.addEventListener("click", () => window.print());
  });

  // Bulk attendance quick-fill buttons
  document.querySelectorAll("[data-mark-all-status]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const status = btn.dataset.markAllStatus;
      document.querySelectorAll("select.attendance-status-select").forEach((select) => {
        select.value = status;
      });
    });
  });

  // Auto-filter Programme options based on selected Department in Student Form
  const deptSelect = document.getElementById("id_department");
  const progSelect = document.getElementById("id_programme");
  const levelSelect = document.getElementById("id_academic_level");
  if (deptSelect && progSelect && progSelect.dataset.programmesMeta) {
    try {
      const meta = JSON.parse(progSelect.dataset.programmesMeta);
      const syncProgrammes = () => {
        const selectedDept = deptSelect.value;
        const selectedLevel = levelSelect ? levelSelect.value : "";
        const currentVal = progSelect.value;
        Array.from(progSelect.options).forEach((opt) => {
          if (!opt.value) return;
          const info = meta[opt.value];
          if (!info) return;
          const matchDept = !selectedDept || String(info.department_id) === String(selectedDept);
          const matchLevel = !selectedLevel || info.academic_level === selectedLevel;
          opt.hidden = !(matchDept && matchLevel);
          if (opt.hidden && opt.value === currentVal) {
            progSelect.value = "";
          }
        });
      };
      deptSelect.addEventListener("change", syncProgrammes);
      if (levelSelect) levelSelect.addEventListener("change", syncProgrammes);
    } catch (_) {
      // Ignore malformed metadata gracefully
    }
  }
});
