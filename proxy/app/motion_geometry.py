"""A layout probe that rides along with `hyperframes check`.

HyperFrames' own audit catches text colliding with text and panels leaving the canvas, but it
never flags a headline printed over artwork, which is the defect independent review keeps
failing. The probe is injected into the copy of the composition that `check` loads (never into
the rendered one). It wraps HyperFrames' per-sample overlap audit, so it measures at exactly
the seek times the audit uses, and reports a problem as a console error, which `check` returns
as a runtime finding. Like HyperFrames, it only reports what holds across two samples in a row,
so entrance and exit travel is never a finding: a fault counts once it holds for HOLD_S.
"""
from __future__ import annotations

import json

from .motion_models import FormatSpec

# Problems from this probe and the promoted HyperFrames warnings start with this prefix. They
# drive a repair, but a video is not failed for them alone once the repairs are spent.
QUALITY_PREFIX = "layout_quality"

# Held HyperFrames layout warnings that mean a subject is cropped or text is cut off. Text
# overlap and occlusion stay warnings: the reference compositions layer text on purpose.
PROMOTED_WARNINGS = {"panel_out_of_canvas", "canvas_overflow", "clipped_text", "text_box_overflow"}

# How long a fault must hold on screen before it counts, so entrances and exits never do.
HOLD_S = 0.5

