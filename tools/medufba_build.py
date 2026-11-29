#!/usr/bin/env python3
RUNTIME_HEAD = r'''/* Versão em arquivo único: rotas por # e conteúdo embutido (sem servidor). */
(function () {
  function hashFull() {
    var h = location.hash.replace(/^#/, "");
    return h && h[0] === "/" ? h : "/";
  }
  window.__hashPath = function () {
    var h = hashFull(), i = h.indexOf("?");
    return (i < 0 ? h : h.slice(0, i)) || "/";
  };
  window.__hashSearch = function () {
    var h = hashFull(), i = h.indexOf("?");
    return i < 0 ? "" : h.slice(i);
  };

  // Links internos (ex.: href="/d/clinica") viram navegação por #
  window.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var href = a.getAttribute("href");
    if (!href || href[0] !== "/" || href[1] === "/") return;
    e.preventDefault();
    if (a.target === "_blank") { window.open(location.href.split("#")[0] + "#" + href, "_blank"); return; }
    history.pushState(null, "", "#" + href);
    window.scrollTo(0, 0);
  });

  // Conteúdo embutido: /content/<nome>.json
  var cache = {};
  function embedded(id) {
    if (cache[id] !== undefined) return cache[id];
    var el = document.getElementById("c-" + id);
    if (!el) return (cache[id] = null);
    var txt = el.textContent;
    el.textContent = "";
    return (cache[id] = txt);
  }

  // Imagens originais embutidas (sem recompressão). Cada uma só é decodificada
  // quando o app pede, e vira um blob: URL com os bytes exatos do original.
  var imgIndex = null, imgUrls = {};
  function imgUrl(name) {
    if (imgUrls[name]) return imgUrls[name];
    if (!imgIndex) imgIndex = JSON.parse(document.getElementById("img-index").textContent);
    var meta = imgIndex[name];
    if (!meta) return null;
    var el = document.getElementById("i-" + meta[0]);
    var bin = atob(el.textContent.replace(/\s+/g, ""));
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return (imgUrls[name] = URL.createObjectURL(new Blob([bytes], { type: meta[1] })));
  }
  window.__embeddedImage = imgUrl;
  var assetsMapObj = null;
  function assetsMap() {
    if (assetsMapObj) return assetsMapObj;
    var raw = JSON.parse(embedded("assets-map") || "{}");
    var obj = {};
    Object.keys(raw).forEach(function (k) {
      var name = String(raw[k]).replace(/^\/manus-storage\//, "");
      Object.defineProperty(obj, k, {
        enumerable: true,
        configurable: true,
        get: function () { return imgUrl(name) || raw[k]; },
      });
    });
    return (assetsMapObj = obj);
  }
  var prevFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || String(input);
    var m = /\/content\/([A-Za-z0-9_-]+)\.json(?:[?#].*)?$/.exec(url);
    if (m && m[1] === "assets-map") {
      var r = new Response("{}", { status: 200, headers: { "content-type": "application/json" } });
      r.json = function () { return Promise.resolve(assetsMap()); };
      return Promise.resolve(r);
    }
    if (m) {
      var txt = embedded(m[1]);
      if (txt == null) return Promise.resolve(new Response("not found", { status: 404, headers: { "content-type": "text/plain" } }));
      return Promise.resolve(new Response(txt, { status: 200, headers: { "content-type": "application/json" } }));
    }
    return prevFetch(input, init);
  };
})();
'''

RUNTIME_SITE = r'''/* Versão site (GitHub Pages): rotas por # e caminhos relativos à pasta do site. */
(function () {
  function hashFull() {
    var h = location.hash.replace(/^#/, "");
    return h && h[0] === "/" ? h : "/";
  }
  window.__hashPath = function () {
    var h = hashFull(), i = h.indexOf("?");
    return (i < 0 ? h : h.slice(0, i)) || "/";
  };
  window.__hashSearch = function () {
    var h = hashFull(), i = h.indexOf("?");
    return i < 0 ? "" : h.slice(i);
  };

  // Links internos (ex.: href="/d/clinica") viram navegação por #
  window.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var href = a.getAttribute("href");
    if (!href || href[0] !== "/" || href[1] === "/") return;
    e.preventDefault();
    if (a.target === "_blank") { window.open(location.href.split("#")[0] + "#" + href, "_blank"); return; }
    history.pushState(null, "", "#" + href);
    window.scrollTo(0, 0);
  });

  // /content/*.json e /manus-storage/* passam a ser relativos à pasta do site
  var base = location.href.split("#")[0].split("?")[0].replace(/[^/]*$/, "");
  function rel(p) { return base + p.replace(/^\//, ""); }
  var prevFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || String(input);
    var m = /^(?:https?:\/\/[^/]+)?\/content\/([A-Za-z0-9_-]+\.json)(?:[?#].*)?$/.exec(url);
    if (m && url.indexOf(base) !== 0) {
      var p = prevFetch(rel("content/" + m[1]), init);
      if (m[1] !== "assets-map.json") return p;
      return p.then(function (r) {
        if (!r.ok) return r;
        return r.json().then(function (map) {
          for (var k in map) if (typeof map[k] === "string" && map[k].indexOf("/manus-storage/") === 0) map[k] = rel(map[k]);
          return new Response(JSON.stringify(map), { status: 200, headers: { "content-type": "application/json" } });
        });
      });
    }
    return prevFetch(input, init);
  };
})();
'''

