/*
 * Local News & Alerts card – shows every Local News sensor as a table.
 *
 * type: custom:local-news-card
 * title: Local                 # optional, defaults to the device name
 * device_id: abc123            # optional, pick a postcode if you have several
 * sections: [weather_warnings, flood_warnings, travel, events, news]  # optional: order / which
 * max_rows: 5                  # optional, rows per table
 * hide_empty: false            # optional, hide sections with nothing in them
 */
const CARD_VERSION = "0.2.0";

const esc = (v) =>
  v === null || v === undefined
    ? ""
    : String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const safeUrl = (u) => (typeof u === "string" && /^https?:\/\//i.test(u) ? u : null);

const link = (text, url) => {
  const u = safeUrl(url);
  return u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text);
};

const cap = (s) => (s ? String(s).charAt(0).toUpperCase() + String(s).slice(1) : "");

const badge = (text, colour) =>
  text ? `<span class="badge" style="--badge:${colour || "var(--secondary-text-color)"}">${esc(text)}</span>` : "";

const ago = (iso) => {
  if (!iso) return "";
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return "";
  const mins = Math.round((Date.now() - t) / 60000);
  if (mins < 1) return "now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
};

const eventDate = (date, time, lang) => {
  if (!date) return "";
  const d = new Date(`${date}T${time || "00:00"}`);
  if (Number.isNaN(d.getTime())) return esc(date);
  const day = d.toLocaleDateString(lang || undefined, { weekday: "short", day: "numeric", month: "short" });
  return `${esc(day)}${time ? `<div class="sub">${esc(time)}</div>` : ""}`;
};

const km = (v) => (v || v === 0 ? `${Number(v).toFixed(1)} km` : "");

const LEVEL = { yellow: "#f9c80e", amber: "#ff8c00", red: "#e53935" };
const FLOOD = { 1: "#e53935", 2: "#ff8c00", 3: "#f9c80e" };
const TRAVEL = {
  major: "#e53935", moderate: "#ff8c00", minor: "#f9c80e",
  "Severe Delays": "#e53935", Suspended: "#e53935", "Part Suspended": "#e53935",
  "Planned Closure": "#e53935", "Part Closure": "#ff8c00", "Minor Delays": "#f9c80e",
  "Reduced Service": "#ff8c00",
};

const SECTIONS = {
  weather_warnings: {
    title: "Weather warnings", icon: "mdi:weather-lightning-rainy", attr: "warnings",
    empty: "No weather warnings",
    cols: [
      { h: "Level", r: (i) => badge(cap(i.level), LEVEL[i.level]) },
      { h: "Warning", r: (i) => link(cap(i.type) || i.title, i.link) },
      { h: "Issued", r: (i) => ago(i.published), cls: "nowrap opt" },
    ],
  },
  flood_warnings: {
    title: "Flood warnings", icon: "mdi:home-flood", attr: "warnings",
    empty: "No flood warnings",
    cols: [
      { h: "Severity", r: (i) => badge(i.severity, FLOOD[i.severity_level]) },
      { h: "Area", r: (i) => link(i.area || i.title, i.link) },
      { h: "River / sea", r: (i) => esc(i.river_or_sea), cls: "opt" },
      { h: "Raised", r: (i) => ago(i.raised), cls: "nowrap" },
    ],
  },
  travel: {
    title: "Travel disruption", icon: "mdi:car-emergency", attr: "disruptions",
    empty: "No disruption reported",
    cols: [
      {
        h: "Type",
        r: (i) => `<ha-icon class="kind" icon="${i.kind === "rail" ? "mdi:train" : "mdi:car"}"></ha-icon>${esc(cap(i.category))}`,
        cls: "nowrap",
      },
      {
        h: "Where",
        r: (i) => {
          let where = i.title || "";
          if (i.kind === "rail") where = where.split(":")[0];
          else if (i.category && where.startsWith(i.category)) where = where.slice(i.category.length).replace(/^ on /, "");
          const desc = i.description && i.description !== where ? `<div class="sub">${esc(i.description)}</div>` : "";
          return `${esc(where || i.title)}${desc}`;
        },
      },
      {
        h: "Impact",
        r: (i) => {
          const sev = i.severity && i.severity !== "unknown" && i.severity !== "undefined" ? badge(cap(i.severity), TRAVEL[i.severity]) : "";
          const delay = i.delay_minutes ? `<div class="sub">+${esc(i.delay_minutes)} min</div>` : "";
          return sev + delay;
        },
        cls: "nowrap",
      },
      { h: "Dist", r: (i) => km(i.distance_km), cls: "nowrap opt num" },
    ],
  },
  events: {
    title: "Events", icon: "mdi:calendar-star", attr: "events",
    empty: "No upcoming events",
    cols: [
      { h: "Date", r: (i, hass) => eventDate(i.date, i.time, hass?.locale?.language), cls: "nowrap" },
      {
        h: "Event",
        r: (i) => `${link(i.title, i.link)}${i.genre || i.category ? `<div class="sub">${esc(i.genre || i.category)}</div>` : ""}`,
      },
      { h: "Venue", r: (i) => `${esc(i.venue)}${i.town ? `<div class="sub">${esc(i.town)}</div>` : ""}`, cls: "opt" },
      { h: "Dist", r: (i) => km(i.distance_km), cls: "nowrap opt num" },
    ],
  },
  news: {
    title: "News", icon: "mdi:newspaper-variant-outline", attr: "articles",
    empty: "No recent news",
    cols: [
      { h: "Headline", r: (i) => link(i.title, i.link) },
      { h: "Source", r: (i) => esc(i.source), cls: "opt" },
      { h: "Age", r: (i) => ago(i.published), cls: "nowrap" },
    ],
  },
};
const DEFAULT_ORDER = ["weather_warnings", "flood_warnings", "travel", "events", "news"];

