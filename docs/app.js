/* Static GitHub Pages frontend for BIM Career Radar
   Loads ./jobs.json (updated daily by GitHub Actions) and stores
   user job statuses (guardado / postulado / descartado) in localStorage. */

const STORAGE_KEY = "bim_career_radar_statuses_v1";

const state = {
  allJobs: [],
  generatedAt: "",
  status: "",
  modality: "",
  region: "",
  language: "",
  tool: "",
  search: "",
  sortBy: "affinity_date",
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
  btnReload: document.getElementById("btnReload"),
  searchInput: document.getElementById("searchInput"),
  filterModality: document.getElementById("filterModality"),
  filterRegion: document.getElementById("filterRegion"),
  filterLanguage: document.getElementById("filterLanguage"),
  filterTool: document.getElementById("filterTool"),
  sortBy: document.getElementById("sortBy"),
  btnClearFilters: document.getElementById("btnClearFilters"),
  toast: document.getElementById("toast"),
};

function loadSavedStatuses() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
  } catch {
    return {};
  }
}

function saveStatusMap(map) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(map));
  } catch {
    // Ignore quota errors
  }
}

function getJobStatus(jobId) {
  const map = loadSavedStatuses();
  return map[jobId] || "nuevo";
}

function setJobStatus(jobId, newStatus) {
  const map = loadSavedStatuses();
  if (newStatus === "nuevo") {
    delete map[jobId];
  } else {
    map[jobId] = newStatus;
  }
  saveStatusMap(map);

  const labels = {
    guardado: "Vacante marcada como Guardada",
    postulado: "Vacante marcada como Postulada",
    descartado: "Vacante descartada",
    nuevo: "Vacante restaurada a Nuevas",
  };
  showToast(labels[newStatus] || "Estado actualizado");
  renderAll();
}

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
  }, 2800);
}

function affinityClass(score) {
  if (score >= 70) return "aff-high";
  if (score >= 45) return "aff-mid";
  return "aff-low";
}

function computeAndRenderStats(enrichedJobs) {
  const active = enrichedJobs.filter((j) => j.status !== "descartado");
  const nuevas = enrichedJobs.filter((j) => j.status === "nuevo").length;
  const guardadas = enrichedJobs.filter((j) => j.status === "guardado").length;
  const postuladas = enrichedJobs.filter((j) => j.status === "postulado").length;
  const descartadas = enrichedJobs.filter((j) => j.status === "descartado").length;
  const remotas = active.filter((j) => j.modality === "Remoto").length;
  const avgAff = active.length
    ? (active.reduce((sum, j) => sum + Number(j.affinity || 0), 0) / active.length).toFixed(1)
    : 0;

  els.statTotal.textContent = active.length;
  els.statRemotas.textContent = remotas;
  els.statGuardadas.textContent = guardadas;
  els.statPostuladas.textContent = postuladas;
  els.statAvgAff.textContent = `${avgAff}%`;

  els.tabNuevas.textContent = nuevas;
  els.tabGuardadas.textContent = guardadas;
  els.tabPostuladas.textContent = postuladas;
  els.tabDescartadas.textContent = descartadas;

  if (state.generatedAt) {
    els.lastRunBadge.textContent = `Actualizado: ${state.generatedAt}`;
  }
}