LOCAL_API = r'''/*
 * Backend local do clone "Preparatório Medicina UFBA".
 * Intercepta as chamadas /api/trpc/* e responde com dados salvos no
 * localStorage deste navegador (progresso, favoritos, simulados etc.).
 * Não envia nada para nenhum servidor.
 */
(function () {
  var KEY = "medufba_clone_db_v1";
  var empty = function () {
    return {
      seq: 1,
      attempts: [],
      discursive: [],
      errorReviews: [],
      favorites: [],
      flashcards: {},
      slides: {},
      reading: {},
      simulados: [],
      recent: [],
    };
  };
  function load() {
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) return empty();
      var d = JSON.parse(raw);
      var base = empty();
      for (var k in base) if (d[k] === undefined) d[k] = base[k];
      return d;
    } catch (e) {
      return empty();
    }
  }
  var db = load();
  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(db));
    } catch (e) {
      console.warn("[local-api] não foi possível salvar", e);
    }
  }
  function now() {
    return new Date().toISOString();
  }
  function nextId() {
    var id = db.seq++;
    return id;
  }
  function log(kind, discipline, refId, label) {
    db.recent.unshift({ id: nextId(), kind: kind, discipline: discipline, refId: String(refId), label: label || null, createdAt: now() });
    if (db.recent.length > 200) db.recent.length = 200;
  }
  function byDisc(list, d) {
    return d ? list.filter(function (x) { return x.discipline === d; }) : list;
  }
  function latestByQuestion(list) {
    var m = {};
    list.forEach(function (x) {
      var cur = m[x.questionId];
      if (!cur || x.updatedAt > cur.updatedAt) m[x.questionId] = x;
    });
    return m;
  }
  function latestSubmitted(d) {
    return latestByQuestion(byDisc(db.discursive, d).filter(function (x) { return x.status === "enviada"; }));
  }
  var DAY = 864e5;

  var user = {
    id: 1,
    openId: "local-user",
    name: "Estudante",
    email: null,
    loginMethod: "local",
    role: "user",
    createdAt: "2026-01-01T00:00:00.000Z",
    updatedAt: "2026-01-01T00:00:00.000Z",
    lastSignedIn: now(),
  };

  var H = {
    "auth.me": function () { return user; },
    "auth.logout": function () { return { success: true }; },

    "me.summary": function () {
      var discs = {};
      db.attempts.forEach(function (a) {
        var s = discs[a.discipline] || (discs[a.discipline] = { discipline: a.discipline, q: {}, correct: 0, total: 0 });
        s.q[a.questionId] = 1; s.total++; if (a.correct) s.correct++;
      });
      var attempts = Object.keys(discs).map(function (k) {
        var s = discs[k];
        return { discipline: k, answered: Object.keys(s.q).length, correct: s.correct, total: s.total };
      });
      var dmap = {};
      var latest = latestByQuestion(db.discursive);
      var drafts = [];
      Object.keys(latest).forEach(function (qid) {
        var x = latest[qid];
        var s = dmap[x.discipline] || (dmap[x.discipline] = { discipline: x.discipline, submitted: 0, drafts: 0, review: 0 });
        if (x.status === "rascunho") { s.drafts++; drafts.push({ questionId: qid, discipline: x.discipline, updatedAt: x.updatedAt }); }
      });
      var subm = latestSubmitted();
      Object.keys(subm).forEach(function (qid) {
        var x = subm[qid];
        var s = dmap[x.discipline] || (dmap[x.discipline] = { discipline: x.discipline, submitted: 0, drafts: 0, review: 0 });
        s.submitted++; if (x.markedForReview) s.review++;
      });
      drafts.sort(function (a, b) { return a.updatedAt < b.updatedAt ? 1 : -1; });
      var fmap = {};
      var t = Date.now();
      Object.keys(db.flashcards).forEach(function (id) {
        var c = db.flashcards[id];
        var s = fmap[c.discipline] || (fmap[c.discipline] = { discipline: c.discipline, due: 0, seen: 0 });
        s.seen++; if (new Date(c.dueAt).getTime() <= t) s.due++;
      });
      var smap = {};
      Object.keys(db.slides).forEach(function (id) {
        var st = db.slides[id].status || "pendente";
        smap[st] = (smap[st] || 0) + 1;
      });
      return {
        attempts: attempts,
        discursive: Object.keys(dmap).map(function (k) { return dmap[k]; }),
        flashcards: Object.keys(fmap).map(function (k) { return fmap[k]; }),
        slides: Object.keys(smap).map(function (k) { return { status: k, n: smap[k] }; }),
        recent: db.recent.slice(0, 50),
        drafts: drafts,
      };
    },

    "me.questionStates": function (i) {
      var d = i && i.discipline;
      var objective = {};
      byDisc(db.attempts, d).forEach(function (a) {
        var s = objective[a.questionId] || (objective[a.questionId] = { attempts: 0, wrongCount: 0, correctCount: 0, lastCorrect: false, lastAnswer: null, lastAt: null, firstCorrect: a.correct });
        s.attempts++;
        if (a.correct) s.correctCount++; else s.wrongCount++;
        if (!s.lastAt || a.createdAt >= s.lastAt) { s.lastAt = a.createdAt; s.lastCorrect = !!a.correct; s.lastAnswer = a.answer; }
      });
      var discursive = {};
      var latest = latestByQuestion(byDisc(db.discursive, d));
      var subm = latestSubmitted(d);
      Object.keys(latest).forEach(function (qid) {
        var x = subm[qid] || latest[qid];
        discursive[qid] = {
          status: x.status, version: x.version, criteriaMet: x.criteriaMet, criteriaTotal: x.criteriaTotal,
          markedForReview: !!x.markedForReview, difficulty: x.difficulty || null, updatedAt: x.updatedAt,
        };
      });
      return { objective: objective, discursive: discursive };
    },

    "me.recordAttempt": function (i) {
      var a = { id: nextId(), questionId: i.questionId, discipline: i.discipline, answer: i.answer, correct: !!i.correct, simuladoId: i.simuladoId || null, label: i.label || null, createdAt: now() };
      db.attempts.push(a);
      if (!i.simuladoId) log("questao", i.discipline, i.questionId, i.label);
      save();
      return { id: a.id, correct: a.correct };
    },

    "me.collectiveStats": function () { return {}; },
    "me.collectiveHardest": function () { return []; },

    "me.discursiveHistory": function (i) {
      return db.discursive
        .filter(function (x) { return x.questionId === i.questionId; })
        .slice()
        .sort(function (a, b) { return a.updatedAt < b.updatedAt ? 1 : -1; });
    },
    "me.saveDraft": function (i) {
      var d = db.discursive.find(function (x) { return x.questionId === i.questionId && x.status === "rascunho"; });
      if (d) { d.text = i.text; d.updatedAt = now(); }
      else {
        d = { id: nextId(), questionId: i.questionId, discipline: i.discipline, text: i.text, status: "rascunho", version: 0, checklist: [], notes: "", difficulty: "", markedForReview: false, criteriaMet: null, criteriaTotal: null, simuladoId: null, createdAt: now(), updatedAt: now() };
        db.discursive.push(d);
      }
      save();
      return { id: d.id };
    },
    "me.submitDiscursive": function (i) {
      var version = db.discursive.filter(function (x) { return x.questionId === i.questionId && x.status === "enviada"; }).length + 1;
      var d = db.discursive.find(function (x) { return x.questionId === i.questionId && x.status === "rascunho"; });
      if (!d) {
        d = { id: nextId(), questionId: i.questionId, discipline: i.discipline, checklist: [], notes: "", difficulty: "", markedForReview: false, criteriaMet: null, criteriaTotal: null, createdAt: now() };
        db.discursive.push(d);
      }
      d.text = i.text; d.status = "enviada"; d.version = version; d.label = i.label || null; d.simuladoId = i.simuladoId || null; d.updatedAt = now();
      if (!i.simuladoId) log("discursiva", i.discipline, i.questionId, i.label);
      save();
      return { id: d.id, version: version };
    },
    "me.selfAssess": function (i) {
      var d = db.discursive.find(function (x) { return x.id === i.id; });
      if (!d) throw new Error("Resposta não encontrada");
      d.checklist = i.checklist || [];
      d.notes = i.notes || "";
      d.difficulty = i.difficulty || "";
      d.markedForReview = !!i.markedForReview;
      d.criteriaMet = d.checklist.filter(Boolean).length;
      d.criteriaTotal = d.checklist.length;
      d.updatedAt = now();
      save();
      return { id: d.id, criteriaMet: d.criteriaMet, criteriaTotal: d.criteriaTotal };
    },
    "me.missedCriteria": function (i) {
      var subm = latestSubmitted(i && i.discipline);
      return Object.keys(subm)
        .map(function (k) { return subm[k]; })
        .filter(function (x) { return x.checklist && x.checklist.length && x.checklist.some(function (c) { return !c; }); })
        .map(function (x) { return { questionId: x.questionId, discipline: x.discipline, checklist: x.checklist, criteriaMet: x.criteriaMet, criteriaTotal: x.criteriaTotal, updatedAt: x.updatedAt }; });
    },

    "me.errorReviews": function () { return db.errorReviews; },
    "me.updateErrorReview": function (i) {
      var r = db.errorReviews.find(function (x) { return x.questionId === i.questionId; });
      if (!r) { r = { id: nextId(), questionId: i.questionId, discipline: i.discipline, note: "", reviewed: false }; db.errorReviews.push(r); }
      if (i.note !== undefined) r.note = i.note;
      if (i.reviewed !== undefined) r.reviewed = !!i.reviewed;
      r.updatedAt = now();
      save();
      return r;
    },

    "me.favorites": function (i) { return byDisc(db.favorites, i && i.discipline); },
    "me.toggleFavorite": function (i) {
      var idx = db.favorites.findIndex(function (x) { return x.itemType === i.itemType && x.itemId === i.itemId; });
      var fav;
      if (idx >= 0) { db.favorites.splice(idx, 1); fav = false; }
      else { db.favorites.push({ id: nextId(), itemType: i.itemType, itemId: i.itemId, discipline: i.discipline, createdAt: now() }); fav = true; }
      save();
      return { favorited: fav };
    },

    "me.flashcardStates": function (i) {
      var d = i && i.discipline;
      return Object.keys(db.flashcards).map(function (k) { return db.flashcards[k]; }).filter(function (c) { return !d || c.discipline === d; });
    },
    "me.rateFlashcard": function (i) {
      var c = db.flashcards[i.cardId] || { cardId: i.cardId, discipline: i.discipline, reps: 0, interval: 0 };
      var iv = c.interval || 0;
      if (i.rating === "dificil") iv = 0;
      else if (i.rating === "intermediario") iv = Math.max(1, Math.round(iv * 1.5) || 1);
      else iv = Math.max(3, Math.round(iv * 2.5) || 3);
      c.interval = iv; c.reps = (c.reps || 0) + 1; c.lastRating = i.rating; c.discipline = i.discipline;
      c.lastReviewedAt = now();
      c.dueAt = new Date(Date.now() + (iv === 0 ? 10 * 6e4 : iv * DAY)).toISOString();
      db.flashcards[i.cardId] = c;
      save();
      return c;
    },

    "me.slideStates": function () { return Object.keys(db.slides).map(function (k) { return db.slides[k]; }); },
    "me.setSlide": function (i) {
      var s = db.slides[i.slideId] || { slideId: i.slideId, status: "pendente" };
      if (i.status) s.status = i.status;
      if (i.answer !== undefined) s.answer = i.answer;
      if (i.label) s.label = i.label;
      s.updatedAt = now();
      db.slides[i.slideId] = s;
      if (i.answer !== undefined) log("lamina", "patologia", i.slideId, i.label || s.label);
      save();
      return s;
    },

    "me.readingStates": function (i) {
      var d = i && i.discipline;
      return Object.keys(db.reading).map(function (k) { return db.reading[k]; }).filter(function (r) { return !d || r.discipline === d; });
    },
    "me.setReading": function (i) {
      if (!i.status || i.status === "nenhum") delete db.reading[i.chapterId];
      else db.reading[i.chapterId] = { chapterId: i.chapterId, discipline: i.discipline, status: i.status, updatedAt: now() };
      save();
      return { ok: true };
    },

    "me.createSimulado": function (i) {
      var s = {
        id: nextId(), discipline: i.discipline, title: i.title, mode: i.mode, questionIds: i.questionIds || [],
        timeMinutes: i.timeMinutes ? Number(i.timeMinutes) : null, startedAt: now(), finishedAt: null, answers: {}, result: null,
      };
      db.simulados.push(s);
      save();
      return { id: s.id };
    },
    "me.simulados": function (i) {
      return byDisc(db.simulados, i && i.discipline).slice().sort(function (a, b) { return a.startedAt < b.startedAt ? 1 : -1; });
    },
    "me.simulado": function (i) {
      return db.simulados.find(function (x) { return x.id === Number(i.id); }) || null;
    },
    "me.saveSimuladoAnswer": function (i) {
      var s = db.simulados.find(function (x) { return x.id === Number(i.id); });
      if (!s) throw new Error("Simulado não encontrado");
      s.answers[i.questionId] = i.answer;
      save();
      return { ok: true };
    },
    "me.finishSimulado": function (i) {
      var s = db.simulados.find(function (x) { return x.id === Number(i.id); });
      if (!s) throw new Error("Simulado não encontrado");
      s.finishedAt = now();
      s.result = i.result || null;
      log("simulado", s.discipline, s.id, s.title);
      save();
      return s;
    },
  };

  // --- tRPC (httpBatchLink + superjson) ---
  function unwrap(v) {
    if (v && typeof v === "object" && "json" in v) return v.json;
    return v;
  }
  function handle(paths, inputs) {
    return paths.map(function (p, idx) {
      var fn = H[p];
      try {
        if (!fn) throw new Error("Procedimento não disponível no clone: " + p);
        var out = fn(unwrap(inputs ? inputs[idx] : undefined));
        if (out === undefined) return { result: { data: { json: null, meta: { values: ["undefined"] } } } };
        return { result: { data: { json: JSON.parse(JSON.stringify(out)) } } };
      } catch (e) {
        console.warn("[local-api]", p, e);
        return { error: { json: { message: String(e && e.message || e), code: -32603, data: { code: "INTERNAL_SERVER_ERROR", httpStatus: 500, path: p } } } };
      }
    });
  }

  var realFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || String(input);
    var u;
    try { u = new URL(url, location.href); } catch (e) { return realFetch(input, init); }
    var _ti = u.pathname.indexOf("/api/trpc/");
    if (_ti < 0) return realFetch(input, init);
    var paths = decodeURIComponent(u.pathname.slice(_ti + "/api/trpc/".length)).split(",");
    var method = (init && init.method) || (input && input.method) || "GET";
    var bodyP;
    if (method.toUpperCase() === "GET") {
      var raw = u.searchParams.get("input");
      bodyP = Promise.resolve(raw ? JSON.parse(raw) : null);
    } else {
      var b = init && init.body;
      bodyP = Promise.resolve(typeof b === "string" ? (b ? JSON.parse(b) : null) : b ? new Response(b).json() : null);
    }
    return bodyP.then(function (body) {
      var batch = u.searchParams.get("batch") === "1";
      var inputs = batch ? paths.map(function (_, i) { return body ? body[i] : undefined; }) : [body];
      var res = handle(paths, inputs);
      return new Response(JSON.stringify(batch ? res : res[0]), { status: 200, headers: { "content-type": "application/json" } });
    });
  };

  // Backup manual: no console do navegador, use medufbaBackup.exportar() / medufbaBackup.importar(texto)
  window.medufbaBackup = {
    exportar: function () {
      var blob = new Blob([JSON.stringify(db, null, 2)], { type: "application/json" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "medufba-progresso-" + new Date().toISOString().slice(0, 10) + ".json";
      a.click();
    },
    importar: function (texto) {
      db = JSON.parse(texto); save(); location.reload();
    },
    apagar: function () {
      localStorage.removeItem(KEY); location.reload();
    },
  };

  // Botão discreto de backup do progresso (canto inferior esquerdo)
  function mountBackupButton() {
    var wrap = document.createElement("div");
    wrap.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:9999;font-family:'Source Sans 3',system-ui,sans-serif;font-size:14px";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.title = "Backup do progresso";
    btn.setAttribute("aria-label", "Backup do progresso");
    btn.textContent = "⇅";
    btn.style.cssText = "width:36px;height:36px;border-radius:50%;border:1px solid #ddd5c6;background:#fffdf9;color:#12485a;box-shadow:0 1px 4px rgba(0,0,0,.12);cursor:pointer;font-size:16px;opacity:.75";
    var menu = document.createElement("div");
    menu.style.cssText = "display:none;position:absolute;left:0;bottom:44px;background:#fffdf9;border:1px solid #ddd5c6;border-radius:8px;box-shadow:0 4px 16px rgba(0,0,0,.15);padding:6px;min-width:220px";
    function item(label, fn) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.style.cssText = "display:block;width:100%;text-align:left;padding:8px 10px;border:0;background:none;color:#0b2f3b;cursor:pointer;border-radius:6px";
      b.onmouseenter = function () { b.style.background = "#efeae0"; };
      b.onmouseleave = function () { b.style.background = "none"; };
      b.onclick = function () { menu.style.display = "none"; fn(); };
      menu.appendChild(b);
    }
    var note = document.createElement("div");
    note.textContent = "Seu progresso fica salvo só neste navegador.";
    note.style.cssText = "padding:6px 10px 8px;color:#5d6468;font-size:12px;border-bottom:1px solid #ece5d7;margin-bottom:4px";
    menu.appendChild(note);
    item("Exportar progresso (.json)", function () { window.medufbaBackup.exportar(); });
    item("Importar progresso…", function () {
      var inp = document.createElement("input");
      inp.type = "file"; inp.accept = "application/json,.json";
      inp.onchange = function () {
        var f = inp.files && inp.files[0]; if (!f) return;
        f.text().then(function (t) {
          try { JSON.parse(t); } catch (e) { alert("Arquivo inválido."); return; }
          if (confirm("Substituir o progresso atual pelo do arquivo?")) window.medufbaBackup.importar(t);
        });
      };
      inp.click();
    });
    item("Apagar todo o progresso", function () {
      if (confirm("Apagar respostas, favoritos, simulados e flashcards deste navegador? Não dá para desfazer.")) window.medufbaBackup.apagar();
    });
    btn.onclick = function () { menu.style.display = menu.style.display === "none" ? "block" : "none"; };
    document.addEventListener("click", function (e) { if (!wrap.contains(e.target)) menu.style.display = "none"; });
    wrap.appendChild(menu);
    wrap.appendChild(btn);
    document.body.appendChild(wrap);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountBackupButton);
  else mountBackupButton();
})();
'''

