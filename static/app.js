/* Frontend logic for BIM Career Radar */

const state = {
  status: "",
  modality: "",
  region: "",
  language: "",
  tool: "",
  search: "",
  sortBy: "affinity_date",
  pollTimer: null,
};

const els = {
  jobsList: document.getElementById("jobsList"),
  resultsCount: document.getElementById("resultsCount"),
  statTotal: document.getElementById("statTotal"),
  statRemotas: document.getElementById("statRemotas"),
  statGuardadas: document.getElementById("statGuardadas"),
  statPostuladas: document.getElementById("statPostuladas"),
  statAvgAff: document.getElementById("statAvgAff"),
  tabNuevas: document.getElementById("tabNuevas"),
  tabGuardadas: document.getElementById("tabGuardadas"),
  tabPostuladas: document.getElementById("tabPostuladas"),
  tabDescartadas: document.getElementById("tabDescartadas"),
  lastRunBadge: document.getElementById("lastRunBadge"),
  btnScrape: document.getElementById("btnScrape"),
  btnScrapeText: document.getElementById("btnScrapeText"),
  scrapeSpinner: document.getElementById("scrapeSpinner"),
  scrapeBanner: document.getElementById("scrapeBanner"),
  scrapeStage: document.getElementById("scrapeStage"),
  scrapeDetail: document.getElementById("scrapeDetail"),
  scrapeScanned: document.getElementById("scrapeScanned"),
  scrapeSaved: document.getElementById("scrapeSaved"),
  searchInput: document.getElementById("searchInput"),
  filterModality: document.getElementById("filterModality"),
  filterRegion: document.getElementById("filterRegion"),
  filterLanguage: document.getElementById("filterLanguage"),
  filterTool: document.getElementById("filterTool"),
  sortBy: document.getElementById("sortBy"),
  btnClearFilters: document.getElementById("btnClearFilters"),
  toast: document.getElementById("toast"),
};

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

let toastTimer = null;
function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.hidden = true;
  }, 3000);
}

function updateStats(stats) {
  if (!stats) return;
  els.statTotal.textContent = stats.total ?? 0;
  els.statRemotas.textContent = stats.remotas ?? 0;
  els.statGuardadas.textContent = stats.guardadas ?? 0;
  els.statPostuladas.textContent = stats.postuladas ?? 0;
  els.statAvgAff.textContent = `${stats.avg_affinity ?? 0}%`;

  els.tabNuevas.textContent = stats.nuevas ?? 0;
  els.tabGuardadas.textContent = stats.guardadas ?? 0;
  els.tabPostuladas.textContent = stats.postuladas ?? 0;
  els.tabDescartadas.textContent = stats.descartadas ?? 0;

  if (stats.last_run && stats.last_run.finished_at) {
    els.lastRunBadge.textContent = `Último rastreo: ${stats.last_run.finished_at}`;
  } else if (stats.last_run && stats.last_run.started_at) {
    els.lastRunBadge.textContent = `Rastreo iniciado: ${stats.last_run.started_at}`;
  }

  // Merge any extra discovered tools into the tool filter dropdown
  if (Array.isArray(stats.tools) && stats.tools.length > 0) {
    const existing = new Set(Array.from(els.filterTool.options).map((o) => o.value));
    for (const tool of stats.tools) {
      if (!existing.has(tool)) {
        const opt = document.createElement("option");
        opt.value = tool;
        opt.textContent = tool;
        els.filterTool.appendChild(opt);
      }
    }
  }
}

function affinityClass(score) {
  if (score >= 70) return "aff-high";
  if (score >= 45) return "aff-mid";
  return "aff-low";
}