// work out which section a Local News sensor is, from its attributes
const kindOf = (attrs) => {
  if ("articles" in attrs) return "news";
  if ("disruptions" in attrs) return "travel";
  if ("events" in attrs) return "events";
  if ("highest_level" in attrs) return "weather_warnings";
  if ("most_severe" in attrs) return "flood_warnings";
  return null;
};

const STYLE = `
  ha-card { display: block; container-type: inline-size; overflow: hidden; }
  .header { display:flex; align-items:baseline; justify-content:space-between; gap:8px; padding:16px 16px 4px; }
  .header .name { font-size: var(--ha-card-header-font-size, 24px); color: var(--ha-card-header-color, var(--primary-text-color)); }
  .header .updated { font-size: 12px; color: var(--secondary-text-color); }
  section { padding: 8px 16px 4px; }
  section + section { border-top: 1px solid var(--divider-color); }
  h3 { display:flex; align-items:center; gap:8px; margin: 4px 0 6px; font-size: 15px; font-weight: 500; cursor: pointer; color: var(--primary-text-color); }
  h3 ha-icon { --mdc-icon-size: 20px; color: var(--state-icon-color, var(--primary-color)); }
  h3 .count { margin-left:auto; min-width:22px; padding:0 7px; border-radius:11px; text-align:center; font-size:12px; line-height:22px;
              background: var(--secondary-background-color); color: var(--secondary-text-color); }
  h3 .count.alert { background: var(--error-color, #db4437); color: #fff; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th { text-align:left; font-weight:500; font-size:11px; text-transform:uppercase; letter-spacing:.04em;
       color: var(--secondary-text-color); padding: 4px 6px; border-bottom: 1px solid var(--divider-color); }
  td { padding: 6px; vertical-align: top; border-bottom: 1px solid var(--divider-color); color: var(--primary-text-color); }
  tr:last-child td { border-bottom: none; }
  tbody tr:nth-child(even) td { background: var(--table-row-alternative-background-color, rgba(127,127,127,.05)); }
  td a { color: var(--primary-color); text-decoration: none; }
  td a:hover { text-decoration: underline; }
  .sub { font-size: 11px; color: var(--secondary-text-color); margin-top: 2px; }
  .nowrap { white-space: nowrap; }
  .num { text-align: right; }
  .badge { display:inline-block; padding: 1px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; white-space: nowrap;
           color: #000; background: var(--badge); }
  .kind { --mdc-icon-size: 16px; margin-right: 4px; color: var(--secondary-text-color); vertical-align: -3px; }
  .empty { display:flex; align-items:center; gap:6px; font-size:13px; color: var(--secondary-text-color); padding: 2px 0 8px; }
  .empty ha-icon { --mdc-icon-size: 18px; color: var(--success-color, #43a047); }
  .more { font-size: 12px; color: var(--secondary-text-color); padding: 4px 6px 8px; cursor: pointer; }
  .error { font-size: 12px; color: var(--warning-color, #ff9800); padding: 0 0 6px; }
  .none { padding: 16px; color: var(--secondary-text-color); }
  @container (max-width: 420px) { .opt { display: none; } }
`;