# ---------------------------------------------------------------------------
# medufba_build.py — baixa https://medufba-nztmhzya.manus.space/, detecta se
# mudou e gera um único HTML offline com as imagens originais.
# Uso: python3 -I medufba_build.py --out DIR [--known FINGERPRINT] [--force]
# Saída: linhas "STATUS=...", "FINGERPRINT=...", "STATS=...", "HTML=...".
# ---------------------------------------------------------------------------
import argparse, base64, concurrent.futures as cf, glob, hashlib, json, os, re, shutil, subprocess, sys, time

SITE = "https://medufba-nztmhzya.manus.space"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def curl(url, dest, follow=True, tries=3):
    for i in range(tries):
        cmd = ["curl", "-sS", "-m", "120", "-A", UA, "-o", dest, "-w", "%{http_code} %{content_type}"]
        if follow:
            cmd.insert(1, "-L")
        r = subprocess.run(cmd + [url], capture_output=True, text=True)
        out = r.stdout.strip().split(" ", 1)
        code = out[0] if out else "000"
        ctype = out[1] if len(out) > 1 else ""
        if r.returncode == 0 and code.startswith("2"):
            return code, ctype
        time.sleep(2 * (i + 1))
    return code, ctype


def sha(b):
    return hashlib.sha256(b).hexdigest()