function renderJobs(jobs) {
  els.resultsCount.textContent =
    jobs.length === 1 ? "1 vacante encontrada" : `${jobs.length} vacantes encontradas`;

  if (!jobs.length) {
    els.jobsList.innerHTML = `
      <div class="empty-state">
        <h3>No hay vacantes que coincidan con estos filtros</h3>
        <p>Prueba limpiar los filtros o haz clic en <strong>Actualizar vacantes ahora</strong> para rastrear nuevas ofertas.</p>
      </div>
    `;
    return;
  }

  els.jobsList.innerHTML = jobs
    .map((job) => {
      const toolsArr = (job.tools || "")
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);

      const modClass =
        job.modality === "Remoto"
          ? "badge-remoto"
          : job.modality === "Híbrido"
          ? "badge-hibrido"
          : "";

      const shortDesc = (job.description || "").slice(0, 750);
      const hasDesc = shortDesc.length > 30;

      return `
        <article class="job-card status-${escapeHtml(job.status)}" data-id="${job.id}">
          <div class="affinity-box">
            <div class="affinity-badge ${affinityClass(job.affinity)}">
              <span class="pct">${job.affinity}%</span>
              <span class="lbl">Afinidad</span>
            </div>
          </div>

          <div class="job-body">
            <div class="job-top">
              <div>
                <h2 class="job-title">
                  <a href="${escapeHtml(job.url)}" target="_blank" rel="noopener noreferrer">
                    ${escapeHtml(job.title)}
                  </a>
                </h2>
                <div class="job-meta">
                  <span><strong>${escapeHtml(job.company)}</strong></span>
                  <span>&#128205; ${escapeHtml(job.location)}</span>
                  <span>&#128197; ${escapeHtml(job.published_date)}</span>
                  ${job.salary ? `<span>&#128176; ${escapeHtml(job.salary)}</span>` : ""}
                </div>
              </div>
              <span class="badge badge-source">${escapeHtml(job.source)}</span>
            </div>

            <div class="job-badges">
              <span class="badge ${modClass}">${escapeHtml(job.modality)}</span>
              <span class="badge">${escapeHtml(job.region)}</span>
              <span class="badge">${escapeHtml(job.language)}</span>
              ${toolsArr
                .map((t) => `<span class="badge badge-tool">${escapeHtml(t)}</span>`)
                .join("")}
            </div>

            ${
              job.affinity_notes
                ? `<div class="affinity-notes">${escapeHtml(job.affinity_notes)}</div>`
                : ""
            }

            ${
              hasDesc
                ? `
                  <div class="job-desc-wrap">
                    <button type="button" class="btn-link-toggle" data-toggle-desc="${job.id}">
                      Ver descripción
                    </button>
                    <p class="job-desc" id="desc-${job.id}" hidden>${escapeHtml(shortDesc)}${
                    job.description.length > 750 ? "..." : ""
                  }</p>
                  </div>
                `
                : ""
            }

            <div class="job-footer">
              <div class="status-actions">
                <button
                  type="button"
                  class="btn btn-sm ${job.status === "guardado" ? "is-guardado" : ""}"
                  data-action="status"
                  data-id="${job.id}"
                  data-status="${job.status === "guardado" ? "nuevo" : "guardado"}"
                >
                  ${job.status === "guardado" ? "★ Guardado" : "☆ Guardar"}
                </button>
                <button
                  type="button"
                  class="btn btn-sm ${job.status === "postulado" ? "is-postulado" : ""}"
                  data-action="status"
                  data-id="${job.id}"
                  data-status="${job.status === "postulado" ? "nuevo" : "postulado"}"
                >
                  ${job.status === "postulado" ? "✓ Postulado" : "Marcar postulado"}
                </button>
                <button
                  type="button"
                  class="btn btn-sm ${job.status === "descartado" ? "is-descartado" : ""}"
                  data-action="status"
                  data-id="${job.id}"
                  data-status="${job.status === "descartado" ? "nuevo" : "descartado"}"
                >
                  ${job.status === "descartado" ? "Restaurar" : "Descartar"}
                </button>
              </div>

              <a
                class="btn btn-sm"
                href="${escapeHtml(job.url)}"
                target="_blank"
                rel="noopener noreferrer"
              >
                Abrir oferta &#8599;
              </a>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

async function fetchJobs() {
  const params = new URLSearchParams();
  if (state.status) params.set("status", state.status);
  if (state.modality) params.set("modality", state.modality);
  if (state.region) params.set("region", state.region);
  if (state.language) params.set("language", state.language);
  if (state.tool) params.set("tool", state.tool);
  if (state.search) params.set("search", state.search);
  params.set("sort_by", state.sortBy);

  try {
    const res = await fetch(`/api/jobs?${params.toString()}`);
    const data = await res.json();
    updateStats(data.stats);
    renderJobs(data.jobs || []);
  } catch (err) {
    els.resultsCount.textContent = "Error al cargar vacantes.";
  }
}

async function setJobStatus(id, newStatus) {
  try {
    const res = await fetch(`/api/jobs/${id}/status`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: newStatus }),
    });
    const data = await res.json();
    if (data.ok) {
      const labels = {
        guardado: "Vacante marcada como Guardada",
        postulado: "Vacante marcada como Postulada",
        descartado: "Vacante descartada",
        nuevo: "Vacante restaurada a Nuevas",
      };
      showToast(labels[newStatus] || "Estado actualizado");
      fetchJobs();
    }
  } catch (err) {
    showToast("No se pudo actualizar el estado");
  }
}

