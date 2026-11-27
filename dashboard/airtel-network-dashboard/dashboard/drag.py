"""Draggable mascots (GSAP Draggable + InertiaPlugin, vendored in assets/js so it works offline).

Streamlit renders in React, so the mascots are plain <img> elements added to the page body by a small
script. The script runs in the main page (not the component iframe) so dragging works over the whole
screen. Positions are remembered in the browser (localStorage); double-click a mascot to reset it.
"""
import base64
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ASSETS = Path(__file__).resolve().parent / "assets"

# 3 mascots per tab = 6 draggable assets. dx/dy are the default offsets from the top-right corner.
MASCOTS = [
    {"id": "ov-wave",   "tab": "Overview", "img": "mascot_wave.png",   "h": 78, "dx": 22,  "dy": 38},
    {"id": "ov-phone",  "tab": "Overview", "img": "mascot_phone.png",  "h": 62, "dx": 110, "dy": 50},
    {"id": "ov-tablet", "tab": "Overview", "img": "mascot_tablet.png", "h": 62, "dx": 190, "dy": 50},
    {"id": "dt-wave",   "tab": "Detail",   "img": "mascot_wave.png",   "h": 78, "dx": 22,  "dy": 38},
    {"id": "dt-phone",  "tab": "Detail",   "img": "mascot_phone.png",  "h": 62, "dx": 110, "dy": 50},
    {"id": "dt-tablet", "tab": "Detail",   "img": "mascot_tablet.png", "h": 62, "dx": 190, "dy": 50},
]

LOGIC = r"""
(function () {
  var W = window, D = document;
  if (W.__airtelMascots) { return; }
  W.__airtelMascots = true;
  W.gsap.registerPlugin(W.Draggable, W.InertiaPlugin);
  var KEY = "airtel_mascots_v2";
  var saved = {};
  try { saved = JSON.parse(W.localStorage.getItem(KEY) || "{}"); } catch (e) {}
  var items = [];

  function defaults(m) { return { x: W.innerWidth - m.dx - m.h * 0.7, y: m.dy }; }
  function clamp(m, p) {
    return { x: Math.max(0, Math.min(p.x, W.innerWidth - m.h * 0.7)),
             y: Math.max(0, Math.min(p.y, W.innerHeight - m.h)) };
  }
  function bounds(m) { return { minX: 0, maxX: W.innerWidth - m.h * 0.7, minY: 0, maxY: W.innerHeight - m.h }; }
  function store() {
    var out = {};
    items.forEach(function (it) { out[it.m.id] = { x: W.gsap.getProperty(it.el, "x"), y: W.gsap.getProperty(it.el, "y") }; });
    try { W.localStorage.setItem(KEY, JSON.stringify(out)); } catch (e) {}
  }

  MASCOTS.forEach(function (m) {
    var el = D.createElement("img");
    el.id = "mascot-" + m.id; el.src = IMGS[m.img]; el.alt = ""; el.draggable = false;
    el.title = "Drag me anywhere (double-click to reset)";
    el.style.cssText = "position:fixed;left:0;top:0;height:" + m.h + "px;z-index:2147483000;cursor:grab;" +
      "user-select:none;touch-action:none;display:none;filter:drop-shadow(0 3px 5px rgba(0,0,0,.25));";
    D.body.appendChild(el);
    var p = clamp(m, saved[m.id] || defaults(m));
    W.gsap.set(el, { x: p.x, y: p.y });
    var dr = W.Draggable.create(el, {
      type: "x,y", inertia: true, edgeResistance: 0.65, bounds: bounds(m), zIndexBoost: false,
      onPress: function () { el.style.cursor = "grabbing"; },
      onRelease: function () { el.style.cursor = "grab"; },
      onDragEnd: store, onThrowComplete: store
    })[0];
    el.addEventListener("dblclick", function () {
      var d = defaults(m);
      W.gsap.to(el, { x: d.x, y: d.y, duration: 0.5, ease: "power2.inOut", onComplete: store });
    });
    items.push({ m: m, el: el, dr: dr });
  });

  function sync() {
    var t = D.querySelector('[data-baseweb="tab"][aria-selected="true"], [role="tab"][aria-selected="true"]');
    var name = t ? (t.textContent || "").trim() : "Overview";
    items.forEach(function (it) { it.el.style.display = (it.m.tab === name) ? "block" : "none"; });
  }
  setInterval(sync, 200); sync();
  W.addEventListener("resize", function () {
    items.forEach(function (it) {
      it.dr.applyBounds(bounds(it.m));
      var p = clamp(it.m, { x: W.gsap.getProperty(it.el, "x"), y: W.gsap.getProperty(it.el, "y") });
      W.gsap.set(it.el, { x: p.x, y: p.y });
    });
  });
})();
"""


def _safe(js: str) -> str:
    return js.replace("</", "<\\/")


def inject_draggable_mascots() -> None:
    """Add the six draggable mascots to the page (idempotent across Streamlit reruns)."""
    libs = [(ASSETS / "js" / f).read_text(encoding="utf-8")
            for f in ("gsap.min.js", "Draggable.min.js", "InertiaPlugin.min.js")]
    imgs = {m["img"]: "data:image/png;base64," + base64.b64encode((ASSETS / m["img"]).read_bytes()).decode()
            for m in MASCOTS}
    logic = f"var MASCOTS={json.dumps(MASCOTS)};var IMGS={json.dumps(imgs)};" + LOGIC
    html = f"""<script>
(function () {{
  var P = window.parent, D = P.document;
  var LIBS = {_safe(json.dumps(libs))};
  var LOGIC = {_safe(json.dumps(logic))};
  function add(src) {{ var s = D.createElement("script"); s.textContent = src; D.head.appendChild(s); }}
  if (!P.gsap) {{ LIBS.forEach(add); }}
  if (!P.__airtelMascots) {{ add(LOGIC); }}
}})();
</script>"""
    if hasattr(st, "iframe"):          # newer Streamlit: components.v1.html is being retired
        st.iframe(html, height=1)
    else:
        components.html(html, height=0)