function filterAndSortJobs(enrichedJobs) {
  const q = state.search.toLowerCase();

  const filtered = enrichedJobs.filter((job) => {
    if (state.status) {
      if (job.status !== state.status) return false;
    } else if (job.status === "descartado") {
      return false;
    }
    if (state.modality && job.modality !== state.modality) return false;
    if (state.region && job.region !== state.region) return false;
    if (state.language && job.language !== state.language) return false;
    if (state.tool && !(job.tools || "").toLowerCase().includes(state.tool.toLowerCase())) {
      return false;
    }
    if (q) {
      const hay = `${job.title} ${job.company} ${job.location} ${job.description} ${job.tools}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  filtered.sort((a, b) => {
    if (state.sortBy === "date_affinity") {
      return (b.published_date || "").localeCompare(a.published_date || "") || b.affinity - a.affinity;
    }
    if (state.sortBy === "affinity") {
      return b.affinity - a.affinity;
    }
    if (state.sortBy === "date") {
      return (b.published_date || "").localeCompare(a.published_date || "");
    }
    return b.affinity - a.affinity || (b.published_date || "").localeCompare(a.published_date || "");
  });

  return filtered;
}

function renderJobs(jobs) {
  els.resultsCount.textContent =
    jobs.length === 1 ? "1 vacante encontrada" : `${jobs.length} vacantes encontradas`;

  if (!jobs.length) {
    els.jobsList.innerHTML = `
      <div class="empty-state">
        <h3>No hay vacantes que coincidan con estos filtros</h3>
        <p>Prueba limpiar los filtros o cambiar la pestaña de estado.</p>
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
      const safeId = escapeHtml(job.id);

      return `
        <article class="job-card status-${escapeHtml(job.status)}" data-id="${safeId}">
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
                    <button type="button" class="btn-link-toggle" data-toggle-desc="${safeId}">
                      Ver descripción
                    </button>
                    <p class="job-desc" id="desc-${safeId}" hidden>${escapeHtml(shortDesc)}${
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
                  data-id="${safeId}"
                  data-status="${job.status === "guardado" ? "nuevo" : "guardado"}"
                >
                  ${job.status === "guardado" ? "★ Guardado" : "☆ Guardar"}
                </button>
                <button
                  type="button"
                  class="btn btn-sm ${job.status === "postulado" ? "is-postulado" : ""}"
                  data-action="status"
                  data-id="${safeId}"
                  data-status="${job.status === "postulado" ? "nuevo" : "postulado"}"
                >
                  ${job.status === "postulado" ? "✓ Postulado" : "Marcar postulado"}
                </button>
                <button
                  type="button"
                  class="btn btn-sm ${job.status === "descartado" ? "is-descartado" : ""}"
                  data-action="status"
                  data-id="${safeId}"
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

function renderAll() {
  const enriched = state.allJobs.map((j) => ({
    ...j,
    status: getJobStatus(j.id),
  }));
  computeAndRenderStats(enriched);
  const visible = filterAndSortJobs(enriched);
  renderJobs(visible);
}

async function loadJobsData(showFeedback = false) {
  try {
    const res = await fetch(`./jobs.json?t=${Date.now()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.allJobs = data.jobs || [];
    state.generatedAt = data.generated_at || "";

    // Merge extra discovered tools
    const tools = data.stats && Array.isArray(data.stats.tools) ? data.stats.tools : [];
    const existing = new Set(Array.from(els.filterTool.options).map((o) => o.value));
    for (const tool of tools) {
      if (!existing.has(tool)) {
        const opt = document.createElement("option");
        opt.value = tool;
        opt.textContent = tool;
        els.filterTool.appendChild(opt);
      }
    }

    renderAll();
    if (showFeedback) {
      showToast(`Lista recargada (${state.allJobs.length} vacantes disponibles)`);
    }
  } catch (err) {
    els.resultsCount.textContent = "No se pudo cargar jobs.json.";
  }
}

// Event Listeners
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.status = btn.dataset.status || "";
    renderAll();
  });
});

let searchDebounce = null;
els.searchInput.addEventListener("input", () => {
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(() => {
    state.search = els.searchInput.value.trim();
    renderAll();
  }, 180);
});

els.filterModality.addEventListener("change", () => {
  state.modality = els.filterModality.value;
  renderAll();
});
els.filterRegion.addEventListener("change", () => {
  state.region = els.filterRegion.value;
  renderAll();
});
els.filterLanguage.addEventListener("change", () => {
  state.language = els.filterLanguage.value;
  renderAll();
});
els.filterTool.addEventListener("change", () => {
  state.tool = els.filterTool.value;
  renderAll();
});
els.sortBy.addEventListener("change", () => {
  state.sortBy = els.sortBy.value;
  renderAll();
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
  renderAll();
});

els.btnReload.addEventListener("click", () => loadJobsData(true));

els.jobsList.addEventListener("click", (e) => {
  const statusBtn = e.target.closest("[data-action='status']");
  if (statusBtn) {
    setJobStatus(statusBtn.dataset.id, statusBtn.dataset.status);
    return;
  }
  const toggleBtn = e.target.closest("[data-toggle-desc]");
  if (toggleBtn) {
    const descEl = document.getElementById(`desc-${toggleBtn.dataset.toggleDesc}`);
    if (descEl) {
      descEl.hidden = !descEl.hidden;
      toggleBtn.textContent = descEl.hidden ? "Ver descripción" : "Ocultar descripción";
    }
  }
});

loadJobsData(false);