def download(work):
    raw = os.path.join(work, "raw")
    for d in ("assets", "content", "manus-storage"):
        os.makedirs(os.path.join(raw, d), exist_ok=True)
    code, _ = curl(SITE + "/", os.path.join(raw, "index.html"))
    if not code.startswith("2"):
        sys.exit("ERRO: não consegui baixar a página inicial (HTTP %s)" % code)
    html = open(os.path.join(raw, "index.html"), encoding="utf-8").read()
    me = re.search(r'src="/assets/(index-[^"]+\.js)"', html)
    mc = re.search(r'href="/assets/(index-[^"]+\.css)"', html)
    if not me or not mc:
        sys.exit("ERRO: a página inicial do site original não tem mais o app esperado (site apagado ou substituído?)")
    entry, css = me.group(1), mc.group(1)

    # JS: baixa recursivamente todos os módulos referenciados
    seen = set()
    todo = [entry, css]
    while todo:
        batch = [f for f in dict.fromkeys(todo) if f not in seen]
        todo = []
        seen.update(batch)
        with cf.ThreadPoolExecutor(12) as ex:
            list(ex.map(lambda f: curl(f"{SITE}/assets/{f}", os.path.join(raw, "assets", f)), batch))
        for f in batch:
            p = os.path.join(raw, "assets", f)
            if not f.endswith(".js") or not os.path.exists(p):
                continue
            s = open(p, encoding="utf-8", errors="replace").read()
            for m in re.finditer(r'(?:\./|assets/)([A-Za-z0-9_.-]+\.(?:js|css))', s):
                if m.group(1) not in seen:
                    todo.append(m.group(1))

    ent = open(os.path.join(raw, "assets", entry), encoding="utf-8").read()
    subjects = re.findall(r'\{id:"([a-z0-9_-]+)",name:"[^"]+",short:"', ent)
    if not subjects:
        sys.exit("ERRO: lista de disciplinas não encontrada no app (estrutura mudou)")
    names = set(["assets-map"])
    for s_ in subjects:
        names.add(s_)
        names.add("apostila_" + s_)
    for m in re.finditer(r'/content/([A-Za-z0-9_-]+)\.json', " ".join(open(p, encoding="utf-8", errors="replace").read() for p in glob.glob(os.path.join(raw, "assets", "*.js")))):
        names.add(m.group(1))
    templates = set(re.findall(r'/content/([^"`]*\$\{[^"`]*)\.json', ent))
    known_t = {"${e}", "${t.id}", "apostila_${e}"}
    unknown_t = sorted(t for t in templates if t not in known_t)
    got = []
    for n in sorted(names):
        p = os.path.join(raw, "content", n + ".json")
        code, ctype = curl(f"{SITE}/content/{n}.json", p)
        if code.startswith("2") and "json" in ctype:
            got.append(n)
        elif os.path.exists(p):
            os.remove(p)

    if not any(n in got for n in subjects):
        sys.exit("ERRO: nenhum arquivo de conteúdo das disciplinas foi baixado (site apagado ou fora do ar?)")
    imgs = set()
    for p in glob.glob(os.path.join(raw, "content", "*.json")):
        imgs.update(re.findall(r'/manus-storage/[^"\\\s)]+', open(p, encoding="utf-8").read()))
    imgs = sorted(imgs)
    failed = []

    def get_img(u):
        dest = os.path.join(raw, "manus-storage", os.path.basename(u))
        code, _ = curl(SITE + u, dest)
        if not code.startswith("2") or os.path.getsize(dest) == 0:
            failed.append(u)

    with cf.ThreadPoolExecutor(12) as ex:
        list(ex.map(get_img, imgs))
    return dict(raw=raw, entry=entry, css=css, subjects=subjects, content=got, images=imgs, failed_images=failed,
                unknown_templates=unknown_t)