class LocalNewsCard extends HTMLElement {
  setConfig(config) {
    if (config.sections && !Array.isArray(config.sections)) throw new Error("sections must be a list");
    for (const s of config.sections || []) {
      if (!SECTIONS[s]) throw new Error(`Unknown section '${s}'. Use: ${DEFAULT_ORDER.join(", ")}`);
    }
    this._config = { max_rows: 5, hide_empty: false, ...config };
    this._sig = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const ents = this._findEntities();
    const sig = ents.map((e) => hass.states[e.entity_id]).concat([hass.themes?.darkMode]);
    if (this._sig && sig.length === this._sig.length && sig.every((s, i) => s === this._sig[i])) return;
    this._sig = sig;
    this._render(ents);
  }

  _findEntities() {
    const hass = this._hass;
    const reg = hass.entities || {};
    const found = [];
    for (const [eid, entry] of Object.entries(reg)) {
      if (entry.platform !== "local_news") continue;
      const st = hass.states[eid];
      if (!st) continue;
      if (this._config.device_id && entry.device_id !== this._config.device_id) continue;
      const kind = kindOf(st.attributes);
      if (kind) found.push({ entity_id: eid, device_id: entry.device_id, kind });
    }
    if (!this._config.device_id && found.length) {
      // several postcodes and none chosen -> use the first device
      const first = found.map((f) => f.device_id).sort()[0];
      return found.filter((f) => f.device_id === first);
    }
    return found;
  }

  _moreInfo(entityId) {
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }

  _render(ents = this._findEntities()) {
    if (!this.shadowRoot || !this._hass) return;
    const hass = this._hass;
    const cfg = this._config;
    const byKind = Object.fromEntries(ents.map((e) => [e.kind, e]));
    const deviceId = ents[0]?.device_id;
    const deviceName = deviceId && hass.devices?.[deviceId]?.name;
    const title = cfg.title ?? deviceName ?? "Local News & Alerts";

    let updated = "";
    let html = "";
    if (!ents.length) {
      html = `<div class="none">No Local News & Alerts sensors found. Add the integration first.</div>`;
    }

    for (const kind of cfg.sections || DEFAULT_ORDER) {
      const ent = byKind[kind];
      if (!ent) continue;
      const def = SECTIONS[kind];
      const st = hass.states[ent.entity_id];
      const items = Array.isArray(st.attributes[def.attr]) ? st.attributes[def.attr] : [];
      updated = updated || st.attributes.last_updated;
      if (cfg.hide_empty && !items.length) continue;

      const isAlert = items.length && kind !== "news" && kind !== "events";
      const err = st.attributes.source_error ? `<div class="error">⚠ Couldn't update: ${esc(st.attributes.source_error)}</div>` : "";
      const rows = items.slice(0, cfg.max_rows);
      const body = items.length
        ? `<table><thead><tr>${def.cols.map((c) => `<th class="${c.cls || ""}">${c.h}</th>`).join("")}</tr></thead>
           <tbody>${rows.map((i) => `<tr>${def.cols.map((c) => `<td class="${c.cls || ""}">${c.r(i, hass)}</td>`).join("")}</tr>`).join("")}</tbody></table>
           ${items.length > rows.length ? `<div class="more" data-entity="${esc(ent.entity_id)}">+ ${items.length - rows.length} more…</div>` : ""}`
        : `<div class="empty"><ha-icon icon="mdi:check-circle-outline"></ha-icon>${def.empty}</div>`;

      html += `<section>
        <h3 data-entity="${esc(ent.entity_id)}"><ha-icon icon="${def.icon}"></ha-icon>${def.title}
          <span class="count ${isAlert ? "alert" : ""}">${items.length}</span></h3>
        ${err}${body}</section>`;
    }

    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <ha-card>
        ${title ? `<div class="header"><span class="name">${esc(title)}</span>${updated ? `<span class="updated">Updated ${esc(ago(updated))}</span>` : ""}</div>` : ""}
        ${html}
      </ha-card>`;
    this.shadowRoot.querySelectorAll("[data-entity]").forEach((el) =>
      el.addEventListener("click", () => this._moreInfo(el.dataset.entity))
    );
  }

  getCardSize() {
    return 2 + 2 * (this._config?.sections || DEFAULT_ORDER).length;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  static getStubConfig() {
    return { max_rows: 5 };
  }
}

if (!customElements.get("local-news-card")) {
  customElements.define("local-news-card", LocalNewsCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "local-news-card",
    name: "Local News & Alerts",
    description: "Weather and flood warnings, travel disruption, events and local news in tables.",
    preview: true,
    documentationURL: "https://github.com/johnradford49/ha-local-news",
  });
  console.info(`%c LOCAL-NEWS-CARD %c v${CARD_VERSION} `, "background:#03a9f4;color:#fff", "");
}