function setScrapeUI(running, scrapeData = null) {
  els.btnScrape.disabled = running;
  els.scrapeSpinner.hidden = !running;
  els.btnScrapeText.textContent = running ? "Rastreando..." : "Actualizar vacantes ahora";
  els.scrapeBanner.hidden = !running;

  if (scrapeData) {
    els.scrapeStage.textContent = scrapeData.stage || "Rastreando...";
    els.scrapeDetail.textContent = scrapeData.detail || "";
    els.scrapeScanned.textContent = scrapeData.scanned ?? 0;
    els.scrapeSaved.textContent = scrapeData.saved ?? 0;
  }
}

async function pollScrapeStatus() {
  try {
    const res = await fetch("/api/scrape/status");
    const data = await res.json();
    if (data.running) {
      setScrapeUI(true, data);
      clearTimeout(state.pollTimer);
      state.pollTimer = setTimeout(pollScrapeStatus, 1500);
    } else {
      const wasRunning = !els.scrapeBanner.hidden;
      setScrapeUI(false, data);
      if (wasRunning) {
        const resInfo = data.last_result;
        if (resInfo && resInfo.status === "completed") {
          showToast(`Rastreo completado: ${resInfo.total_new} nuevas vacantes encontradas.`);
        } else {
          showToast("Rastreo finalizado.");
        }
        fetchJobs();
      }
    }
  } catch (err) {
    setScrapeUI(false);
  }
}

async function triggerScrape() {
  setScrapeUI(true, {
    stage: "Iniciando",
    detail: "Lanzando motor de búsqueda silencioso en segundo plano...",
    scanned: 0,
    saved: 0,
  });
  try {
    const res = await fetch("/api/scrape", { method: "POST" });
    const data = await res.json();
    if (data.state) {
      setScrapeUI(true, data.state);
    }
    pollScrapeStatus();
  } catch (err) {
    setScrapeUI(false);
    showToast("Error al iniciar el rastreo");
  }
}

// Event Listeners
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.status = btn.dataset.status || "";
    fetchJobs();
  });
});

let searchDebounce = null;
els.searchInput.addEventListener("input", () => {
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(() => {
    state.search = els.searchInput.value.trim();
    fetchJobs();
  }, 220);
});

els.filterModality.addEventListener("change", () => {
  state.modality = els.filterModality.value;
  fetchJobs();
});
els.filterRegion.addEventListener("change", () => {
  state.region = els.filterRegion.value;
  fetchJobs();
});
els.filterLanguage.addEventListener("change", () => {
  state.language = els.filterLanguage.value;
  fetchJobs();
});
els.filterTool.addEventListener("change", () => {
  state.tool = els.filterTool.value;
  fetchJobs();
});
els.sortBy.addEventListener("change", () => {
  state.sortBy = els.sortBy.value;
  fetchJobs();
});

els.btnClearFilters.addEventListener("click", () => {
  els.searchInput.value = "";
  els.filterModality.value = "";
  els.filterRegion.value = "";
  els.filterLanguage.value = "";
  els.filterTool.value = "";
  els.sortBy.value = "affinity_date";
  state.search = "";
  state.modality = "";
  state.region = "";
  state.language = "";
  state.tool = "";
  state.sortBy = "affinity_date";
  fetchJobs();
});

els.btnScrape.addEventListener("click", triggerScrape);

els.jobsList.addEventListener("click", (e) => {
  const statusBtn = e.target.closest("[data-action='status']");
  if (statusBtn) {
    const id = Number(statusBtn.dataset.id);
    const newStatus = statusBtn.dataset.status;
    setJobStatus(id, newStatus);
    return;
  }

  const toggleBtn = e.target.closest("[data-toggle-desc]");
  if (toggleBtn) {
    const id = toggleBtn.dataset.toggleDesc;
    const descEl = document.getElementById(`desc-${id}`);
    if (descEl) {
      descEl.hidden = !descEl.hidden;
      toggleBtn.textContent = descEl.hidden ? "Ver descripción" : "Ocultar descripción";
    }
  }
});

// Initial load
fetchJobs();
pollScrapeStatus();
