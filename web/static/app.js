(() => {
  const statusClass = (status) => {
    if (!status) return "down";
    return String(status).toLowerCase();
  };

  const formatAgo = (iso) => {
    if (!iso) return "never";
    const ts = Date.parse(iso);
    if (Number.isNaN(ts)) return iso;
    const sec = Math.max(0, Math.round((Date.now() - ts) / 1000));
    if (sec < 60) return `${sec} sec ago`;
    const min = Math.round(sec / 60);
    if (min < 60) return `${min} min ago`;
    const hrs = Math.round(min / 60);
    return `${hrs} h ago`;
  };

  const formatClock = (iso) => {
    if (!iso) return "-";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  };

  const dayKey = (iso) => {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "unknown";
    return d.toISOString().slice(0, 10);
  };

  const dayLabel = (key) => {
    const today = new Date();
    const todayKey = today.toISOString().slice(0, 10);
    const y = new Date(today);
    y.setUTCDate(y.getUTCDate() - 1);
    const yKey = y.toISOString().slice(0, 10);
    const pretty = key.slice(8, 10) + "." + key.slice(5, 7);
    if (key === todayKey) return `Сегодня ${pretty}`;
    if (key === yKey) return `Вчера ${pretty}`;
    return pretty;
  };

  const groupEventsByDay = (events) => {
    const map = new Map();
    for (const ev of events || []) {
      const key = dayKey(ev.ts);
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(ev);
    }
    return [...map.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1));
  };

  const pill = (status) => {
    const s = status || "DOWN";
    return `<span class="pill ${statusClass(s)}">${s}</span>`;
  };

  const sparkHtml = (spark) => {
    if (!spark || !spark.length) {
      return '<div class="spark" aria-hidden="true"></div>';
    }
    const vals = spark.map((x) => Number(x.latency_ms) || 0);
    const max = Math.max(...vals, 1);
    return `<div class="spark" aria-hidden="true">${spark
      .map((x) => {
        const h = Math.max(12, Math.round((100 * (Number(x.latency_ms) || 0)) / max));
        let cls = "";
        if (x.status === "DOWN") cls = "bad";
        else if (x.status === "SLOW") cls = "warn";
        return `<i class="${cls}" style="height:${h}%"></i>`;
      })
      .join("")}</div>`;
  };

  const historyHtml = (events) => {
    const groups = groupEventsByDay(events);
    if (!groups.length) {
      return `<p class="history-note">Событий смены статуса пока нет.</p>`;
    }
    const blocks = groups
      .map(([key, list], idx) => {
        const items = list
          .map((ev) => {
            const when = new Date(ev.ts).toLocaleTimeString("ru-RU", {
              hour: "2-digit",
              minute: "2-digit",
            });
            const oldPart = ev.old_status
              ? `${pill(ev.old_status)}<span class="arrow">→</span>${pill(ev.new_status)}`
              : `${pill(ev.new_status)}<span class="arrow">start</span>`;
            return `<li>
              <span class="when">${when}</span>
              <span class="change">${oldPart}</span>
              <span class="detail">${ev.detail || "-"}</span>
            </li>`;
          })
          .join("");
        return `<div class="day-group${idx === 0 ? " active" : ""}">
          <button type="button" class="day-label">${dayLabel(key)}</button>
          <div class="day-body"><div class="day-body-inner"><ul class="history-list">${items}</ul></div></div>
        </div>`;
      })
      .join("");
    return `<p class="history-note">Пишем событие только при смене статуса.</p>
      <div class="history-scroll">${blocks}</div>`;
  };

  const cardHtml = (site) => {
    const status = site.status || "DOWN";
    const http = site.http_code != null ? String(site.http_code) : "-";
    const latency = site.latency_ms != null ? `${site.latency_ms} ms` : "-";
    const uptime = site.uptime_24h != null ? `${site.uptime_24h}%` : "-";
    const nEvents = (site.events || []).length;
    return `<article class="card" data-site-id="${site.id}">
      <div class="card-head">
        <div>
          <h2>${escapeHtml(site.name)}</h2>
          <p class="url">${escapeHtml(site.url)}</p>
        </div>
        <div class="card-actions">
          <span class="badge ${statusClass(status)}">${status}</span>
          <button type="button" class="btn-delete" title="Удалить сайт" aria-label="Удалить сайт">✕</button>
        </div>
      </div>
      ${sparkHtml(site.spark)}
      <div class="meta">
        <div><span class="k">HTTP</span><span class="v">${http}</span></div>
        <div><span class="k">Latency</span><span class="v">${latency}</span></div>
        <div><span class="k">Last check</span><span class="v">${formatAgo(site.checked_at)}</span></div>
        <div><span class="k">Uptime 24h</span><span class="v">${uptime}</span></div>
      </div>
      <button type="button" class="history-toggle" aria-expanded="false">
        <span>История изменений (${nEvents})</span><span class="chev">v</span>
      </button>
      <div class="history">
        <div class="history-inner">${historyHtml(site.events)}</div>
      </div>
    </article>`;
  };

  const escapeHtml = (value) =>
    String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    return data;
  }

  function renderDashboard(payload) {
    const summary = payload.summary || {};
    document.getElementById("statSites").textContent = summary.sites ?? "-";
    document.getElementById("statUp").textContent = summary.up ?? "-";
    document.getElementById("statSlow").textContent = summary.slow ?? "-";
    document.getElementById("statDown").textContent = summary.down ?? "-";

    const intervalMin = Math.round((payload.interval_sec || 300) / 60);
    document.getElementById("subtitle").textContent =
      `Мониторинг сайтов, проверка каждые ${intervalMin} мин, обновлено ${formatClock(payload.server_time)}`;

    const grid = document.getElementById("sitesGrid");
    grid.innerHTML = (payload.sites || []).map(cardHtml).join("") ||
      '<p class="history-note">Сайтов пока нет. Добавьте первый через + Add website.</p>';
  }

  const chartRegistry = new Map();

  function destroyCharts() {
    for (const chart of chartRegistry.values()) chart.destroy();
    chartRegistry.clear();
  }

  function renderGraphs(payload) {
    const root = document.getElementById("graphsLayout");
    destroyCharts();
    const sites = payload.sites || [];
    if (!sites.length) {
      root.innerHTML = '<p class="history-note">Нет данных для графиков.</p>';
      return;
    }
    root.innerHTML = sites
      .map(
        (site) => `<article class="graph-card">
        <h2>${escapeHtml(site.name)}</h2>
        <p class="url">${escapeHtml(site.url)}</p>
        <canvas id="chart-${site.id}" height="220"></canvas>
      </article>`
      )
      .join("");

    for (const site of sites) {
      const labels = (site.checks || []).map((c) =>
        new Date(c.checked_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })
      );
      const values = (site.checks || []).map((c) =>
        c.latency_ms == null ? null : Number(c.latency_ms)
      );
      const colors = (site.checks || []).map((c) => {
        if (c.status === "DOWN") return "#ff5c6a";
        if (c.status === "SLOW") return "#f0b429";
        return "#3ddc97";
      });
      const ctx = document.getElementById(`chart-${site.id}`);
      if (!ctx || typeof Chart === "undefined") continue;
      const chart = new Chart(ctx, {
        type: "line",
        data: {
          labels,
          datasets: [
            {
              label: "Latency, ms",
              data: values,
              borderColor: "#7ee0ff",
              backgroundColor: "rgba(126, 224, 255, 0.12)",
              pointBackgroundColor: colors,
              pointBorderColor: colors,
              tension: 0.25,
              spanGaps: true,
            },
          ],
        },
        options: {
          responsive: true,
          plugins: {
            legend: { display: false },
          },
          scales: {
            x: {
              ticks: { color: "#8b97a5", maxRotation: 0, autoSkip: true, maxTicksLimit: 8 },
              grid: { color: "rgba(42,50,60,0.6)" },
            },
            y: {
              beginAtZero: true,
              ticks: { color: "#8b97a5" },
              grid: { color: "rgba(42,50,60,0.6)" },
            },
          },
        },
      });
      chartRegistry.set(site.id, chart);
    }
  }

  function bindDashboardEvents() {
    const grid = document.getElementById("sitesGrid");
    grid.onclick = async (ev) => {
      const delBtn = ev.target.closest(".btn-delete");
      if (delBtn) {
        const card = delBtn.closest(".card");
        const siteId = card?.dataset.siteId;
        const name = card?.querySelector("h2")?.textContent || "сайт";
        if (!siteId) return;
        if (!confirm(`Удалить «${name}»?`)) return;
        delBtn.disabled = true;
        try {
          const data = await api(`/api/sites/${siteId}`, { method: "DELETE" });
          renderDashboard(data.dashboard);
          const graphsActive = document.getElementById("view-graphs").classList.contains("active");
          if (graphsActive) {
            const g = await api("/api/graphs");
            renderGraphs(g);
          }
        } catch (e) {
          alert(e.message || String(e));
          delBtn.disabled = false;
        }
        return;
      }
      const toggle = ev.target.closest(".history-toggle");
      if (toggle) {
        const card = toggle.closest(".card");
        const open = card.classList.toggle("open");
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
        return;
      }
      const dayBtn = ev.target.closest(".day-label");
      if (dayBtn) {
        const group = dayBtn.closest(".day-group");
        const scroll = dayBtn.closest(".history-scroll");
        scroll.querySelectorAll(".day-group").forEach((g) => g.classList.remove("active"));
        group.classList.add("active");
      }
    };
  }

  function setupTabs() {
    const buttons = document.querySelectorAll(".nav-tabs button");
    buttons.forEach((btn) => {
      btn.addEventListener("click", async () => {
        buttons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
        document.getElementById(`view-${btn.dataset.view}`).classList.add("active");
        if (btn.dataset.view === "graphs") {
          const data = await api("/api/graphs");
          renderGraphs(data);
        }
      });
    });
  }

  function setupModal() {
    const modal = document.getElementById("modalAdd");
    const open = () => {
      modal.classList.add("open");
      modal.setAttribute("aria-hidden", "false");
      document.getElementById("addError").textContent = "";
      document.getElementById("inputUrl").focus();
    };
    const close = () => {
      modal.classList.remove("open");
      modal.setAttribute("aria-hidden", "true");
    };

    document.getElementById("btnAdd").addEventListener("click", open);
    document.getElementById("btnCancelAdd").addEventListener("click", close);
    modal.addEventListener("click", (ev) => {
      if (ev.target === modal) close();
    });

    document.getElementById("btnSaveAdd").addEventListener("click", async () => {
      const name = document.getElementById("inputName").value.trim();
      const url = document.getElementById("inputUrl").value.trim();
      const err = document.getElementById("addError");
      err.textContent = "";
      try {
        const data = await api("/api/sites", {
          method: "POST",
          body: JSON.stringify({ name, url }),
        });
        renderDashboard(data.dashboard);
        close();
        document.getElementById("inputName").value = "";
        document.getElementById("inputUrl").value = "";
      } catch (e) {
        err.textContent = e.message || String(e);
      }
    });
  }

  function setupCheckNow() {
    const btn = document.getElementById("btnCheck");
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "Checking…";
      try {
        const data = await api("/api/check-now", { method: "POST", body: "{}" });
        renderDashboard(data.dashboard);
        const graphsActive = document.getElementById("view-graphs").classList.contains("active");
        if (graphsActive) {
          const g = await api("/api/graphs");
          renderGraphs(g);
        }
      } catch (e) {
        alert(e.message || String(e));
      } finally {
        btn.disabled = false;
        btn.textContent = "Check now";
      }
    });
  }

  function runSplash() {
    const splash = document.getElementById("splash");
    const app = document.getElementById("app");
    const logoEl = document.getElementById("decodeLogo");
    const tagEl = document.getElementById("splashTag");
    const barEl = document.getElementById("splashBar");
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const TARGET = "HealthDash";
    const ACCENT_FROM = 6;
    const GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#%$<>/\\|";

    const reveal = () => {
      splash.classList.add("hide");
      app.classList.add("show");
    };

    if (reduce) {
      logoEl.textContent = TARGET;
      reveal();
      return;
    }

    const SCRAMBLE_EVERY_MS = 45;
    const LOCK_START_MS = 320;
    const LOCK_STEP_MS = 110;
    const chars = TARGET.split("").map((finalChar, index) => {
      const span = document.createElement("span");
      span.className = "ch";
      span.textContent = GLYPHS[Math.floor(Math.random() * GLYPHS.length)];
      logoEl.appendChild(span);
      return {
        el: span,
        finalChar,
        accent: index >= ACCENT_FROM,
        locked: false,
        lockAt: LOCK_START_MS + index * LOCK_STEP_MS,
      };
    });

    const startedAt = performance.now();
    let lastScrambleAt = 0;
    const tick = (now) => {
      const elapsed = now - startedAt;
      let allLocked = true;
      if (now - lastScrambleAt >= SCRAMBLE_EVERY_MS) {
        lastScrambleAt = now;
        for (const ch of chars) {
          if (!ch.locked) {
            ch.el.textContent = GLYPHS[Math.floor(Math.random() * GLYPHS.length)];
          }
        }
      }
      for (const ch of chars) {
        if (!ch.locked && elapsed >= ch.lockAt) {
          ch.locked = true;
          ch.el.textContent = ch.finalChar;
          ch.el.classList.add("locked");
          if (ch.accent) ch.el.classList.add("accent");
        }
        if (!ch.locked) allLocked = false;
      }
      if (allLocked) {
        tagEl.classList.add("show");
        barEl.classList.add("show");
        setTimeout(reveal, 420);
        return;
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  async function boot() {
    setupTabs();
    setupModal();
    setupCheckNow();
    bindDashboardEvents();
    runSplash();
    try {
      const data = await api("/api/dashboard");
      renderDashboard(data);
    } catch (e) {
      document.getElementById("subtitle").textContent =
        `Ошибка загрузки API: ${e.message}`;
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
