const form = document.getElementById("audit-form");
const urlInput = document.getElementById("url-input");
const submitBtn = document.getElementById("submit-btn");
const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;

  setStatus("Fetching page and running analysis…", "loading");
  submitBtn.disabled = true;
  resultsEl.classList.add("hidden");

  try {
    const res = await fetch("/api/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Audit failed");

    renderResults(data);
    setStatus("Analysis complete.", "");
    resultsEl.classList.remove("hidden");
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    submitBtn.disabled = false;
  }
});

function setStatus(msg, type) {
  statusEl.textContent = msg;
  statusEl.className = "status" + (type ? ` ${type}` : "");
}

function renderResults(data) {
  const { metrics, analysis, prompt_log_id } = data;

  document.getElementById("audited-url").textContent = `Audited: ${metrics.url}`;
  document.getElementById("metrics-grid").innerHTML = buildMetricsHtml(metrics);
  document.getElementById("insights").innerHTML = buildInsightsHtml(analysis.insights);
  document.getElementById("recommendations").innerHTML = buildRecsHtml(analysis.recommendations);

  const logNote = document.getElementById("log-note");
  logNote.textContent = prompt_log_id
    ? `Prompt log saved: logs/${prompt_log_id}.json`
    : "";
}

function buildMetricsHtml(m) {
  const cards = [
    { label: "Word Count", value: m.word_count.toLocaleString() },
    {
      label: "Headings",
      value: `H1: ${m.headings.h1} · H2: ${m.headings.h2} · H3: ${m.headings.h3}`,
      detail: m.headings.h1 === 0 ? "⚠ No H1 found" : m.headings.h1 > 1 ? "⚠ Multiple H1s" : "",
    },
    {
      label: "CTAs",
      value: m.cta_count,
      detail: m.cta_examples.length ? m.cta_examples.slice(0, 3).join(", ") : "None detected",
    },
    {
      label: "Links",
      value: `${m.links.internal} internal · ${m.links.external} external`,
    },
    {
      label: "Images",
      value: m.images.total,
      detail: `${m.images.missing_alt} missing alt (${m.images.missing_alt_percent}%)`,
    },
    {
      label: "Meta Title",
      value: m.meta.title_length ? `${m.meta.title_length} chars` : "Missing",
      detail: truncate(m.meta.title, 60),
    },
    {
      label: "Meta Description",
      value: m.meta.description_length ? `${m.meta.description_length} chars` : "Missing",
      detail: truncate(m.meta.description, 80),
    },
  ];

  return cards
    .map(
      (c) => `
    <div class="metric-card">
      <div class="label">${c.label}</div>
      <div class="value">${c.value}</div>
      ${c.detail ? `<div class="detail">${escapeHtml(c.detail)}</div>` : ""}
    </div>`
    )
    .join("");
}

function buildInsightsHtml(insights) {
  return insights
    .map((ins) => {
      const ratingClass = `rating-${ins.rating}`;
      const evidence = (ins.evidence || [])
        .map((e) => `<li>${escapeHtml(e)}</li>`)
        .join("");
      return `
      <div class="insight-card">
        <div class="insight-header">
          <h3>${escapeHtml(ins.category)}</h3>
          <span class="rating ${ratingClass}">${ins.rating.replace(/_/g, " ")}</span>
        </div>
        <p>${escapeHtml(ins.summary)}</p>
        ${evidence ? `<ul class="evidence">${evidence}</ul>` : ""}
      </div>`;
    })
    .join("");
}

function buildRecsHtml(recs) {
  const sorted = [...recs].sort((a, b) => a.priority - b.priority);
  return sorted
    .map(
      (r) => `
    <li>
      <div class="rec-title">#${r.priority} — ${escapeHtml(r.title)}</div>
      <div class="rec-action">${escapeHtml(r.action)}</div>
      <div class="rec-reasoning">${escapeHtml(r.reasoning)}</div>
      <div class="rec-refs">Based on: ${escapeHtml((r.metric_references || []).join("; "))}</div>
    </li>`
    )
    .join("");
}

function truncate(str, len) {
  if (!str) return "—";
  return str.length > len ? str.slice(0, len) + "…" : str;
}

function escapeHtml(str) {
  if (!str) return "";
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}