_PROBE = r"""
(function () {
  var cfg = __CFG__;
  var held = {}, reported = {}, sample = 0;
  function sceneOf(el) { return el.closest('.clip.scene'); }
  function visible(el) {
    for (var node = el; node && node.nodeType === 1; node = node.parentElement) {
      var cs = getComputedStyle(node);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.15) return false;
    }
    return true;
  }
  function ownText(el) {
    var text = '';
    for (var i = 0; i < el.childNodes.length; i++) {
      if (el.childNodes[i].nodeType === 3) text += el.childNodes[i].nodeValue;
    }
    return text.replace(/\s+/g, ' ').trim();
  }
  function opaque(color) {
    var m = /rgba?\(([^)]+)\)/.exec(color || '');
    if (!m) return false;
    var parts = m[1].split(',');
    return parts.length < 4 || parseFloat(parts[3]) >= 0.2;
  }
  function paints(el) {
    var tag = el.tagName.toLowerCase();
    if (tag === 'svg' || tag === 'img' || tag === 'canvas') return 'figure';
    var cs = getComputedStyle(el);
    if (cs.backgroundImage && cs.backgroundImage !== 'none') return 'figure';
    if (opaque(cs.backgroundColor)) return 'fill';
    if (parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth) + parseFloat(cs.borderLeftWidth) +
        parseFloat(cs.borderRightWidth) > 0 && opaque(cs.borderTopColor)) return 'figure';
    return '';
  }
  function name(el) {
    if (el.id) return '#' + el.id;
    var cls = (el.getAttribute('class') || '').trim().split(/\s+/)[0];
    var parent = el.parentElement && el.parentElement.closest('[id]');
    return (parent ? '#' + parent.id + ' ' : '') + el.tagName.toLowerCase() + (cls ? '.' + cls : '');
  }
  function area(r) { return Math.max(0, r.width) * Math.max(0, r.height); }
  function cut(a, b) {
    var w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    var h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return w > 0 && h > 0 ? w * h : 0;
  }
  function inside(a, b) {
    return a.left >= b.left - 1 && a.right <= b.right + 1 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1;
  }
  function audit(time) {
    var root = document.querySelector('[data-composition-id]');
    if (!root) return;
    var origin = root.getBoundingClientRect();
    var frame = cfg.width * cfg.height;
    var all = root.querySelectorAll('*');
    var texts = [], art = [];
    for (var i = 0; i < all.length; i++) {
      var el = all[i], tag = el.tagName.toLowerCase();
      if (tag === 'script' || tag === 'style' || el.closest('.mv-cap') || el.closest('svg') !== null && tag !== 'svg') continue;
      var r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) continue;
      var box = {left: r.left - origin.left, top: r.top - origin.top, right: r.right - origin.left,
                 bottom: r.bottom - origin.top, width: r.width, height: r.height};
      var words = ownText(el);
      if (words) {
        if (visible(el)) texts.push({el: el, box: box, text: words});
      } else {
        var kind = paints(el);
        if (kind && area(box) <= 0.6 * frame && area(box) >= 0.002 * frame && visible(el)) art.push({el: el, box: box, kind: kind});
      }
    }
    var found = {};
    texts.forEach(function (t) {
      // Text on its own solid plate stays readable over anything.
      if (paints(t.el) === 'fill') return;
      art.forEach(function (a) {
        // Scenes overlap during a handoff; only text and artwork of one scene are a layout.
        if (a.el.contains(t.el) || t.el.contains(a.el) || sceneOf(a.el) !== sceneOf(t.el)) return;
        // A solid panel that wholly holds the text is a plate, which is the fix, not a fault.
        if (a.kind === 'fill' && inside(t.box, a.box)) return;
        if (cut(t.box, a.box) < 0.12 * area(t.box)) return;
        found['art|' + name(t.el) + '|' + name(a.el)] =
          'text_over_art: the text "' + t.text.slice(0, 40) + '" (' + name(t.el) + ') sits on top of the artwork ' +
          name(a.el) + ' at ' + time + 's. Give the text its own zone clear of the artwork, or put it on a solid plate.';
      });
      var b = t.box;
      // Type wider than the safe area is a deliberate full-bleed strip (a marquee), not a margin slip.
      var sideways = b.width <= cfg.right - cfg.left && (b.left < cfg.left - 12 || b.right > cfg.right + 12);
      if (sideways || b.top < cfg.top - 12 || b.bottom > cfg.bottom + 12) {
        found['safe|' + name(t.el)] =
          'text_outside_safe_area: the text "' + t.text.slice(0, 40) + '" (' + name(t.el) + ') leaves the safe area x ' +
          cfg.left + '-' + cfg.right + ', y ' + cfg.top + '-' + cfg.bottom + ' at ' + time + 's (its box is x ' +
          Math.round(b.left) + '-' + Math.round(b.right) + ', y ' + Math.round(b.top) + '-' + Math.round(b.bottom) + ').';
      }
    });
    Object.keys(found).forEach(function (key) {
      var run = held[key];
      if (!run || run.last !== sample - 1) run = held[key] = {start: time};
      run.last = sample;
      if (time - run.start >= cfg.hold - 1e-6 && !reported[key]) {
        reported[key] = true;
        console.error('__QUALITY__ ' + found[key]);
      }
    });
    sample += 1;
  }
  var wrapped;
  Object.defineProperty(window, '__hyperframesOverlapAudit', {
    configurable: true,
    get: function () { return wrapped; },
    set: function (fn) {
      wrapped = function (options) {
        var result = fn.apply(this, arguments);
        try { audit(options && options.time); } catch (err) { console.warn('mv layout probe failed: ' + err); }
        return result;
      };
    },
  });
  console.warn('mv layout probe active');
})();
"""


def layout_probe(spec: FormatSpec) -> str:
    """The probe script for one format, safe area included."""
    cfg = {"width": spec.width, "height": spec.height, "left": spec.safe_side, "right": spec.width - spec.safe_side,
           "top": spec.safe_top, "bottom": spec.height - spec.safe_bottom, "hold": HOLD_S}
    script = _PROBE.replace("__CFG__", json.dumps(cfg)).replace("__QUALITY__", QUALITY_PREFIX)
    return f"<script id='mv-layout-probe'>{script}</script>"


def with_probe(html: str, spec: FormatSpec) -> str:
    """The composition with the probe at the top of <head>, before any page script runs."""
    head = html.lower().find("<head")
    if head == -1:
        return html
    end = html.find(">", head) + 1
    return html[:end] + layout_probe(spec) + html[end:]


def is_quality_problem(problem: str) -> bool:
    return problem.startswith(QUALITY_PREFIX) or QUALITY_PREFIX + " " in problem
