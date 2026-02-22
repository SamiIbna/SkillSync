// Respect reduced motion
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Role toggle in hero
const roleBtns = document.querySelectorAll(".role-toggle__btn");
const primaryCta = document.getElementById("primaryCta");
const secondaryCta = document.getElementById("secondaryCta");
const previewPanel = document.getElementById("previewPanel");

function setRole(role) {
  roleBtns.forEach(btn => {
    const active = btn.dataset.role === role;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });

  if (!primaryCta || !secondaryCta) return;

  if (role === "student") {
    primaryCta.textContent = "Browse Projects";
    primaryCta.href = "/projects";
    secondaryCta.textContent = "How matching works";
    secondaryCta.href = "#how";
    if (previewPanel) previewPanel.style.opacity = "1";
  } else {
    primaryCta.textContent = "Post a Task (SME)";
    primaryCta.href = "/sme";
    secondaryCta.textContent = "See student dashboard";
    secondaryCta.href = "/student";
    if (previewPanel) previewPanel.style.opacity = "1";
  }
}

roleBtns.forEach(btn => btn.addEventListener("click", () => setRole(btn.dataset.role)));

// Tabs (dashboard preview)
const tabs = document.querySelectorAll(".tab");
const panels = document.querySelectorAll(".tabpanel");

tabs.forEach(t => {
  t.addEventListener("click", () => {
    const key = t.dataset.tab;

    tabs.forEach(x => {
      const active = x.dataset.tab === key;
      x.classList.toggle("is-active", active);
      x.setAttribute("aria-selected", active ? "true" : "false");
    });

    panels.forEach(p => p.classList.toggle("is-active", p.dataset.panel === key));
  });
});

// Counters (social proof)
function animateCounters() {
  const counters = document.querySelectorAll(".counter");
  counters.forEach(el => {
    const target = Number(el.dataset.target || "0");
    const duration = prefersReducedMotion ? 1 : 900;
    const startTime = performance.now();

    function tick(now) {
      const t = Math.min((now - startTime) / duration, 1);
      const value = Math.floor(target * t);
      el.textContent = target < 100 ? String(value).padStart(2, "0") : value.toLocaleString();
      if (t < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });
}

const proofSection = document.querySelector(".proof");
if (proofSection && "IntersectionObserver" in window) {
  const io = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        animateCounters();
        io.disconnect();
      }
    });
  }, { threshold: 0.25 });
  io.observe(proofSection);
} else {
  animateCounters();
}

// Accordion (FAQ)
document.querySelectorAll(".acc-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    const item = btn.closest(".acc-item");
    const panel = item.querySelector(".acc-panel");
    const expanded = btn.getAttribute("aria-expanded") === "true";

    btn.setAttribute("aria-expanded", expanded ? "false" : "true");
    item.querySelector(".acc-icon").textContent = expanded ? "+" : "-";

    if (expanded) {
      panel.hidden = true;
    } else {
      panel.hidden = false;
    }
  });
});

// Search + category filter
const searchInput = document.getElementById("searchInput");
const catSelect = document.getElementById("catSelect");
const projectGrid = document.getElementById("projectGrid");

function applyFilters() {
  if (!projectGrid) return;
  const query = (searchInput?.value || "").trim().toLowerCase();
  const cat = (catSelect?.value || "").trim();

  projectGrid.querySelectorAll(".project-card").forEach(card => {
    const title = card.dataset.title || "";
    const category = card.dataset.category || "";
    const okTitle = !query || title.includes(query);
    const okCat = !cat || category === cat;
    card.style.display = (okTitle && okCat) ? "" : "none";
  });
}

searchInput?.addEventListener("input", applyFilters);
catSelect?.addEventListener("change", applyFilters);

// Radial progress
document.querySelectorAll(".radial").forEach(r => {
  const p = Number(r.dataset.progress || "0");
  const fg = r.querySelector(".radial__fg");
  if (!fg) return;
  const circumference = 100;
  fg.style.strokeDasharray = `${circumference}`;
  fg.style.strokeDashoffset = `${circumference - (circumference * p / 100)}`;
});

// Password visibility toggle (auth forms)
document.querySelectorAll(".password-toggle").forEach(btn => {
  btn.addEventListener("click", () => {
    const field = btn.closest(".password-field");
    const input = field ? field.querySelector("input") : null;
    if (!input) return;

    const show = input.type === "password";
    input.type = show ? "text" : "password";
    btn.textContent = show ? "Hide" : "Show";
    btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
  });
});
