// williamckim.com · motion layer
// GSAP (ScrollTrigger, SplitText) and Lenis arrive as pinned CDN scripts before this
// one. Everything here is enhancement: the pages are complete without it, and under
// prefers-reduced-motion none of it runs. gsap.matchMedia reverts every tween and
// ScrollTrigger made inside it if the setting changes mid-visit.
(function () {
  "use strict";
  var M = window.__motion = { on: false, lenis: null };
  if (!window.gsap || !window.ScrollTrigger) return;   // a CDN miss leaves the calm site
  gsap.registerPlugin(ScrollTrigger);
  if (window.SplitText) gsap.registerPlugin(SplitText);

  var undo = [];   // teardown for what gsap.matchMedia cannot revert itself (DOM, listeners)
  function listen(el, type, fn, opts) {
    el.addEventListener(type, fn, opts);
    undo.push(function () { el.removeEventListener(type, fn, opts); });
  }
  var finePointer = matchMedia("(hover: hover) and (pointer: fine)");
  var mm = gsap.matchMedia();
  mm.add("(prefers-reduced-motion: no-preference)", function () {
    M.on = true;
    document.documentElement.classList.add("motion");

    // Smooth wheel scrolling only. Touch keeps native scrolling (syncTouch off), and
    // anchor links stay native so a jump also moves keyboard focus.
    var lenis = null, tick = null;
    if (window.Lenis) {
      lenis = new Lenis({ autoRaf: false, anchors: false });
      lenis.on("scroll", ScrollTrigger.update);
      tick = function (time) { lenis.raf(time * 1000); };
      gsap.ticker.add(tick);
      gsap.ticker.lagSmoothing(0);
    }
    M.lenis = lenis;
    if (lenis) anchors(lenis);

    titles();
    diagrams();
    sections();
    cursor();
    magnetic();
    transitions();

    return function () {
      while (undo.length) undo.pop()();
      M.on = false;
      document.documentElement.classList.remove("motion");
      if (tick) gsap.ticker.remove(tick);
      if (lenis) lenis.destroy();
      M.lenis = null;
    };
  });

  // In-page links (Skip to content, the Lab's jump links) glide there
  // with Lenis. The page's own CSS smooth scrolling is off while Lenis drives, because
  // two smoothers fight over any programmatic scroll (the tour's, the palette's). Like
  // a native jump, keyboard focus moves on to the target, so the next Tab starts there.
  function anchors(lenis) {
    function click(e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var a = e.target.closest && e.target.closest('a[href^="#"]');
      var id = a && decodeURIComponent(a.getAttribute("href").slice(1));
      var t = id && document.getElementById(id);
      if (!t) return;
      e.preventDefault();
      history.pushState(null, "", "#" + id);
      // Measured from layout, net of any reveal transform the target is still carrying.
      var margin = parseFloat(getComputedStyle(t).scrollMarginTop) || 0;
      var y = t.getBoundingClientRect().top + window.scrollY - (parseFloat(gsap.getProperty(t, "y")) || 0) - margin;
      lenis.scrollTo(Math.max(0, y), { duration: 0.9 });
      if (!t.hasAttribute("tabindex") && !t.matches("a[href], button, input, select, textarea")) {
        t.setAttribute("tabindex", "-1");
        t.setAttribute("data-anchor-target", "");
      }
      t.focus({ preventScroll: true });
    }
    document.addEventListener("click", click);
    undo.push(function () { document.removeEventListener("click", click); });
  }

  // Focus arriving before a reveal has played finishes it on the spot. The trigger is
  // retired first with allowAnimation set, or kill() would take the tween with it and
  // leave the section frozen invisible.
  function finish(anim) {
    if (anim.progress() === 1) return;
    if (anim.scrollTrigger) anim.scrollTrigger.kill(false, true);
    anim.progress(1);
  }

  // Is the element already on screen at load? Then it is left alone: a reveal only
  // plays on something arriving, never on words a person may already be reading.
  function inView(el) {
    var r = el.getBoundingClientRect();
    return r.top < window.innerHeight && r.bottom > 0;
  }

  // Section titles: split into lines and raised from under a mask as they arrive.
  function titles() {
    var TITLES = {
      case: ".ledger > aside h2",
      about: ".ledger > aside h2",
      lab: ".lab-head h2"
    };
    if (!window.SplitText) return;
    var page = document.body.getAttribute("data-page") || "";
    var sel = TITLES[page.indexOf("case-") === 0 ? "case" : page];
    if (!sel) return;
    document.querySelectorAll(sel).forEach(function (h) {
      if (inView(h)) return;
      var split = SplitText.create(h, { type: "lines", mask: "lines", linesClass: "t-line" });
      gsap.from(split.lines, {
        yPercent: 110, duration: 0.8, ease: "expo.out", stagger: 0.08,
        scrollTrigger: { trigger: h, start: "top 88%", once: true },
        onComplete: function () { split.revert(); }
      });
    });
  }

  // Case study diagrams draw themselves: outlines and arrows trace in, the colour bars
  // grow, the arrowheads land, stage by stage. The words are never faded or moved,
  // so the diagram reads at every moment, and afterwards every style is cleared back
  // to the stylesheet's.
  function diagrams() {
    document.querySelectorAll("svg.diagram").forEach(function (svg) {
      var strokes = Array.prototype.slice.call(svg.querySelectorAll(".dg-box, .dg-arrow"));
      var bars = svg.querySelectorAll(".dg-bar"), heads = svg.querySelectorAll(".dg-head, .dg-group");
      var tl = gsap.timeline({
        scrollTrigger: { trigger: svg, start: "top 82%", once: true },
        onComplete: function () {
          strokes.concat([].slice.call(bars), [].slice.call(heads)).forEach(function (el) {
            gsap.killTweensOf(el);
            el.removeAttribute("style");   // clearProps leaves an SVG transform-origin behind
          });
        }
      });
      strokes.forEach(function (el, i) {
        var len = el.getTotalLength ? Math.ceil(el.getTotalLength()) : 0;
        if (!len) return;
        tl.fromTo(el, { strokeDasharray: len, strokeDashoffset: len },
                  { strokeDashoffset: 0, duration: 0.55, ease: "power2.inOut" }, i * 0.12);
      });
      tl.from(bars, { scaleY: 0, transformOrigin: "50% 0%", duration: 0.4, ease: "power2.out", stagger: 0.14 }, 0.1);
      tl.from(heads, { opacity: 0, duration: 0.3, stagger: 0.14 }, 0.3);
    });
  }

  // About and Lab: each section fades in from a soft blur as it arrives. Opacity, never
  // visibility, so everything stays focusable, and focus landing inside finishes it.
  function sections() {
    var page = document.body.getAttribute("data-page");
    var sel = { about: "main .ledger", lab: "main .lab-panel" }[page];
    if (!sel) return;
    document.querySelectorAll(sel).forEach(function (sec) {
      if (inView(sec)) return;
      // Fade and focus in place, never a move: the Lab's tools sit in these sections, and
      // content sliding between a pointer's down and up turns a click into a miss.
      var tw = gsap.from(sec, {
        opacity: 0, filter: "blur(8px)", duration: 0.8, ease: "power2.out", clearProps: "opacity,filter",
        scrollTrigger: { trigger: sec, start: "top 90%", once: true }
      });
      listen(sec, "focusin", function () { finish(tw); });
    });
  }

  // Custom cursor, for a mouse only: a small dot that grows over links and shows a
  // label ("Open") over Home's demo tiles. It never takes pointer events, hides the moment a
  // key is pressed so it can never sit over a focus ring, and steps aside for form
  // controls, dialogs and the tour, where the system cursor comes back.
  function cursor() {
    if (!finePointer.matches) return;
    var d = document.documentElement, dot = document.createElement("div"), label = document.createElement("span");
    dot.className = "cursor is-hidden";
    dot.setAttribute("aria-hidden", "true");
    label.className = "cursor-label";
    dot.appendChild(label);
    document.body.appendChild(dot);
    d.classList.add("has-cursor");
    var xTo = gsap.quickTo(dot, "x", { duration: 0.14, ease: "power3" });
    var yTo = gsap.quickTo(dot, "y", { duration: 0.14, ease: "power3" });
    var LINKY = "a[href], button, [role=tab], summary, label[for]";
    var NATIVE = "input, select, textarea, dialog, [data-tour-ui]";
    function move(e) {
      if (e.pointerType && e.pointerType !== "mouse") return hide();   // a touch on a hybrid laptop
      if (dot.classList.contains("is-hidden")) gsap.set(dot, { x: e.clientX, y: e.clientY });
      xTo(e.clientX); yTo(e.clientY);
      var t = e.target && e.target.closest ? e.target : null;
      var native = t && t.closest(NATIVE), link = !native && t && t.closest(LINKY);
      var text = link && (link.getAttribute("data-cursor") || "");
      dot.classList.toggle("is-hidden", !!native);
      dot.classList.toggle("is-link", !!link && !text);
      dot.classList.toggle("is-label", !!text);
      if (text) label.textContent = text;
    }
    function hide() { dot.classList.add("is-hidden"); }
    listen(window, "pointermove", move, { passive: true });
    listen(window, "pointerdown", move, { passive: true });
    listen(window, "keydown", hide);
    listen(d, "mouseleave", hide);
    undo.push(function () {
      d.classList.remove("has-cursor");
      dot.remove();
    });
  }

  // Primary buttons lean a little toward the pointer, and spring back when it leaves.
  function magnetic() {
    if (!finePointer.matches) return;
    document.querySelectorAll(".btn.primary").forEach(function (b) {
      var xTo = gsap.quickTo(b, "x", { duration: 0.4, ease: "power3" });
      var yTo = gsap.quickTo(b, "y", { duration: 0.4, ease: "power3" });
      function move(e) {
        var r = b.getBoundingClientRect(), x = gsap.getProperty(b, "x"), y = gsap.getProperty(b, "y");
        xTo((e.clientX - (r.left - x + r.width / 2)) * 0.3);
        yTo((e.clientY - (r.top - y + r.height / 2)) * 0.4);
      }
      function leave() { gsap.to(b, { x: 0, y: 0, duration: 0.7, ease: "elastic.out(1, 0.4)" }); }
      b.addEventListener("pointermove", move);
      b.addEventListener("pointerleave", leave);
      undo.push(function () {
        b.removeEventListener("pointermove", move);
        b.removeEventListener("pointerleave", leave);
        gsap.set(b, { clearProps: "transform" });
      });
    });
  }

  // Page transitions. Where the browser does cross-document View Transitions, the CSS
  // in style.css runs a ledger-line wipe and this does nothing. Elsewhere the same wipe
  // is played on an overlay before leaving: the page is covered left to right behind
  // a moving cobalt line, then the next page loads.
  function transitions() {
    if ("onpagereveal" in window && !window.__noViewTransitions) return;
    var wipe = document.createElement("div"), line = document.createElement("div");
    wipe.className = "page-wipe";
    wipe.setAttribute("aria-hidden", "true");
    line.className = "page-wipe-line";
    wipe.appendChild(line);
    document.body.appendChild(wipe);
    function set(p) {
      wipe.style.clipPath = "inset(0 " + ((1 - p) * 100).toFixed(2) + "% 0 0)";
      line.style.transform = "translateX(" + (p * window.innerWidth).toFixed(1) + "px)";
      wipe.style.visibility = p > 0 ? "visible" : "hidden";
    }
    set(0);
    function click(e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var a = e.target.closest && e.target.closest("a[href]");
      if (!a || (a.target && a.target !== "_self") || a.hasAttribute("download")) return;
      var url = new URL(a.href, location.href);
      if (url.origin !== location.origin || /\.pdf$/i.test(url.pathname) ||
          (url.pathname === location.pathname && url.search === location.search)) return;
      e.preventDefault();
      var st = { p: 0 };
      M.leaving = url.href;
      gsap.to(st, { p: 1, duration: 0.42, ease: "power3.inOut", onUpdate: function () { set(st.p); },
                    onComplete: function () { location.href = url.href; } });
    }
    function shown(e) { if (e.persisted) set(0); }   // back to a page from the cache: uncovered
    document.addEventListener("click", click);
    window.addEventListener("pageshow", shown);
    undo.push(function () {
      document.removeEventListener("click", click);
      window.removeEventListener("pageshow", shown);
      wipe.remove();
    });
  }
})();
