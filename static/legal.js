(() => {
  "use strict";

  fetch("/api/branding")
    .then((r) => (r.ok ? r.json() : null))
    .then((brand) => {
      if (!brand) return;
      const root = document.documentElement;
      const lum = (hex) => {
        const n = parseInt(String(hex || "").replace("#", ""), 16);
        if (Number.isNaN(n)) return 0;
        return (0.2126 * ((n >> 16) & 255) + 0.7152 * ((n >> 8) & 255) + 0.0722 * (n & 255)) / 255;
      };
      if (brand.primary) {
        root.style.setProperty("--cyan", brand.primary);
        root.style.setProperty("--on-primary", lum(brand.primary) > 0.5 ? "#04121a" : "#ffffff");
      }
      if (brand.accent) root.style.setProperty("--orange", brand.accent);
      root.dataset.mode = brand.mode === "light" ? "light" : "dark";
      const club = brand.club_name || "the club";
      document.querySelectorAll(".club").forEach((node) => {
        node.textContent = club;
      });
      document.title = `${document.title} · ${club}`;
      const logo = document.getElementById("signup-logo");
      logo.alt = brand.club_name || "";
      if (brand.logo_version) {
        logo.addEventListener("error", () => { logo.src = "/static/logo.png"; }, { once: true });
        logo.src = `/api/branding/logo?v=${encodeURIComponent(brand.logo_version)}`;
      }
    })
    .catch(() => {});
})();