def fingerprint(info):
    raw = info["raw"]
    parts = ["entry:" + info["entry"], "css:" + info["css"]]
    for n in sorted(info["content"]):
        parts.append(n + ":" + sha(open(os.path.join(raw, "content", n + ".json"), "rb").read()))
    for u in info["images"]:
        p = os.path.join(raw, "manus-storage", os.path.basename(u))
        parts.append(u + ":" + (sha(open(p, "rb").read()) if os.path.exists(p) else "missing"))
    return sha("\n".join(parts).encode())[:24]


def stats(info):
    raw = info["raw"]
    out = {}
    for s_ in info["subjects"]:
        p = os.path.join(raw, "content", s_ + ".json")
        if not os.path.exists(p):
            continue
        c = json.load(open(p, encoding="utf-8"))
        d = {k: len(c.get(k) or []) for k in ("questions", "exams", "summaries", "flashcards", "topics")}
        for k in ("slides", "radioImages", "drugs"):
            if c.get(k):
                d[k] = len(c[k])
        ap = os.path.join(raw, "content", "apostila_" + s_ + ".json")
        if os.path.exists(ap):
            d["apostila_chapters"] = len(json.load(open(ap, encoding="utf-8")).get("chapters") or [])
        out[s_] = d
    sl = os.path.join(raw, "content", "patologia_slides.json")
    if os.path.exists(sl):
        out.setdefault("patologia", {})["lab_slides"] = len(json.load(open(sl, encoding="utf-8")).get("slides") or [])
    out["_images"] = len(info["images"])
    return out


