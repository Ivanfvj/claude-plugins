// Review kit for every board page: page nav, notes toggle (N), side notes, per-section Agree/Disagree, line marks,
// comment threads, EN/ES toggle (from /wire/<page>/es.json, keyed by normalized source text). Page list: /wire/pages.json.
(function(){
  var body = document.body, page = body.dataset.page, mode = body.dataset.mode || "page";
  var PAGES = [];
  var UI = { "Hide notes (N)":"Ocultar notas (N)", "Show notes (N)":"Mostrar notas (N)", "Agree":"De acuerdo", "Disagree":"En desacuerdo",
    "Note on this section":"Nota sobre esta sección", "Saved":"Guardado", "Not saved":"No guardado", "Could not load your saved answers. Reload the page before marking.":"No se pudieron cargar tus respuestas guardadas. Recarga la página antes de marcar.", "Not saved. The board may be offline.":"No guardado. El tablero puede estar desconectado.", "All pages":"Todas", "Mix sections":"Combinar secciones",
    "Statement board":"Tablero de afirmaciones", "Wireframes":"Wireframes", "No Spanish yet for this page":"Aún no hay español para esta página",
    "Comment":"Comentar", "Reply":"Responder", "Delete":"Borrar", "Cancel":"Cancelar", "Add a comment…":"Escribe un comentario…", "Comment on this":"Comentar esto",
    "Click any line to mark it: once = ✓ agree, twice = ✗ disagree, three times = clear.":"Haz clic en cualquier línea para marcarla: una vez = ✓ de acuerdo, dos = ✗ en desacuerdo, tres = borrar." };
  // a double-click whose first click moved the layout must not answer whatever slid under the pointer
  var firstHit = null, down = null;
  document.addEventListener("click", function(e){
    var h = e.target.closest(".mk, .vote button, .pickbtn, .cdel");
    if (e.detail < 2 && !(e.detail && performance.now() < 600)) firstHit = h; else if (h && h !== firstHit) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  document.addEventListener("mousedown", function(e){ down = [e.clientX, e.clientY]; }, true);
  var LK = "wire-lang", NK = "wire-notes", votes = {}, lang = "en";
  try { lang = localStorage.getItem(LK) || "en"; } catch(e) {}
  var norm = function(s){ return s.replace(/\s+/g, " ").trim(); };
  var t = function(s){ return lang === "es" && UI[s] ? UI[s] : s; };
  var title = function(p){ return lang === "es" && p.title_es ? p.title_es : p.title; };

  // ---- translation ----
  var orig = new WeakMap(), maps = {};
  function loadMap(id){
    if (maps[id] !== undefined) return Promise.resolve(maps[id]);
    return fetch("/wire/" + id + "/es.json").then(function(r){ return r.ok ? r.json() : null; }).catch(function(){ return null; })
      .then(function(m){ maps[id] = m; return m; });
  }
  function apply(root, map){
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: function(n){
      return n.parentElement && /^(SCRIPT|STYLE|TEXTAREA)$/.test(n.parentElement.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT; } });
    var n; while ((n = w.nextNode())) {
      if (!orig.has(n)) orig.set(n, n.nodeValue);
      var src = orig.get(n), key = norm(src);
      if (!key) continue;
      if (lang === "es" && map && map[key]) {
        var lead = src.match(/^\s*/)[0], trail = src.match(/\s*$/)[0];
        n.nodeValue = lead + map[key] + trail;
      } else n.nodeValue = src;
    }
  }
  function translate(root, id){ return (lang === "es" ? loadMap(id) : Promise.resolve(null)).then(function(m){ apply(root, m); return m; }); }

  // ---- chrome: page nav, board/wireframes switch, notes toggle, language toggle ----
  var nav = document.getElementById("pages");
  function drawNav(){
    if (!nav) return;
    var hasMix = PAGES.some(function(p){ return p.group; });
    nav.innerHTML = '<a href="/wire/">' + t("All pages") + '</a>' + (hasMix ? '<a href="/wire/mix/"' + (mode === "mix" ? ' aria-current="page"' : "") + '>' + t("Mix sections") + '</a>' : "") +
      PAGES.map(function(p){ return '<a href="/wire/' + p.id + '/"' + (p.id === page ? ' aria-current="page"' : "") + '>' + title(p) + '</a>'; }).join("");
  }
  // The switch stays visible with notes hidden; "Wireframes" reopens the last wireframe seen.
  var isFw = page === "framework", last = null;
  try { if (!isFw && page && mode === "page") localStorage.setItem("wire-last", "/wire/" + page + "/"); last = localStorage.getItem("wire-last"); } catch(e) {}
  var ms = document.createElement("nav"); ms.className = "modes"; body.appendChild(ms);
  function drawModes(){
    var wf = PAGES.filter(function(p){ return p.id !== "framework"; }), fw = PAGES.some(function(p){ return p.id === "framework"; });
    if (!fw || !wf.length) { ms.hidden = true; return; }
    ms.hidden = false;
    if (!wf.some(function(p){ return last === "/wire/" + p.id + "/"; })) last = null;
    ms.innerHTML = '<a href="/wire/framework/"' + (isFw ? ' aria-current="page"' : "") + '>' + t("Statement board") + '</a><a href="' + (last || "/wire/" + wf[0].id + "/") + '"' + (isFw ? "" : ' aria-current="page"') + '>' + t("Wireframes") + '</a>';
  }
  var nb = document.createElement("button"); nb.className = "toggle"; nb.type = "button"; body.appendChild(nb);
  var lb = document.createElement("button"); lb.className = "toggle lang"; lb.type = "button"; body.appendChild(lb);
  function paintChrome(){
    var on = !body.classList.contains("clean");
    nb.textContent = t(on ? "Hide notes (N)" : "Show notes (N)"); nb.setAttribute("aria-pressed", on);
    lb.innerHTML = '<span' + (lang === "en" ? ' class="on"' : "") + '>EN</span> / <span' + (lang === "es" ? ' class="on"' : "") + '>ES</span>';
    lb.setAttribute("aria-label", lang === "en" ? "Switch to Spanish" : "Cambiar a inglés");
    document.documentElement.lang = lang;
    drawNav(); drawModes(); tip();
    document.querySelectorAll(".vote").forEach(function(v){
      var b = v.querySelectorAll("button"); if (b.length) { b[0].textContent = t("Agree"); b[1].textContent = t("Disagree"); }
      v.querySelector("textarea").placeholder = t("Note on this section");
    });
  }

  // ---- comments ----
  var comments = {}, openKey = null, openSec = null, opening = false, saving = {};
  // what was typed but not saved yet outlives a reload or a tab switch
  function recall(k){ try { return JSON.parse(sessionStorage.getItem(k)) || {}; } catch(e) { return {}; } }
  function keep(k, o){ try { sessionStorage.setItem(k, JSON.stringify(o)); } catch(e) {} }
  var drafts = recall("wire-drafts"), unsaved = recall("wire-unsaved");
  function setDraft(k, v){ if (v && v.trim()) drafts[k] = v; else delete drafts[k]; keep("wire-drafts", drafts); }
  var esc = function(x){ return String(x).replace(/[&<>"]/g, function(c){ return { "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;" }[c]; }); };
  function anchorsFor(key){ return document.querySelectorAll('[data-ck="' + key + '"]:not(.cbtn)'); }
  function threadHTML(key, open){
    var th = comments[key] || [], ro = saving[key] ? " readonly" : "", off = saving[key] ? " disabled" : "";
    var h = th.map(function(c){ return '<div class="c"><p>' + esc(c.text) + '</p><small>' + esc(c.at.replace("T", " ").slice(0, 16)) + (c.page ? " · " + esc(c.page) : "") +
      ' <button type="button" class="cdel" data-ck="' + esc(key) + '" data-id="' + esc(c.id) + '">' + t("Delete") + '</button></small></div>'; }).join("");
    if (open) h += '<textarea class="cta" maxlength="4000"' + ro + ' data-ck="' + esc(key) + '" placeholder="' + t("Add a comment…") + '">' + esc(drafts[key] || "") + '</textarea><div class="cact"><button type="button" class="csave"' + off + ' data-ck="' + esc(key) + '">' + t("Comment") + '</button><button type="button" class="ccancel">' + t("Cancel") + '</button></div>';
    else h += '<button type="button" class="creply" data-ck="' + esc(key) + '">' + t("Reply") + '</button>';
    return h;
  }
  // Notes and threads go in the right margin at >=1180px, aligned to their anchors; inline below them otherwise.
  function layout(){
    var act = document.activeElement, caret = act && act.matches(".cta") ? [act.selectionStart, act.selectionEnd] : null;
    document.querySelectorAll(".side-note, .cthread").forEach(function(n){ n.remove(); });
    document.querySelectorAll("main section").forEach(function(sec){ sec.style.minHeight = ""; });
    document.querySelectorAll("[data-ck]:not(.cbtn)").forEach(function(a){ a.classList.toggle("has-c", !!(comments[a.dataset.ck] || []).length); });
    document.querySelectorAll(".cbtn").forEach(function(b){ var n = (comments[b.dataset.ck] || []).length; b.textContent = (n ? "💬 " + n : "💬") + (drafts[b.dataset.ck] ? " ✎" : ""); b.classList.toggle("has", n > 0 || !!drafts[b.dataset.ck]); });
    var notesOn = !body.classList.contains("clean"), wide = window.innerWidth >= 1180;
    var anyThread = Object.keys(comments).some(function(k){ return anchorsFor(k).length; }) || (openKey && anchorsFor(openKey).length);
    var side = wide && (notesOn || anyThread);
    body.classList.toggle("side", side);
    document.querySelectorAll("main section").forEach(function(sec){
      var items = [];
      if (side && notesOn) sec.querySelectorAll(".why, .note").forEach(function(w){
        if (w.closest("[hidden]")) return;
        var n = document.createElement("div"); n.className = "side-note"; n.innerHTML = w.innerHTML; items.push([w.previousElementSibling || w.parentElement, n]);
      });
      var seen = {};
      [sec].concat(Array.prototype.slice.call(sec.querySelectorAll("[data-ck]:not(.cbtn)"))).forEach(function(a){
        var k = a.dataset.ck; if (!k || seen[k] || a.closest(".cthread") || a.closest("[hidden]")) return;
        var open = openKey === k && openSec === sec.id;
        if (!(comments[k] || []).length && !open) return;
        seen[k] = 1;
        var c = document.createElement("div"); c.className = "cthread" + (side ? "" : " inline"); c.innerHTML = threadHTML(k, open);
        if (side) items.push([a === sec ? (sec.querySelector(".label") || sec) : a, c]);
        else if (a === sec) (sec.querySelector(".label") || sec).after(c); else a.after(c);
      });
      if (!side) return;
      var base = sec.getBoundingClientRect().top, bottom = 0;
      items.sort(function(x, y){ return x[0].getBoundingClientRect().top - y[0].getBoundingClientRect().top; });
      items.forEach(function(it){
        var top = Math.max(it[0].getBoundingClientRect().top - base, bottom);
        it[1].style.top = top + "px"; sec.appendChild(it[1]); bottom = top + it[1].offsetHeight + 8;
      });
      if (bottom > sec.offsetHeight) sec.style.minHeight = bottom + "px";
    });
    var ta = document.querySelector(".cthread .cta");
    if (ta && (caret || opening)) { ta.focus({ preventScroll: !opening }); if (caret && !opening) ta.setSelectionRange(caret[0], caret[1]); else ta.setSelectionRange(ta.value.length, ta.value.length); }
    opening = false;
  }
  function addCommentButtons(root){
    root.querySelectorAll(".mk").forEach(function(el){
      if (el.querySelector(":scope > .cbtn") || !el.closest("section")) return;
      el.dataset.ck = el.dataset.lk;
      var b = document.createElement("button"); b.type = "button"; b.className = "cbtn"; b.dataset.ck = el.dataset.lk; b.title = t("Comment on this"); el.appendChild(b);
    });
    (root.matches && root.matches("section[id]") ? [root] : Array.prototype.slice.call(root.querySelectorAll("section[id]"))).forEach(function(sec){
      var lab = sec.querySelector(".label"); if (!lab || lab.querySelector(".cbtn")) return;
      sec.dataset.ck = "wire/" + (sec.dataset.page || page) + "/" + sec.id; sec.dataset.anchor = norm(sec.dataset.q || lab.textContent);
      var b = document.createElement("button"); b.type = "button"; b.className = "cbtn"; b.dataset.ck = sec.dataset.ck; b.title = t("Comment on this"); lab.after(b);
    });
  }
  function post(url, obj){ return fetch(url, { method:"POST", headers:{ "Content-Type":"application/json" }, body: JSON.stringify(obj), keepalive:true, signal:AbortSignal.timeout(10000) }); }
  document.addEventListener("input", function(e){ if (e.target.matches(".cta")) setDraft(e.target.dataset.ck, e.target.value); });
  document.addEventListener("click", function(e){
    var b = e.target.closest(".cbtn, .creply"); if (b) { e.stopPropagation(); var bs = b.closest("section"); openKey = b.dataset.ck; openSec = bs ? bs.id : null; opening = true; layout(); return; }
    if (e.target.closest(".ccancel")) { setDraft(openKey, ""); openKey = null; layout(); return; }
    var sv = e.target.closest(".csave");
    if (sv) {
      var k = sv.dataset.ck, ta = sv.closest(".cthread").querySelector(".cta"), text = ta.value.trim(); if (!text || saving[k]) return;
      var a = anchorsFor(k)[0], own = sv.closest("section"), pg = (own && own.dataset.page) || page;
      saving[k] = true; ta.readOnly = true; sv.disabled = true;
      post("/api/comments", { key:k, page:pg, anchor: a ? (a.dataset.q && a.dataset.src ? a.dataset.q + " › " : "") + (a.dataset.src || a.dataset.anchor || "") : "", text:text })
        .then(function(r){ return r.json(); }).then(function(d){ if (!d.thread) throw 0; comments[k] = d.thread; setDraft(k, ""); if (openKey === k) openKey = null; }).catch(offline)
        .then(function(){ delete saving[k]; layout(); });
      return;
    }
    var dl = e.target.closest(".cdel");
    if (dl && e.detail < 2) post("/api/comments", { key:dl.dataset.ck, id:dl.dataset.id, delete:true })
      .then(function(r){ return r.json(); }).then(function(d){ if (!d.thread) throw 0; if (d.thread.length) comments[dl.dataset.ck] = d.thread; else delete comments[dl.dataset.ck]; layout(); }).catch(offline);
  }, true);

  function setNotes(on){ body.classList.toggle("clean", !on); try { localStorage.setItem(NK, on ? "1" : "0"); } catch(e) {} paintChrome(); layout(); }
  function setLang(l){
    lang = l; try { localStorage.setItem(LK, l); } catch(e) {}
    paintChrome();
    // after decorating: keys come from the English text
    var done = mode === "page" ? ready.catch(function(){}).then(function(){ return translate(document.querySelector("main"), page); }) : Promise.resolve(null);
    done.then(function(m){ if (mode === "page" && lang === "es" && !m) flash(t("No Spanish yet for this page")); layout(); });
    document.dispatchEvent(new CustomEvent("wire:lang", { detail: lang }));
  }
  function flash(msg, stay){
    var f = document.createElement("div"); f.className = "flash"; f.textContent = msg; body.appendChild(f);
    if (!stay) setTimeout(function(){ f.remove(); }, 2500);
  }
  function offline(){ flash(t("Not saved. The board may be offline.")); }
  nb.addEventListener("click", function(){ setNotes(body.classList.contains("clean")); });
  lb.addEventListener("click", function(){ setLang(lang === "en" ? "es" : "en"); });
  document.addEventListener("keydown", function(e){
    if ((e.key === "n" || e.key === "N") && !e.metaKey && !e.ctrlKey && !e.altKey && !/input|textarea|select/i.test(e.target.tagName)) setNotes(body.classList.contains("clean"));
  });
  window.addEventListener("resize", layout);

  // ---- section votes ----
  // One save at a time per key, in order. Fields left out keep their stored value. Resolves to the reply, or null if not saved.
  var chain = {}, waiting = [];
  function save(key, change, pg){
    var obj = Object.assign({ key:key, page:pg || page }, change);
    waiting.push(obj);
    return (chain[key] = (chain[key] || Promise.resolve()).then(function(){
      var i = waiting.indexOf(obj); if (i < 0) return null;
      waiting.splice(i, 1);
      return post("/api/votes", obj).then(function(r){ return r.ok ? r.json() : null; }).then(function(d){ return d && d.ok ? d : null; }).catch(function(){ return null; });
    })).then(function(d){ if (!d) offline(); return d; });
  }
  window.addEventListener("pagehide", function(){
    waiting.splice(0).forEach(function(o){ post("/api/votes", o).catch(function(){}); });
    document.querySelectorAll(".vote textarea").forEach(function(ta){ var k = ta.dataset.key; if (unsaved[k] != null) post("/api/votes", Object.assign({ key:k, page:page, note:unsaved[k] }, ta.dataset.q ? { question:ta.dataset.q } : {})).catch(function(){}); });
  });
  function addVotes(){
    document.querySelectorAll("main section[id]").forEach(function(sec){
      if (sec.classList.contains("novote")) return;
      var key = "wire/" + page + "/" + sec.id, cur = votes[key] || {}, q = sec.dataset.q;
      var d = document.createElement("div"); d.className = "vote";
      d.innerHTML = (q ? "" : '<button type="button" data-v="keep"></button><button type="button" data-v="cut"></button>') + '<textarea maxlength="2000"></textarea><span class="saved"></span>';
      var bs = d.querySelectorAll("button"), ta = d.querySelector("textarea"), st = d.querySelector(".saved"), verdict = cur.verdict || null, okVerdict = verdict, n = 0, timer;
      ta.dataset.key = key; if (q) ta.dataset.q = q;
      ta.value = cur.note || "";
      function paint(){ bs.forEach(function(x){ x.setAttribute("aria-pressed", x.dataset.v === verdict); }); }
      function send(change){
        var mine = ++n;
        save(key, q ? Object.assign({ question:q }, change) : change).then(function(r){
          if (r) {
            okVerdict = (r.entry || {}).verdict || null;
            if ("note" in change && unsaved[key] === change.note) { delete unsaved[key]; keep("wire-unsaved", unsaved); }
            if (unsaved[key] == null) ta.value = (r.entry || {}).note || "";
          }
          if (mine !== n) return;
          verdict = okVerdict; paint();
          st.textContent = !r ? t("Not saved") : unsaved[key] == null ? t("Saved") : "";
        });
      }
      function sendNote(){ clearTimeout(timer); if (unsaved[key] != null) send({ note: unsaved[key] }); }
      bs.forEach(function(x){ x.addEventListener("click", function(){ verdict = verdict === x.dataset.v ? null : x.dataset.v; paint(); send({ verdict: verdict }); }); });
      ta.addEventListener("input", function(){ unsaved[key] = ta.value; keep("wire-unsaved", unsaved); st.textContent = ""; clearTimeout(timer); timer = setTimeout(sendNote, 800); });
      ta.addEventListener("change", sendNote);
      paint(); sec.appendChild(d);
      if (unsaved[key] === ta.value) { delete unsaved[key]; keep("wire-unsaved", unsaved); }   // saved while leaving the page
      if (unsaved[key] != null) { ta.value = unsaved[key]; sendNote(); }
    });
    paintChrome(); layout();
  }

  // ---- line marks: click a line to cycle agree -> disagree -> clear (key = djb2 hash of its normalized English text) ----
  var MARKABLE = "h1, h2, h3, h4, p, dt, dd, li, blockquote, .btn, [data-mark]";
  function hash(str){ var h = 5381; for (var i = 0; i < str.length; i++) h = ((h << 5) + h + str.charCodeAt(i)) | 0; return (h >>> 0).toString(36); }
  function markLines(root){
    root.querySelectorAll(MARKABLE).forEach(function(el){
      if (el.dataset.lk || el.closest(".why, .note, .label, .boxlabel, .vote, .pages, .legend, .marktip, .slothead, .nomk")) return;
      if (el.querySelector(MARKABLE)) return;
      var plain = el.cloneNode(true); plain.querySelectorAll("br").forEach(function(b){ b.replaceWith(" "); });
      var text = norm(el.dataset.src || plain.textContent);
      if (!text || text.length < 2) return;
      el.dataset.src = text; el.dataset.lk = el.dataset.q ? "wire/option/r" + el.dataset.round + "/" + hash(norm(el.dataset.q)) + "/" + hash(text) : "wire/line/" + hash(text);
      el.classList.add("mk"); paintLine(el);
    });
  }
  function tip(){
    var tp = document.querySelector(".marktip");
    if (!tp) { var anchor = document.querySelector(".legend") || document.getElementById("combo"); if (!anchor) return; tp = document.createElement("p"); tp.className = "marktip"; anchor.after(tp); }
    tp.textContent = t("Click any line to mark it: once = ✓ agree, twice = ✗ disagree, three times = clear.");
  }
  function paintLine(el){ var v = (votes[el.dataset.lk] || {}).verdict; el.classList.toggle("mk-yes", v === "keep"); el.classList.toggle("mk-no", v === "cut"); }
  var confirmed = {};  // last mark the server accepted, per line key: what a failed save goes back to
  document.addEventListener("click", function(e){
    var el = e.target.closest(".mk"); if (!el || e.target.closest("button, a, textarea, .cthread")) return;
    if (e.detail && down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;   // a drag to select text, not a click
    var lk = el.dataset.lk, cur = (votes[lk] || {}).verdict || null, next = cur === null ? "keep" : cur === "keep" ? "cut" : null;
    var mark = { verdict: next, note: el.dataset.src };
    function paintAll(){ document.querySelectorAll('[data-lk="' + lk + '"]').forEach(paintLine); }
    if (!(lk in confirmed)) confirmed[lk] = votes[lk];
    votes[lk] = mark; paintAll();
    var sec = el.closest("section[data-page]");
    save(lk, Object.assign({ verdict: next, note: next ? el.dataset.src : "" }, el.dataset.q ? { question: el.dataset.q } : {}), sec && sec.dataset.page).then(function(ok){
      if (ok) confirmed[lk] = mark;
      else if (votes[lk] === mark) { votes[lk] = confirmed[lk]; paintAll(); }
    });
  });
  function decorate(root){
    markLines(root); addCommentButtons(root);
    if (!openKey) Object.keys(drafts).some(function(k){ var a = anchorsFor(k)[0], s = a && a.closest("section"); if (s) { openKey = k; openSec = s.id; } return s; });
  }
  window.addEventListener("pageshow", function(e){ if (e.persisted) location.reload(); });
  window.WIRE = { pages: function(){ return PAGES; }, translate: translate, lang: function(){ return lang; }, t: t, save: save, layout: layout, markLines: decorate, votes: function(){ return votes; } };

  var savedNotes = "1"; try { savedNotes = localStorage.getItem(NK) || "1"; } catch(e) {}
  body.classList.toggle("clean", savedNotes !== "1");
  var ready = Promise.all([
    fetch("/wire/pages.json").then(function(r){ return r.json(); }).then(function(p){ PAGES = (p && p.pages) || []; }).catch(function(){}),
    fetch("/api/votes").then(function(r){ return r.json(); }).then(function(v){ votes = v || {}; }),
    fetch("/api/comments").then(function(r){ return r.json(); }).then(function(c){ comments = c || {}; })
  ]);
  // marking without the saved answers could overwrite them, so nothing becomes markable
  ready.catch(function(){ flash(t("Could not load your saved answers. Reload the page before marking."), true); });
  paintChrome();
  if (mode === "page") ready.then(function(){ decorate(document.querySelector("main")); }).then(addVotes).then(function(){ if (lang === "es") setLang("es"); });
  else ready.then(function(){ paintChrome(); document.dispatchEvent(new CustomEvent("wire:ready")); });
})();
