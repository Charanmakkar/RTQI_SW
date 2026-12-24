// RTQI_SW Interactive Documentation Script

document.addEventListener("DOMContentLoaded", () => {
  // 1. Light/Dark Theme Toggle
  const themeBtn = document.getElementById("themeToggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      document.body.classList.toggle("light");
      themeBtn.textContent = document.body.classList.contains("light")
        ? "Switch to Dark Mode"
        : "Switch to Light Mode";
    });
  }

  // 2. Live Section Search Filter
  const searchInput = document.getElementById("docSearch");
  const sections = document.querySelectorAll("section.doc-section");
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim().toLowerCase();
      sections.forEach((sec) => {
        const text = sec.textContent.toLowerCase();
        sec.style.display = !q || text.includes(q) ? "" : "none";
      });
    });
  }

  // 3. Copy-to-Clipboard for all <pre> blocks
  document.querySelectorAll("pre").forEach((pre) => {
    const wrap = document.createElement("div");
    wrap.className = "code-wrap";
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(pre);

    const btn = document.createElement("button");
    btn.className = "copy-btn";
    btn.textContent = "Copy";
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(pre.textContent);
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = "Copy"), 1500);
      } catch {
        btn.textContent = "Failed";
      }
    });
    wrap.appendChild(btn);
  });

  // 4. Active Sidebar Link on Scroll
  const navLinks = document.querySelectorAll(".nav-link");
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          navLinks.forEach((l) => l.classList.remove("active"));
          const active = document.querySelector(`.nav-link[href="#${entry.target.id}"]`);
          if (active) active.classList.add("active");
        }
      });
    },
    { rootMargin: "-20% 0px -65% 0px" }
  );
  sections.forEach((s) => observer.observe(s));

  // 5. Interactive Severity Score Calculator
  const confSlider = document.getElementById("calcConf");
  const gSlider = document.getElementById("calcG");
  const confVal = document.getElementById("calcConfVal");
  const gVal = document.getElementById("calcGVal");
  const sevOut = document.getElementById("calcSevOut");

  function updateSeverity() {
    if (!confSlider || !gSlider || !sevOut) return;
    const c = parseFloat(confSlider.value);
    const g = parseFloat(gSlider.value);
    confVal.textContent = c.toFixed(2);
    gVal.textContent = g.toFixed(2) + " G";
    const bonus = Math.max(0, g - 1.0) * 0.5;
    const sev = Math.min(1.0, c * 0.7 + bonus);
    sevOut.textContent = sev.toFixed(3);
  }

  if (confSlider && gSlider) {
    confSlider.addEventListener("input", updateSeverity);
    gSlider.addEventListener("input", updateSeverity);
    updateSeverity();
  }
});
