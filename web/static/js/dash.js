(function () {
  const cfg = window.SUIVI_DASH || {};

  function doughnut(canvasId, emptyId, pack, label) {
    const canvas = document.getElementById(canvasId);
    const empty = document.getElementById(emptyId);
    if (!canvas) return null;
    const wrap = canvas.parentElement;
    const prev = window.Chart && Chart.getChart ? Chart.getChart(canvas) : null;
    if (prev) prev.destroy();
    const values = (pack && Array.isArray(pack.values) ? pack.values : []).map((v) => {
      const n = Number(v);
      return Number.isFinite(n) && n > 0 ? n : 0;
    });
    const has = pack && Array.isArray(pack.labels) && pack.labels.length > 0 &&
      values.some((v) => v > 0) && typeof window.Chart !== "undefined";
    if (!has) {
      (wrap || canvas).classList.add("hidden");
      if (empty) empty.classList.remove("hidden");
      return null;
    }
    (wrap || canvas).classList.remove("hidden");
    if (empty) empty.classList.add("hidden");
    return new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: pack.labels,
        datasets: [
          {
            label: label,
            data: values,
            backgroundColor: pack.colors,
            borderWidth: 1,
            borderColor: "#0f1419",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: "#c9d4e3", boxWidth: 12, font: { size: 11 } },
          },
        },
      },
    });
  }

  async function loadCharts() {
    if (!cfg.apiUrl) return;
    let data = {};
    try {
      const res = await fetch(cfg.apiUrl, { cache: "no-store" });
      if (res.ok) data = await res.json();
    } catch (e) {
      console.error("dash API", e);
    }
    doughnut("chart-neuf", "empty-neuf", data.neuf_kg, "kg neuf");
    doughnut("chart-usage", "empty-usage", data.usage_kg, "kg usagé");
    doughnut("chart-nb", "empty-nb", data.nb_bouteilles, "nb");
  }

  // Dialog création
  const dlg = document.getElementById("dlg-create");
  const etatInput = document.getElementById("f-etat");
  const title = document.getElementById("dlg-title");
  const tare = document.getElementById("f-tare");
  const poids = document.getElementById("f-poids");
  const calc = document.getElementById("f-calc");

  function recalc() {
    const t = parseFloat(String(tare.value || "").replace(",", "."));
    const p = parseFloat(String(poids.value || "").replace(",", "."));
    if (Number.isFinite(t) && Number.isFinite(p)) {
      calc.textContent = "kg gaz (calculé) : " + (Math.round((p - t) * 1000) / 1000);
      calc.style.color = p - t < 0 ? "#ef4444" : "#22c55e";
    } else {
      calc.textContent = "kg gaz (calculé) : —";
      calc.style.color = "";
    }
  }
  if (tare) tare.addEventListener("input", recalc);
  if (poids) poids.addEventListener("input", recalc);

  document.querySelectorAll("[data-open-create]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const etat = btn.getAttribute("data-open-create");
      etatInput.value = etat;
      title.textContent =
        etat === "neuf" ? "Créer bouteille neuf" : "Créer bouteille récup";
      if (dlg && typeof dlg.showModal === "function") dlg.showModal();
    });
  });
  const cancel = document.getElementById("dlg-cancel");
  if (cancel) cancel.addEventListener("click", () => dlg.close());

  loadCharts().catch((e) => console.error(e));
})();
