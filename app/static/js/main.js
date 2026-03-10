// Respect reduced motion
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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
