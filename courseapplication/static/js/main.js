/* ==========================================================================
   Guilan Course Portal — Senior Frontend Interaction Engine
   Features: Route Progress Bar, Floating Auto-Dismiss Toasts, Accessible
   Confirm Modal, Ctrl+K Command Palette, Submit Spinners, Instant Filters,
   Quick-Inspect Drawer, Segmented Views, Animated KPI Counters & Theme Sync
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const root = document.documentElement;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------------------
  // 1. Subtle Top Route Progress Bar
  // ------------------------------------------------------------------------
  const progressBar = document.getElementById("routeProgressBar");
  const startProgress = () => {
    if (!progressBar || reducedMotion) return;
    progressBar.classList.add("active");
    progressBar.style.width = "68%";
  };

  document.querySelectorAll("a[href]").forEach((link) => {
    const href = link.getAttribute("href") || "";
    if (
      href.startsWith("/") &&
      !href.startsWith("//") &&
      !link.hasAttribute("download") &&
      link.getAttribute("target") !== "_blank" &&
      !href.endsWith(".ics") &&
      !href.includes("/download")
    ) {
      link.addEventListener("click", (e) => {
        if (!e.metaKey && !e.ctrlKey && !e.shiftKey) startProgress();
      });
    }
  });

  // ------------------------------------------------------------------------
  // 2. Light / Dark Theme Toggle
  // ------------------------------------------------------------------------
  const updateThemeIcons = (theme) => {
    document.querySelectorAll("[data-theme-toggle] i").forEach((icon) => {
      icon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    });
  };
  const toggleTheme = () => {
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try {
      localStorage.setItem("guilan_portal_theme", next);
    } catch (_err) {
      // Ignore private browsing storage limits
    }
    updateThemeIcons(next);
  };

  updateThemeIcons(root.getAttribute("data-theme") || "light");
  document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
    btn.addEventListener("click", toggleTheme);
  });

  // ------------------------------------------------------------------------
  // 3. Floating Interactive Toasts (Auto-Dismiss + Pause on Hover)
  // ------------------------------------------------------------------------
  document.querySelectorAll(".portal-toast").forEach((toast) => {
    let dismissTimer = null;
    const dismiss = () => {
      toast.classList.add("leaving");
      window.setTimeout(() => toast.remove(), 240);
    };
    const schedule = () => {
      dismissTimer = window.setTimeout(dismiss, 5500);
    };
    const closeBtn = toast.querySelector("[data-toast-close]");
    if (closeBtn) closeBtn.addEventListener("click", dismiss);

    toast.addEventListener("mouseenter", () => {
      if (dismissTimer) window.clearTimeout(dismissTimer);
    });
    toast.addEventListener("mouseleave", schedule);
    schedule();
  });

  // ------------------------------------------------------------------------
  // 4. Mobile Workspace Sidebar Drawer
  // ------------------------------------------------------------------------
  const sidebar = document.getElementById("workspaceSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const closeSidebar = () => {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
  };

  document.querySelectorAll("[data-sidebar-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!sidebar) return;
      const isOpen = sidebar.classList.toggle("open");
      if (backdrop) backdrop.classList.toggle("show", isOpen);
    });
  });

  if (backdrop) backdrop.addEventListener("click", closeSidebar);

  // ------------------------------------------------------------------------
  // 5. Accessible Custom Confirm Modal (Replaces native window.confirm)
  // ------------------------------------------------------------------------
  const confirmModalEl = document.getElementById("portalConfirmModal");
  const confirmMessageEl = document.getElementById("portalConfirmMessage");
  const confirmProceedBtn = document.getElementById("portalConfirmProceed");
  let pendingConfirmForm = null;
  let confirmModalInstance = null;

  if (confirmModalEl && typeof bootstrap !== "undefined") {
    confirmModalInstance = new bootstrap.Modal(confirmModalEl);
    if (confirmProceedBtn) {
      confirmProceedBtn.addEventListener("click", () => {
        if (!pendingConfirmForm) return;
        const formToSubmit = pendingConfirmForm;
        pendingConfirmForm = null;
        formToSubmit.dataset.confirmed = "true";
        confirmModalInstance.hide();
        startProgress();
        formToSubmit.submit();
      });
    }
    confirmModalEl.addEventListener("hidden.bs.modal", () => {
      pendingConfirmForm = null;
    });
  }

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (form.dataset.confirmed === "true") return;
      const msg = form.getAttribute("data-confirm");
      if (!msg) return;

      if (confirmModalInstance && confirmMessageEl) {
        event.preventDefault();
        pendingConfirmForm = form;
        confirmMessageEl.textContent = msg;
        confirmModalInstance.show();
      } else if (!window.confirm(msg)) {
        event.preventDefault();
      }
    });
  });

  // ------------------------------------------------------------------------
  // 6. Tactile Loading Feedback on Form Submit Buttons
  // ------------------------------------------------------------------------
  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (event.defaultPrevented) return;
      if (form.hasAttribute("data-confirm") && form.dataset.confirmed !== "true") return;
      const submitBtn = event.submitter || form.querySelector('button[type="submit"]');
      if (submitBtn && !submitBtn.disabled && !submitBtn.hasAttribute("data-no-spinner")) {
        submitBtn.dataset.originalHtml = submitBtn.innerHTML;
        const spinner = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>';
        submitBtn.innerHTML = spinner + submitBtn.textContent.trim();
        submitBtn.classList.add("opacity-75");
        window.setTimeout(() => {
          submitBtn.disabled = true;
        }, 10);
      }
      startProgress();
    });
  });

  // ------------------------------------------------------------------------
  // 7. Command Palette (Ctrl+K / Cmd+K)
  // ------------------------------------------------------------------------
  const cmdModalEl = document.getElementById("commandPaletteModal");
  const cmdInput = document.getElementById("commandPaletteInput");
  const cmdList = document.getElementById("commandPaletteList");
  const cmdEmpty = document.getElementById("commandPaletteEmpty");
  let cmdModalInstance = null;

  if (cmdModalEl && cmdInput && cmdList && typeof bootstrap !== "undefined") {
    cmdModalInstance = new bootstrap.Modal(cmdModalEl);
    const items = Array.from(cmdList.querySelectorAll(".cmd-item"));
    let activeIdx = 0;

    const visibleItems = () => items.filter((el) => !el.classList.contains("d-none"));

    const syncHighlight = () => {
      const vis = visibleItems();
      vis.forEach((el, idx) => el.classList.toggle("selected", idx === activeIdx));
      if (cmdEmpty) cmdEmpty.classList.toggle("d-none", vis.length > 0);
    };

    const filterCommands = () => {
      const q = cmdInput.value.trim().toLowerCase();
      items.forEach((el) => {
        const text = (el.textContent + " " + (el.dataset.keywords || "")).toLowerCase();
        el.classList.toggle("d-none", Boolean(q && !text.includes(q)));
      });
      activeIdx = 0;
      syncHighlight();
    };

    cmdInput.addEventListener("input", filterCommands);
    cmdInput.addEventListener("keydown", (event) => {
      const vis = visibleItems();
      if (!vis.length) return;
      if (event.key === "ArrowDown") {
        event.preventDefault();
        activeIdx = (activeIdx + 1) % vis.length;
        syncHighlight();
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        activeIdx = (activeIdx - 1 + vis.length) % vis.length;
        syncHighlight();
      } else if (event.key === "Enter") {
        event.preventDefault();
        vis[activeIdx].click();
      }
    });

    items.forEach((item) => {
      if (item.dataset.cmdAction === "toggle-theme") {
        item.addEventListener("click", () => {
          toggleTheme();
          cmdModalInstance.hide();
        });
      }
    });

    cmdModalEl.addEventListener("shown.bs.modal", () => {
      cmdInput.value = "";
      filterCommands();
      cmdInput.focus();
    });

    document.querySelectorAll("[data-open-command]").forEach((btn) => {
      btn.addEventListener("click", () => cmdModalInstance.show());
    });

    document.addEventListener("keydown", (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        cmdModalInstance.show();
      } else if (event.key === "Escape") {
        closeSidebar();
      }
    });
  } else {
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeSidebar();
    });
  }

  // ------------------------------------------------------------------------
  // 8. Password Visibility Toggle
  // ------------------------------------------------------------------------
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isPassword = input.type === "password";
      input.type = isPassword ? "text" : "password";
      const icon = btn.querySelector("i");
      if (icon) icon.className = isPassword ? "bi bi-eye-slash" : "bi bi-eye";
    });
  });

  // ------------------------------------------------------------------------
  // 9. Interactive 1-Click Demo Role Login on /login
  // ------------------------------------------------------------------------
  const loginForm = document.getElementById("loginForm");
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");

  const fillDemo = (email, password, autoSubmit) => {
    if (!emailInput || !passwordInput) return;
    emailInput.value = email;
    passwordInput.value = password;
    if (autoSubmit && loginForm) {
      startProgress();
      loginForm.submit();
    }
  };

  document.querySelectorAll("[data-demo-email]").forEach((card) => {
    card.addEventListener("click", () => {
      fillDemo(
        card.getAttribute("data-demo-email") || "",
        card.getAttribute("data-demo-password") || "",
        true
      );
    });
  });

  const demoParam = new URLSearchParams(window.location.search).get("demo");
  if (demoParam && loginForm) {
    const targetCard = document.querySelector(`[data-demo-role="${demoParam}"]`);
    if (targetCard) {
      fillDemo(
        targetCard.getAttribute("data-demo-email") || "",
        targetCard.getAttribute("data-demo-password") || "",
        false
      );
      targetCard.style.borderColor = "var(--accent-primary)";
    }
  }

  // ------------------------------------------------------------------------
  // 10. Hero Live Preview Tabs (Home Page)
  // ------------------------------------------------------------------------
  const heroTabs = document.querySelectorAll("[data-hero-tab]");
  if (heroTabs.length > 0) {
    heroTabs.forEach((btn) => {
      btn.addEventListener("click", () => {
        const chosen = btn.getAttribute("data-hero-tab");
        heroTabs.forEach((b) => {
          b.classList.toggle("active", b === btn);
          b.setAttribute("aria-selected", String(b === btn));
        });
        document.querySelectorAll("[data-hero-panel]").forEach((panel) => {
          panel.classList.toggle("d-none", panel.getAttribute("data-hero-panel") !== chosen);
        });
      });
    });
  }

  // ------------------------------------------------------------------------
  // 11. Instant Course Status Filter Pills & Quick-Inspect Drawer
  // ------------------------------------------------------------------------
  const statusPills = document.querySelectorAll("[data-course-filter]");
  if (statusPills.length > 0) {
    statusPills.forEach((pill) => {
      pill.addEventListener("click", () => {
        const chosen = pill.getAttribute("data-course-filter");
        statusPills.forEach((p) => p.classList.toggle("active", p === pill));
        document.querySelectorAll("[data-course-card-item]").forEach((cardCol) => {
          const state = cardCol.getAttribute("data-course-state") || "available";
          const show = chosen === "all" || state === chosen;
          cardCol.classList.toggle("d-none", !show);
        });
      });
    });
  }

  const inspectModalEl = document.getElementById("courseInspectModal");
  if (inspectModalEl && typeof bootstrap !== "undefined") {
    const inspectModal = new bootstrap.Modal(inspectModalEl);
    document.querySelectorAll("[data-inspect-course]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const setTxt = (id, val) => {
          const el = document.getElementById(id);
          if (el) el.textContent = val || "—";
        };
        setTxt("inspectCode", btn.dataset.code);
        setTxt("inspectTitle", btn.dataset.title);
        setTxt("inspectDesc", btn.dataset.desc);
        setTxt("inspectInstructor", btn.dataset.instructor);
        setTxt("inspectSchedule", btn.dataset.schedule);
        setTxt("inspectCredits", btn.dataset.credits);
        setTxt("inspectPrereq", btn.dataset.prereq);
        setTxt("inspectSeats", btn.dataset.seats);
        setTxt("inspectFee", btn.dataset.fee);
        inspectModal.show();
      });
    });
  }

  // ------------------------------------------------------------------------
  // 12. Segmented Schedule View Switcher (Grid vs Cards)
  // ------------------------------------------------------------------------
  const schedBtns = document.querySelectorAll("[data-schedule-view]");
  if (schedBtns.length > 0) {
    schedBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const chosen = btn.getAttribute("data-schedule-view");
        schedBtns.forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll("[data-schedule-pane]").forEach((pane) => {
          pane.classList.toggle("d-none", pane.getAttribute("data-schedule-pane") !== chosen);
        });
      });
    });
  }

  // ------------------------------------------------------------------------
  // 13. Mobile Timetable Day Tabs & Content Form Toggle
  // ------------------------------------------------------------------------
  const dayPills = document.querySelectorAll("[data-mobile-day]");
  if (dayPills.length > 0) {
    dayPills.forEach((pill) => {
      pill.addEventListener("click", () => {
        const chosen = pill.getAttribute("data-mobile-day");
        dayPills.forEach((p) => p.classList.toggle("active", p === pill));
        document.querySelectorAll("[data-mobile-day-panel]").forEach((panel) => {
          panel.classList.toggle("d-none", panel.getAttribute("data-mobile-day-panel") !== chosen);
        });
      });
    });
  }

  const contentTypeSelect = document.getElementById("content_type");
  const bodyGroup = document.getElementById("content-body-group");
  const fileGroup = document.getElementById("content-file-group");
  if (contentTypeSelect && bodyGroup && fileGroup) {
    const syncFields = () => {
      const isFile = contentTypeSelect.value === "file";
      fileGroup.classList.toggle("d-none", !isFile);
      bodyGroup.classList.toggle("d-none", isFile);
    };
    syncFields();
    contentTypeSelect.addEventListener("change", syncFields);
  }

  // ------------------------------------------------------------------------
  // 14. Smooth KPI Count-Up Animation (Honors prefers-reduced-motion)
  // ------------------------------------------------------------------------
  if (!reducedMotion) {
    document.querySelectorAll("[data-countup]").forEach((el) => {
      const target = parseFloat(el.getAttribute("data-countup") || "0");
      if (Number.isNaN(target) || target === 0) return;
      const isInt = Number.isInteger(target);
      const suffix = el.getAttribute("data-suffix") || "";
      const duration = 520;
      const start = performance.now();

      const step = (now) => {
        const progress = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - progress, 3);
        const current = target * eased;
        el.textContent = (isInt ? Math.round(current) : current.toFixed(1)) + suffix;
        if (progress < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }
});
