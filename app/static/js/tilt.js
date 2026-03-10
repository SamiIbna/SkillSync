function clamp(n, min, max) {
  return Math.max(min, Math.min(max, n));
}

const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

document.querySelectorAll("[data-tilt]").forEach((el) => {
  const maxTilt = 10;
  const perspective = 900;

  const reset = () => {
    el.style.transform = `perspective(${perspective}px) rotateX(0deg) rotateY(0deg)`;
    el.style.setProperty("--mx", "50%");
    el.style.setProperty("--my", "50%");
  };

  if (reduceMotion) {
    reset();
    return;
  }

  el.addEventListener("mousemove", (e) => {
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width;
    const y = (e.clientY - r.top) / r.height;

    const rx = clamp((0.5 - y) * (maxTilt * 2), -maxTilt, maxTilt);
    const ry = clamp((x - 0.5) * (maxTilt * 2), -maxTilt, maxTilt);

    el.style.setProperty("--mx", `${x * 100}%`);
    el.style.setProperty("--my", `${y * 100}%`);
    el.style.transform = `perspective(${perspective}px) rotateX(${rx}deg) rotateY(${ry}deg)`;
  });

  el.addEventListener("mouseleave", reset);
  reset();
});