def bundle(info, work):
    raw = info["raw"]
    src = os.path.join(work, "src")
    shutil.rmtree(src, ignore_errors=True)
    os.makedirs(src)
    for f in glob.glob(os.path.join(raw, "assets", "*.js")):
        shutil.copy(f, src)
    warnings = []

    # 1) desativa módulos não usados (realce de código, mermaid, wasm): mantém só telas (PascalCase)
    kept = stubbed = 0
    for f in glob.glob(os.path.join(src, "*.js")):
        s = open(f, encoding="utf-8").read()
        o = s
        s = re.sub(r'__vite__mapDeps\(\[[0-9,]*\]\)', '[]', s)

        def dyn(m):
            nonlocal kept, stubbed
            if m.group(1)[0].isupper():
                kept += 1
                return m.group(0)
            stubbed += 1
            return 'Promise.resolve({default:[]})'

        s = re.sub(r'import\("\./([A-Za-z0-9_.-]+\.js)"\)', dyn, s)
        if os.path.basename(f) == info["entry"]:
            # 2) rotas por # (necessário para abrir como arquivo)
            pats = [
                (r'([A-Za-z_$][\w$]*)=\(\)=>location\.search\b', r'\1=()=>window.__hashSearch()'),
                (r'([A-Za-z_$][\w$]*)=\(\)=>location\.pathname\b', r'\1=()=>window.__hashPath()'),
                (r'(=\(([A-Za-z_$][\w$]*),\{replace:[A-Za-z_$][\w$]*=!1,state:([A-Za-z_$][\w$]*)=null\}=\{\}\)=>history\[[^\]]+\]\(\3,""),\2\)',
                 r'\1,"#"+\2)'),
            ]
            for pat, rep in pats:
                s, n = re.subn(pat, rep, s)
                if n != 1:
                    sys.exit(f"ERRO: correção de rotas não aplicável (padrão {pat!r} casou {n}x) — o roteador do site mudou")
            s, n = re.subn(r'window\.location\.pathname\.replace\(/\\/\$/,""\)!==([A-Za-z_$][\w$]*)&&window\.location\.replace\(\1\)',
                           r'window.__hashPath().replace(/\\/$/,"")!==\1&&history.replaceState(null,"","#"+\1)', s)
            if n != 1:
                warnings.append("página 404 não adaptada (padrão mudou) — sem impacto no resto")
        if s != o:
            open(f, "w", encoding="utf-8").write(s)

    # procedimentos do backend que o clone não implementa
    procs = set()
    for f in glob.glob(os.path.join(src, "*.js")):
        procs.update(re.findall(r'\.(me|auth)\.([A-Za-z]+)\.(?:useQuery|useMutation|invalidate)', open(f, encoding="utf-8").read()))
    implemented = set(re.findall(r'"((?:me|auth)\.[A-Za-z]+)":\s*function', LOCAL_API))
    missing = sorted(f"{a}.{b}" for a, b in procs if f"{a}.{b}" not in implemented)
    if missing:
        warnings.append("funções novas do site sem suporte no clone (podem dar erro ao usar): " + ", ".join(missing))
    if info["unknown_templates"]:
        warnings.append("novos tipos de arquivo de conteúdo não reconhecidos: " + ", ".join(info["unknown_templates"]))
    if info["failed_images"]:
        warnings.append(f"{len(info['failed_images'])} imagens não baixaram")

    # 3) bundle único com esbuild
    if not os.path.exists(os.path.join(work, "node_modules", "esbuild")):
        subprocess.run(["npm", "init", "-y"], cwd=work, capture_output=True)
        r = subprocess.run(["npm", "i", "esbuild@0.24", "--silent"], cwd=work, capture_output=True, text=True)
        if r.returncode:
            sys.exit("ERRO: npm i esbuild falhou: " + r.stderr[-500:])
    out_js = os.path.join(work, "app.js")
    r = subprocess.run([os.path.join(work, "node_modules", ".bin", "esbuild"), os.path.join(src, info["entry"]), "--bundle",
                        "--format=iife", "--minify", "--target=es2020", "--outfile=" + out_js, "--log-level=error"],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit("ERRO: esbuild falhou: " + r.stderr[-2000:])
    app = open(out_js, encoding="utf-8").read()
    if "import(" in app:
        warnings.append("restou import() dinâmico no bundle")
    css = open(os.path.join(raw, "assets", info["css"]), encoding="utf-8").read()
    css = re.sub(r'@font-face\{[^}]*KaTeX[^}]*\}', '', css)
    css = re.sub(r'url\(/assets/[^)]+\)', 'none', css)
    index_html = open(os.path.join(raw, "index.html"), encoding="utf-8").read()
    title = re.search(r'<title>(.*?)</title>', index_html, re.S)
    title = title.group(1).strip() if title else "Preparatório Medicina UFBA"
    return dict(app=app, css=css, index_html=index_html, title=title, warnings=warnings, kept=kept, stubbed=stubbed)


def esc_script(s):
    return s.replace("</script", "<\\/script").replace("<!--", "<\\!--")


def esc_json(s):
    return s.replace("</", "<\\/").replace("<!--", "<\\u0021--")


def build_single(info, work, B):
    """Um único HTML que abre sem servidor (fontes, conteúdo e imagens originais embutidos)."""
    raw = info["raw"]
    app, css, index_html, title = B["app"], B["css"], B["index_html"], B["title"]
    fcss = ""
    m = re.search(r'href="(https://fonts\.googleapis\.com/css2[^"]+)"', index_html)
    if m:
        fp = os.path.join(work, "gfonts.css")
        curl(m.group(1).replace("&amp;", "&"), fp)
        gcss = open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""
        blocks = re.findall(r'/\* ([a-z-]+) \*/\s*(@font-face\s*\{[^}]*\})', gcss)
        keep = [b for sub, b in blocks if sub in ("latin", "latin-ext")]
        fdir = os.path.join(work, "fonts")
        os.makedirs(fdir, exist_ok=True)

        def furl(mm):
            u = mm.group(1)
            p = os.path.join(fdir, hashlib.md5(u.encode()).hexdigest() + ".woff2")
            if not os.path.exists(p):
                curl(u, p)
            if not os.path.exists(p) or os.path.getsize(p) == 0:
                return mm.group(0)
            return "url(data:font/woff2;base64," + base64.b64encode(open(p, "rb").read()).decode() + ")"

        fcss = re.sub(r'url\((https://[^)]+)\)', furl, "\n".join(keep))

    content_tags = []
    for n in sorted(info["content"]):
        txt = json.dumps(json.load(open(os.path.join(raw, "content", n + ".json"), encoding="utf-8")), ensure_ascii=False, separators=(",", ":"))
        content_tags.append(f'<script type="application/json" id="c-{n}">{esc_json(txt)}</script>')
    MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif", "svg": "image/svg+xml"}
    idx, tags = {}, []
    files = sorted(glob.glob(os.path.join(raw, "manus-storage", "*")))
    for i, f in enumerate(files):
        name = os.path.basename(f)
        if os.path.getsize(f) == 0:
            continue
        idx[name] = [i, MIME.get(name.rsplit(".", 1)[-1].lower(), "application/octet-stream")]
        tags.append(f'<script type="text/plain" id="i-{i}">{base64.b64encode(open(f, "rb").read()).decode()}</script>')
    html = f'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1" />
<title>{title}</title>
<style>{fcss}</style>
<style>{css}</style>
<script>{esc_script(RUNTIME_HEAD)}</script>
<script>{esc_script(LOCAL_API)}</script>
</head>
<body>
<div id="root"></div>
{chr(10).join(content_tags)}
<script type="application/json" id="img-index">{json.dumps(idx, separators=(",", ":"))}</script>
{chr(10).join(tags)}
<script>{esc_script(app)}</script>
</body>
</html>
'''
    out = os.path.join(work, "Preparatorio-Medicina-UFBA.html")
    open(out, "w", encoding="utf-8").write(html)
    return out


SITE_FILES_KEEP = {".git", "README.md", "CNAME", ".github", "tools"}


def _has_ids(lst):
    return bool(lst) and all(isinstance(x, dict) and "id" in x for x in lst)


def merge_keep(old, new, today, counter, path=""):
    """Mescla preservando o que o original removeu: itens com id que sumiram continuam,
    chaves que sumiram continuam; o que existe nos dois fica com a versão nova."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = dict(new)
        for k, v in old.items():
            if k not in new:
                out[k] = v
                counter.append(f"{path}.{k}")
            else:
                out[k] = merge_keep(v, new[k], today, counter, f"{path}.{k}")
        return out
    if isinstance(old, list) and isinstance(new, list) and _has_ids(old) and (not new or _has_ids(new)):
        new_ids = {x["id"] for x in new}
        old_by_id = {x["id"]: x for x in old}
        out = [merge_keep(old_by_id[x["id"]], x, today, counter, f"{path}[{x['id']}]") if x["id"] in old_by_id else x for x in new]
        for x in old:
            if x["id"] not in new_ids:
                y = dict(x)
                y.setdefault("_preservado", f"removido do site original; mantido aqui (detectado em {today})")
                out.append(y)
                counter.append(f"{path}[{x['id']}]")
        return out
    return new


def build_site(info, B, site, base, stats_obj):
    """Site em arquivos para hospedagem estática (GitHub Pages), com imagens originais como arquivos.
    Nunca apaga conteúdo: itens, arquivos de conteúdo e imagens removidos do original são mantidos."""
    raw = info["raw"]
    today = time.strftime("%Y-%m-%d")
    os.makedirs(site, exist_ok=True)
    # guarda o conteúdo publicado antes (é a "memória" do que já existiu)
    old_content = {}
    cdir = os.path.join(site, "content")
    for f in glob.glob(os.path.join(cdir, "*.json")):
        try:
            old_content[os.path.basename(f)[:-5]] = json.load(open(f, encoding="utf-8"))
        except Exception:
            pass
    keep_dirs = SITE_FILES_KEEP | {"content", "manus-storage"}
    for name in os.listdir(site):
        if name in keep_dirs:
            continue
        p = os.path.join(site, name)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    for d in ("content", "manus-storage"):
        os.makedirs(os.path.join(site, d), exist_ok=True)
    preserved = {}
    for n in sorted(set(info["content"]) | set(old_content)):
        dest = os.path.join(cdir, n + ".json")
        if n not in info["content"]:
            preserved[n] = ["(arquivo inteiro removido do original)"]
            continue  # arquivo sumiu do original: o antigo continua no site
        src = os.path.join(raw, "content", n + ".json")
        if n not in old_content:
            shutil.copy(src, dest)
            continue
        new = json.load(open(src, encoding="utf-8"))
        counter = []
        merged = merge_keep(old_content[n], new, today, counter)
        if counter:
            preserved[n] = counter
            json.dump(merged, open(dest, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        else:
            shutil.copy(src, dest)
    # imagens: só adiciona/atualiza, nunca remove
    for f in glob.glob(os.path.join(raw, "manus-storage", "*")):
        if os.path.getsize(f):
            shutil.copy(f, os.path.join(site, "manus-storage", os.path.basename(f)))
    info["_preserved"] = preserved
    open(os.path.join(site, "app.js"), "w", encoding="utf-8").write(B["app"])
    open(os.path.join(site, "style.css"), "w", encoding="utf-8").write(B["css"])
    fonts = re.search(r'<link href="(https://fonts\.googleapis\.com/css2[^"]+)" rel="stylesheet" />', B["index_html"])
    font_link = f'<link rel="preconnect" href="https://fonts.googleapis.com" /><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin /><link href="{fonts.group(1)}" rel="stylesheet" />' if fonts else ""
    html = f'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1" />
<meta name="robots" content="noindex, nofollow" />
<title>{B["title"]}</title>
{font_link}
<link rel="stylesheet" href="style.css" />
<script>{esc_script(RUNTIME_SITE)}</script>
<script>{esc_script(LOCAL_API)}</script>
</head>
<body>
<div id="root"></div>
<script src="app.js"></script>
</body>
</html>
'''
    open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(html)
    # endereços antigos (ex.: .../medufba/d/clinica) redirecionam para a rota com #
    redirect = f'''<!doctype html><html><head><meta charset="UTF-8"><meta name="robots" content="noindex"><title>Redirecionando…</title>
<script>(function(){{var b={json.dumps(base)};var p=location.pathname;var r=p.indexOf(b)===0?p.slice(b.length-1):"/";location.replace(b+"#"+r+location.search);}})();</script>
</head><body></body></html>
'''
    open(os.path.join(site, "404.html"), "w", encoding="utf-8").write(redirect)
    open(os.path.join(site, ".nojekyll"), "w").write("")
    open(os.path.join(site, "stats.json"), "w", encoding="utf-8").write(json.dumps(stats_obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n")
    return site


def _check_page(url, info):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["playwright indisponível — não testado"]
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    problems = []
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"]) if chrome else p.chromium.launch(args=["--no-sandbox"])
        pg = br.new_page(viewport={"width": 1200, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: m.type == "error" and "ERR_FILE_NOT_FOUND" not in m.text and "404" not in m.text
              and "fonts.g" not in m.text and errs.append(m.text[:200]))
        pg.goto(url + "#/", wait_until="load")
        pg.wait_for_timeout(2500)
        routes = ["/", "/painel", "/fontes"] + [f"/d/{s}" for s in info["subjects"]] + [f"/d/{s}/questoes" for s in info["subjects"]]
        for r in routes:
            pg.evaluate("h=>history.pushState(null,'','#'+h)", r)
            pg.wait_for_timeout(1200)
            t = pg.inner_text("body")
            if len(t) < 400 or "Page Not Found" in t:
                problems.append(f"rota {r} parece vazia/404")
        imgs_route = next((f"/d/{s}/imagens" for s in info["subjects"] if s == "dpi"), None)
        if imgs_route:
            pg.evaluate("h=>history.pushState(null,'','#'+h)", imgs_route)
            pg.wait_for_timeout(3000)
            ok = pg.evaluate("[...document.images].filter(i=>i.complete&&i.naturalWidth>0).length")
            if ok == 0:
                problems.append("nenhuma imagem carregou no banco de imagens")
        if errs:
            problems.append("erros no console: " + " | ".join(errs[:5]))
        br.close()
    return problems


def test_single(html_path, info):
    return _check_page("file://" + os.path.abspath(html_path), info)


def test_site(site, base, info):
    import http.server, threading, socketserver
    root = os.path.abspath(site)
    prefix = base.rstrip("/")

    class Hd(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def translate_path(self, path):
            path = path.split("?")[0].split("#")[0]
            if not path.startswith(prefix + "/"):
                return os.path.join(root, "__nope__")
            return os.path.join(root, *[x for x in path[len(prefix):].split("/") if x])

    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Hd)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        return _check_page(f"http://127.0.0.1:{srv.server_address[1]}{prefix}/", info)
    finally:
        srv.shutdown()


def published_at():
    """Data da última publicação do site, pelo cabeçalho Last-Modified (UTC, epoch)."""
    from email.utils import parsedate_to_datetime
    best = None
    for path in ("/", "/content/assets-map.json"):
        r = subprocess.run(["curl", "-sS", "-m", "60", "-I", "-A", UA, SITE + path], capture_output=True, text=True)
        m = re.search(r'^last-modified:\s*(.+?)\s*$', r.stdout, re.I | re.M)
        if m:
            t = parsedate_to_datetime(m.group(1)).timestamp()
            best = t if best is None else max(best, t)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="pasta de trabalho (downloads e build)")
    ap.add_argument("--site", default="", help="pasta do repositório do site (GitHub Pages) a ser regenerada")
    ap.add_argument("--base", default="/medufba/", help="caminho do site no domínio, ex.: /medufba/")
    ap.add_argument("--single", action="store_true", help="também gerar o HTML único offline")
    ap.add_argument("--known", default="", help="impressão digital da versão já entregue (pula se igual)")
    ap.add_argument("--since-hours", type=float, default=0, help="só reconstrói se o site foi publicado nas últimas N horas")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    pub = published_at()
    if pub is not None:
        print("PUBLISHED_AT=" + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(pub)))
    if a.since_hours and not a.force:
        if pub is not None and time.time() - pub > a.since_hours * 3600:
            print("STATUS=UNCHANGED")
            return
    info = download(a.out)
    fp = fingerprint(info)
    st = stats(info)
    print("FINGERPRINT=" + fp)
    print("STATS=" + json.dumps(st, ensure_ascii=False, sort_keys=True))
    if a.known and fp == a.known and not a.force:
        print("STATUS=UNCHANGED")
        return
    B = bundle(info, a.out)
    print(f"MODULES kept={B['kept']} stubbed={B['stubbed']}")
    for w in B["warnings"]:
        print("WARN=" + w)
    problems = []
    if a.site:
        prev = None
        if os.path.exists(os.path.join(a.site, "stats.json")):
            prev = json.load(open(os.path.join(a.site, "stats.json"), encoding="utf-8"))
            print("PREV_STATS=" + json.dumps(prev, ensure_ascii=False, sort_keys=True))
        gone = sorted(k for k in (prev or {}) if not k.startswith("_") and k not in info["subjects"])
        if gone:
            # o app novo não mostraria essas disciplinas: não publicar para não perder nada
            print("PROBLEM=disciplinas sumiram do site original (" + ", ".join(gone) + "); a atualização foi bloqueada para não perdê-las")
            print("STATUS=BLOCKED")
            return
        build_site(info, B, a.site, a.base, st)
        for n, items in sorted(info.get("_preserved", {}).items()):
            print(f"PRESERVED={n}: {len(items)} item(ns) removido(s) do original mantido(s) — " + ", ".join(items[:8]) + (" …" if len(items) > 8 else ""))
        problems += ["site: " + x for x in test_site(a.site, a.base, info)]
        print("SITE=" + os.path.abspath(a.site))
    if a.single or not a.site:
        html = build_single(info, a.out, B)
        problems += ["html único: " + x for x in test_single(html, info)]
        print("HTML=" + html)
        print("SIZE_MB=%.1f" % (os.path.getsize(html) / 1e6))
    for pr in problems:
        print("PROBLEM=" + pr)
    print("STATUS=" + ("CHANGED" if not problems else "CHANGED_WITH_PROBLEMS"))


if __name__ == "__main__":
    main()
