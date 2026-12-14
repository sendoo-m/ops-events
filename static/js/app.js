/* Ops Events — UI behaviour (theme, sidebar, toasts, HTMX glue, charts). */
(function () {
  "use strict";

  const root = document.documentElement;
  const csrf = () => document.querySelector('meta[name="csrf-token"]')?.content || "";
  const isRTL = () => root.dir === "rtl";

  /* ---------------- Theme ---------------- */
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  function resolvedTheme(choice) {
    return choice === "auto" ? (media.matches ? "dark" : "light") : choice;
  }
  function applyTheme(choice) {
    root.dataset.themeChoice = choice;
    root.setAttribute("data-bs-theme", resolvedTheme(choice));
    document.querySelectorAll("[data-theme-option]").forEach((el) => {
      el.classList.toggle("active", el.dataset.themeOption === choice);
    });
    document.querySelectorAll("[data-theme-icon]").forEach((el) => {
      const t = resolvedTheme(choice);
      el.className = "bi " + (choice === "auto" ? "bi-circle-half" : t === "dark" ? "bi-moon-stars" : "bi-sun");
    });
    document.querySelectorAll("img[data-logo-light]").forEach((img) => {
      const dark = img.dataset.logoDark;
      img.src = resolvedTheme(choice) === "dark" && dark ? dark : img.dataset.logoLight;
    });
    window.dispatchEvent(new CustomEvent("ops:theme", { detail: resolvedTheme(choice) }));
  }
  media.addEventListener?.("change", () => {
    if ((root.dataset.themeChoice || "auto") === "auto") applyTheme("auto");
  });
  document.addEventListener("click", (e) => {
    const opt = e.target.closest("[data-theme-option]");
    if (!opt) return;
    e.preventDefault();
    const choice = opt.dataset.themeOption;
    applyTheme(choice);
    const body = new URLSearchParams({ theme: choice });
    fetch(root.dataset.themeUrl, {
      method: "POST",
      headers: { "X-CSRFToken": csrf(), "Content-Type": "application/x-www-form-urlencoded" },
      body,
    }).catch(() => {});
  });

  /* ---------------- Sidebar (mobile) ---------------- */
  document.addEventListener("click", (e) => {
    const sidebar = document.querySelector(".app-sidebar");
    const backdrop = document.querySelector(".sidebar-backdrop");
    if (!sidebar) return;
    if (e.target.closest("[data-sidebar-toggle]")) {
      sidebar.classList.toggle("show");
      backdrop?.classList.toggle("show");
    } else if (e.target.closest(".sidebar-backdrop")) {
      sidebar.classList.remove("show");
      backdrop?.classList.remove("show");
    }
  });

  /* ---------------- Toasts ---------------- */
  const ICONS = { success: "check-circle-fill", danger: "x-octagon-fill", error: "x-octagon-fill", warning: "exclamation-triangle-fill", info: "info-circle-fill", debug: "info-circle-fill" };
  function toast(text, level = "info", timeout = 5000) {
    const stack = document.getElementById("toast-stack");
    if (!stack) return;
    const el = document.createElement("div");
    el.className = "ops-toast";
    el.dataset.level = level;
    el.setAttribute("role", level === "danger" || level === "error" ? "alert" : "status");
    el.innerHTML = `<i class="bi bi-${ICONS[level] || ICONS.info} toast-icon"></i><div class="toast-text"></div><button type="button" class="btn-close btn-close-sm" aria-label="Close"></button>`;
    el.querySelector(".toast-text").textContent = text;
    const close = () => { el.classList.add("hide"); setTimeout(() => el.remove(), 200); };
    el.querySelector("button").addEventListener("click", close);
    stack.appendChild(el);
    if (timeout && level !== "danger" && level !== "error") setTimeout(close, timeout);
  }
  window.opsToast = toast;
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("#server-messages [data-level]").forEach((m) => toast(m.textContent.trim(), m.dataset.level));
    applyTheme(root.dataset.themeChoice || "auto");
  });
  document.addEventListener("ops:messages", (e) => {
    const list = Array.isArray(e.detail) ? e.detail : e.detail?.value || [];
    list.forEach((m) => toast(m.text, m.level));
  });
  document.addEventListener("ops:saved", () => toast(root.dataset.savedText || "Saved", "success", 1800));

  /* ---------------- HTMX glue ---------------- */
  document.addEventListener("htmx:configRequest", (e) => {
    e.detail.headers["X-CSRFToken"] = csrf();
  });
  document.addEventListener("htmx:responseError", (e) => {
    const status = e.detail.xhr.status;
    toast(status === 403 ? root.dataset.forbiddenText : root.dataset.errorText, "danger");
  });
  document.addEventListener("htmx:sendError", () => toast(root.dataset.offlineText, "danger"));

  /* Confirm dialogs: <button data-confirm="…"> */
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-confirm]");
    if (btn && !window.confirm(btn.dataset.confirm)) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);

  /* Copy to clipboard: <button data-copy-target="#id"> or data-copy-url */
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-copy-target],[data-copy-url]");
    if (!btn) return;
    e.preventDefault();
    try {
      let text;
      if (btn.dataset.copyUrl) {
        const res = await fetch(btn.dataset.copyUrl, { credentials: "same-origin" });
        text = await res.text();
      } else {
        const t = document.querySelector(btn.dataset.copyTarget);
        text = t.value ?? t.textContent;
      }
      await navigator.clipboard.writeText(text);
      toast(root.dataset.copiedText || "Copied", "success", 2000);
    } catch (err) {
      toast(root.dataset.errorText, "danger");
    }
  });

  /* Auto-submit filter forms (debounced for text inputs) */
  document.addEventListener("change", (e) => {
    const form = e.target.closest("form[data-autosubmit]");
    if (form && e.target.type !== "text" && e.target.type !== "search") form.requestSubmit();
  });

  /* ---------------- Charts (ECharts) ---------------- */
  const charts = new Set();
  function palette() {
    const s = getComputedStyle(root);
    const v = (n) => s.getPropertyValue(n).trim();
    return { text: v("--ops-text"), muted: v("--ops-muted"), border: v("--ops-border"), surface: v("--ops-surface"), brand: v("--ops-brand"), success: v("--ops-success"), warning: v("--ops-warning"), danger: v("--ops-danger"), info: v("--ops-info"), surface2: v("--ops-surface-2") };
  }
  function baseOption(p) {
    return {
      backgroundColor: "transparent",
      textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: p.text },
      grid: { top: 40, bottom: 30, left: 12, right: 12, containLabel: true },
      tooltip: { trigger: "axis", backgroundColor: p.surface, borderColor: p.border, textStyle: { color: p.text } },
      legend: { top: 0, textStyle: { color: p.muted }, icon: "roundRect" },
    };
  }
  function axis(p, data, extra = {}) {
    return Object.assign({ type: "category", data, axisLine: { lineStyle: { color: p.border } }, axisLabel: { color: p.muted }, axisTick: { show: false } }, extra);
  }
  function valueAxis(p, extra = {}) {
    return Object.assign({ type: "value", splitLine: { lineStyle: { color: p.border, type: "dashed" } }, axisLabel: { color: p.muted } }, extra);
  }

  const BUILDERS = {
    trend(d, p, L) {
      return Object.assign(baseOption(p), {
        xAxis: axis(p, d.labels, { inverse: isRTL() }),
        yAxis: [valueAxis(p, { position: isRTL() ? "right" : "left" }), valueAxis(p, { max: 100, axisLabel: { color: p.muted, formatter: "{value}%" }, splitLine: { show: false }, position: isRTL() ? "left" : "right" })],
        series: [
          { name: L.bookings, type: "bar", data: d.bookings, itemStyle: { color: p.brand, opacity: .35, borderRadius: [6, 6, 0, 0] }, barMaxWidth: 26 },
          { name: L.checked_in, type: "bar", data: d.checked_in, itemStyle: { color: p.brand, borderRadius: [6, 6, 0, 0] }, barMaxWidth: 26 },
          { name: L.rate, type: "line", yAxisIndex: 1, data: d.rate, smooth: true, symbolSize: 6, lineStyle: { width: 3, color: p.success }, itemStyle: { color: p.success }, connectNulls: true },
        ],
      });
    },
    projects(d, p, L) {
      return Object.assign(baseOption(p), {
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: p.surface, borderColor: p.border, textStyle: { color: p.text } },
        yAxis: axis(p, d.names, { inverse: true, position: isRTL() ? "right" : "left" }),
        xAxis: valueAxis(p, { inverse: isRTL() }),
        series: [
          { name: L.bookings, type: "bar", data: d.bookings, itemStyle: { color: p.brand, opacity: .35, borderRadius: 4 }, barMaxWidth: 14 },
          { name: L.checked_in, type: "bar", data: d.checked_in, itemStyle: { color: p.brand, borderRadius: 4 }, barMaxWidth: 14 },
        ],
      });
    },
    donut(d, p) {
      return {
        backgroundColor: "transparent",
        textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
        tooltip: { trigger: "item", backgroundColor: p.surface, borderColor: p.border, textStyle: { color: p.text }, formatter: "{b}: {c} ({d}%)" },
        legend: { bottom: 0, textStyle: { color: p.muted }, icon: "circle" },
        series: [{ type: "pie", radius: ["55%", "80%"], center: ["50%", "45%"], avoidLabelOverlap: true, itemStyle: { borderColor: p.surface, borderWidth: 3, borderRadius: 6 }, label: { show: false }, data: d }],
      };
    },
    hbar(d, p, L) {
      return Object.assign(baseOption(p), {
        legend: { show: false },
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: p.surface, borderColor: p.border, textStyle: { color: p.text } },
        yAxis: axis(p, d.names, { inverse: true, position: isRTL() ? "right" : "left" }),
        xAxis: valueAxis(p, { inverse: isRTL(), minInterval: 1 }),
        series: [{ name: L.occurrences, type: "bar", data: d.values, itemStyle: { color: p.warning, borderRadius: 4 }, barMaxWidth: 16 }],
      });
    },
    heatmap(d, p, L) {
      const hours = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, "0"));
      const max = Math.max(1, ...d.map((x) => x[2]));
      return {
        backgroundColor: "transparent",
        textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
        tooltip: { position: "top", backgroundColor: p.surface, borderColor: p.border, textStyle: { color: p.text }, formatter: (x) => `${L.weekdays[x.value[1]]} ${hours[x.value[0]]}:00 — ${x.value[2]}` },
        grid: { top: 10, bottom: 50, left: 10, right: 10, containLabel: true },
        xAxis: axis(p, hours, { splitArea: { show: false }, inverse: isRTL() }),
        yAxis: axis(p, L.weekdays, { splitArea: { show: false }, position: isRTL() ? "right" : "left" }),
        visualMap: { min: 0, max, calculable: false, orient: "horizontal", left: "center", bottom: 0, itemHeight: 120, textStyle: { color: p.muted }, inRange: { color: [p.surface2 || p.surface, p.warning, p.danger] } },
        series: [{ type: "heatmap", data: d, itemStyle: { borderColor: p.surface, borderWidth: 2, borderRadius: 3 } }],
      };
    },
  };

  function renderCharts(scope = document) {
    if (!window.echarts) return;
    const dataEl = document.getElementById("chart-data");
    if (!dataEl) return;
    const data = JSON.parse(dataEl.textContent);
    const p = palette();
    scope.querySelectorAll("[data-chart]").forEach((el) => {
      const [builder, key] = el.dataset.chart.split(":");
      const series = data[key || builder];
      const empty = !series || (Array.isArray(series) && !series.length) || (series.labels && !series.labels.length) || (series.names && !series.names.length);
      echarts.getInstanceByDom(el)?.dispose();
      if (empty) {
        el.innerHTML = `<div class="empty-state h-100 d-grid align-content-center"><i class="bi bi-bar-chart"></i>${data.labels.no_data}</div>`;
        return;
      }
      el.innerHTML = "";
      const chart = echarts.init(el, null, { renderer: "svg" });
      chart.setOption(BUILDERS[builder](series, p, data.labels));
      charts.add(chart);
    });
  }
  window.addEventListener("resize", () => charts.forEach((c) => !c.isDisposed() && c.resize()));
  window.addEventListener("ops:theme", () => renderCharts());
  document.addEventListener("DOMContentLoaded", () => renderCharts());
  document.addEventListener("htmx:afterSettle", (e) => renderCharts(e.target));
})();
