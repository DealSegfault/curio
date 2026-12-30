'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

function makeStorage() {
  const map = new Map();
  return {
    getItem: k => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: k => map.delete(k),
    clear: () => map.clear(),
  };
}

function makeNode() {
  const makeEl = () => ({
    hidden: false,
    disabled: false,
    textContent: '',
    title: '',
    onclick: null,
    _classes: new Set(),
    classList: {
      toggle(cls, on) {
        if (on) this._set.add(cls);
        else this._set.delete(cls);
      },
      contains(cls) {
        return this._set.has(cls);
      },
    },
    setAttribute(k, v) { this[k] = v; },
    removeAttribute(k) { delete this[k]; },
    querySelector(sel) {
      if (sel === 'b') return this._b;
      return null;
    },
  });
  const initEl = () => {
    const el = makeEl();
    el.classList._set = el._classes;
    const b = makeEl();
    b.classList._set = b._classes;
    el._b = b;
    return el;
  };
  const els = {
    '[data-hold]': initEl(),
    '[data-height]': initEl(),
    '[data-pen]': initEl(),
    '.mediaNext': initEl(),
    '.mediaStep': initEl(),
    '.mediaStep span': initEl(),
  };
  return {
    isConnected: true,
    dataset: {},
    _html: '',
    set innerHTML(v) { this._html = v; },
    get innerHTML() { return this._html; },
    querySelector: sel => els[sel] || null,
    els,
  };
}

function makeTimers() {
  let id = 0;
  const scheduled = new Map();
  return {
    setTimeout(fn, delay) {
      const k = ++id;
      scheduled.set(k, { fn, delay });
      return k;
    },
    clearTimeout(k) { scheduled.delete(k); },
    pendingCount() { return scheduled.size; },
    async flushOne() {
      const first = scheduled.entries().next();
      if (first.done) return false;
      const [k, { fn }] = first.value;
      scheduled.delete(k);
      await fn();
      return true;
    },
  };
}

async function main() {
  global.sessionStorage = makeStorage();
  const timers = makeTimers();
  global.setTimeout = timers.setTimeout;
  global.clearTimeout = timers.clearTimeout;
  const origUUID = global.crypto.randomUUID;
  global.crypto.randomUUID = () => '11111111-1111-4111-8111-111111111111';
  void origUUID;

  const mod = await import(pathToFileURL(path.join(__dirname, 'public/media-guide.js')).href);
  const a4 = { type: 'dessin', w: 210, h: 297 };

  // 1. Auto-detects manual height check (TP1 < 200 without dernier_cycle) and removes manualMedia button.
  {
    sessionStorage.clear();
    const calls = [];
    const media = mod.createMediaGuide(async (name) => {
      calls.push(name);
      assert.equal(name, 'lire_media_v116');
      return { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '8', outils_bruts: '7,0', feutre_1_et_2_vide: true, deux_vides: false };
    });
    const node = makeNode();
    let notifies = 0;
    media.bind(node, a4, () => notifies++);
    assert(!node.innerHTML.includes('manualMedia'), 'manualMedia button must be removed');
    assert(!/guide manuel/i.test(node.innerHTML), 'Guide manuel text must be removed');
    await media.prepare();
    assert.equal(media.ready(), true);
    assert.equal(media.restored(), true);
    assert.equal(media.raw(), '8');
    assert(node.els['[data-hold]'].classList.contains('confirmed'));
    assert(node.els['[data-height]'].classList.contains('confirmed'));
    assert.equal(node.els['[data-height]']._b.textContent, 'Mesure relue');
    assert(node.els['[data-pen]'].classList.contains('confirmed'));
    assert.equal(node.els['[data-pen]']._b.textContent, 'Logement 1');
    assert.equal(node.els['[data-pen]'].hidden, false);
    assert.equal(timers.pendingCount(), 0);
    assert(notifies > 0);
  }

  // 2. Auto-polling transitions TR1=0 -> TR1=1, TP1=200 -> TP1=9 (manual check on machine), then 0,0 -> 7,0.
  {
    sessionStorage.clear();
    const states = [
      { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true },
      { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true },
      new Error('Replace le chariot à l’origine relevée.'), // transient error while machine measures
      { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '9', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true },
      { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '9', outils_bruts: '7,0', feutre_1_et_2_vide: true, deux_vides: false },
    ];
    let idx = 0;
    const media = mod.createMediaGuide(async (name) => {
      assert.equal(name, 'lire_media_v116'); // never auto-triggers mesurer_hauteur_a4
      const next = states[Math.min(idx++, states.length - 1)];
      if (next instanceof Error) throw next;
      return next;
    });
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(media.ready(), false);
    assert.equal(node.els['.mediaNext'].hidden, true);
    assert.equal(timers.pendingCount(), 1);

    await timers.flushOne(); // TR1=1, TP1=200, deux_vides=true
    assert.equal(node.els['[data-hold]'].classList.contains('confirmed'), true);
    assert.equal(node.els['[data-height]'].classList.contains('confirmed'), false);
    assert.equal(node.els['[data-pen]'].classList.contains('confirmed'), false);
    assert.equal(node.els['[data-pen]']._b.textContent, 'À installer');
    assert.equal(node.els['.mediaNext'].hidden, false, 'Measure button must stay visible while read-only polling runs');

    await timers.flushOne(); // transient error during machine movement
    assert.equal(timers.pendingCount(), 1, 'Polling must survive transient movement error');

    await timers.flushOne(); // TP1=9 detected, still waiting for felt pen
    assert.equal(node.els['[data-height]'].classList.contains('confirmed'), true);
    assert.equal(node.els['[data-pen]'].classList.contains('confirmed'), false);
    assert.equal(node.els['[data-pen]']._b.textContent, 'À installer');
    assert.equal(media.ready(), false);
    assert.equal(timers.pendingCount(), 1);

    await timers.flushOne(); // 7,0 detected -> ready!
    assert.equal(node.els['[data-pen]'].classList.contains('confirmed'), true);
    assert.equal(node.els['[data-pen]']._b.textContent, 'Logement 1');
    assert.equal(media.ready(), true);
    assert.equal(timers.pendingCount(), 0);
  }

  // 3. prepare({force:true}) unblocks during active polling deadline and after failed measurement.
  {
    sessionStorage.clear();
    let mode = 'unready';
    let calls = [];
    const media = mod.createMediaGuide(async (name) => {
      calls.push(name);
      if (name === 'mesurer_hauteur_a4') throw new Error('Capteur bloqué');
      if (mode === 'unready') {
        return { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
      }
      return { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '8', outils_bruts: '7,0', feutre_1_et_2_vide: true, deux_vides: false };
    });
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(timers.pendingCount(), 1);
    mode = 'ready';
    await media.prepare({ force: true }); // must NOT be ignored while deadline is active
    assert.equal(media.ready(), true);
    assert.equal(timers.pendingCount(), 0);

    // Simulate failed auto-measurement -> force prepare recovers read-only detection.
    media.reset({ newMount: true });
    mode = 'unready';
    await media.prepare({ force: true });
    await node.els['.mediaNext'].onclick({ detail: 1 });
    assert(calls.includes('mesurer_hauteur_a4'));
    assert.equal(media.ready(), false);
    assert.match(node.els['.mediaStep span'].textContent, /Capteur bloqué/);
    mode = 'ready';
    await media.prepare({ force: true }); // must recover from failed phase!
    assert.equal(media.ready(), true);
  }

  // 4. Soft reset keeps last cycle detectable; newMount blocks same TP1 until changed or forced.
  {
    sessionStorage.clear();
    const nowSec = Date.now() / 1000 - 10;
    let tp = '8';
    const media = mod.createMediaGuide(async () => ({
      etat_brut: '0',
      position_brute: [0, 0, 10],
      tr1_brut: '1',
      tp1_brut: tp,
      outils_bruts: '7,0',
      feutre_1_et_2_vide: true,
      deux_vides: false,
      dernier_cycle: { id: 'cycle-1', date: nowSec },
    }));
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(media.ready(), true);

    media.reset({ newMount: false }); // e.g. after executer_perimetre
    await media.prepare();
    assert.equal(media.ready(), true, 'Soft reset must not blacklist valid cycle');

    media.reset({ newMount: true }); // explicit Nouveau montage
    await media.prepare();
    assert.equal(media.ready(), false, 'New mount must ignore same stale TP1 until re-measured or forced');
    media.stopWaiting();

    tp = '10'; // physical measurement changed value
    await media.prepare();
    assert.equal(media.ready(), true, 'Changed TP1 must auto-detect after new mount');

    media.reset({ newMount: true }); // same TP1=10, user clicks Vérifier le montage
    await media.prepare();
    assert.equal(media.ready(), false);
    await media.prepare({ force: true });
    assert.equal(media.ready(), true, 'Force verify must accept current machine state');
  }

  // 5. Concurrent check() shares inFlight promise; canPoll() stops polling; fatal error stops polling; explicit measure starts pen polling.
  {
    sessionStorage.clear();
    let reads = 0;
    let resolveRead;
    const media = mod.createMediaGuide(async (name) => {
      if (name === 'mesurer_hauteur_a4') {
        return {
          mesure_fraiche: true,
          tr1_brut: '1',
          tp1_brut: '8',
          evenement: '11111111-1111-4111-8111-111111111111',
          position_mesure: [3000, 3000, 10],
          position_finale: [0, 0, 10],
        };
      }
      reads++;
      return new Promise(r => { resolveRead = r; });
    });
    let allowPoll = true;
    const node = makeNode();
    media.bind(node, a4, () => {}, { canPoll: () => allowPoll });
    const p1 = media.check();
    const p2 = media.check();
    assert.equal(p1, p2, 'Concurrent check() must share in-flight promise');
    assert.equal(reads, 1);
    resolveRead({ etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '1', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true });
    assert.equal(await p1, true);
    assert.equal(await p2, true);

    await node.els['.mediaNext'].onclick({ detail: 1 });
    assert.equal(timers.pendingCount(), 1, 'After mesure_a4, must poll for felt pen');
    allowPoll = false;
    await timers.flushOne();
    assert.equal(timers.pendingCount(), 0, 'canPoll() === false must stop polling');
  }

  // 6. Fatal error stops polling cleanly.
  {
    sessionStorage.clear();
    const media = mod.createMediaGuide(async () => {
      throw new Error('Lecture média réservée à la Curio 2 V1.16 au repos.');
    });
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(timers.pendingCount(), 0);
    assert.match(node.els['.mediaStep span'].textContent, /V1\.16/);
  }

  // 7. Non-A4 flow calls notify on hold -> measure transition.
  {
    sessionStorage.clear();
    const media = mod.createMediaGuide(async (name) => {
      if (name === 'identifier_outils') return { etat_brut: '0', position_brute: [0, 0, 10], feutre_1_et_2_vide: true, deux_vides: false };
      if (name === 'surveiller_travail') return { status: 'idle' };
      if (name === 'calibrer_hauteur') return { lecture: { etat_brut: '0', position_brute: [0, 0, 10], feutre_1_et_2_vide: true, deux_vides: false } };
      throw new Error('unexpected ' + name);
    });
    const node = makeNode();
    let notifies = 0;
    media.bind(node, { type: 'dessin', w: 150, h: 150 }, () => notifies++);
    await media.prepare();
    assert.equal(node.els['.mediaNext'].textContent, 'Papier maintenu');
    const before = notifies;
    await node.els['.mediaNext'].onclick({ detail: 1 });
    assert(notifies > before, 'hold -> measure must call notify()');
    assert.equal(node.els['.mediaNext'].textContent, 'Mesure terminée');
    await node.els['.mediaNext'].onclick({ detail: 1 });
    assert.equal(media.ready(), true);
  }

  // 8. Wrong tool slot shows amber Outils <raw>; gravure hides [data-pen]; TR1 leading zero ('01') is accepted.
  {
    sessionStorage.clear();
    const media = mod.createMediaGuide(async () => ({
      etat_brut: '0',
      position_brute: [0, 0, 10],
      tr1_brut: '01',
      tp1_brut: '8',
      outils_bruts: '1,0',
      feutre_1_et_2_vide: false,
      deux_vides: false,
    }));
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(node.els['[data-hold]'].classList.contains('confirmed'), true, 'tr1_brut 01 must be treated as active');
    assert.equal(node.els['[data-height]'].classList.contains('confirmed'), true);
    assert.equal(node.els['[data-pen]'].classList.contains('confirmed'), false);
    assert.equal(node.els['[data-pen]']._b.textContent, 'Outils 1,0');
    assert.equal(media.ready(), false);
    media.stopWaiting();

    const gravNode = makeNode();
    media.bind(gravNode, { type: 'gravure', w: 210, h: 297 });
    assert.equal(gravNode.els['[data-pen]'].hidden, true, 'gravure must hide [data-pen]');
  }

  // 9. Non-A4 calibrer_hauteur rejects non-origin position_brute.
  {
    sessionStorage.clear();
    const media = mod.createMediaGuide(async (name) => {
      if (name === 'identifier_outils') return { etat_brut: '0', position_brute: [0, 0, 10], feutre_1_et_2_vide: true, deux_vides: false };
      if (name === 'surveiller_travail') return { status: 'idle' };
      if (name === 'calibrer_hauteur') return { lecture: { etat_brut: '0', position_brute: [10, 0, 10], feutre_1_et_2_vide: true, deux_vides: false } };
      throw new Error('unexpected ' + name);
    });
    const node = makeNode();
    media.bind(node, { type: 'dessin', w: 150, h: 150 });
    await media.prepare();
    await node.els['.mediaNext'].onclick({ detail: 1 }); // hold -> measure
    await node.els['.mediaNext'].onclick({ detail: 1 }); // calibrer_hauteur
    assert.equal(media.ready(), false);
    assert.match(node.els['.mediaStep span'].textContent, /origine relevée/);
  }

  // 10. Structural checks: no duplicate follow button in creation.js; auto-switch to suivi; stale & #launchBlocked in app.js.
  {
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    const creationCss = fs.readFileSync(path.join(__dirname, 'public/creation.css'), 'utf8');
    assert(!creationSrc.includes('data-action="follow"'), 'creation.js must not render data-action="follow"');
    assert(!creationSrc.includes("btn('follow')"), 'creation.js must not reference btn(\'follow\')');
    assert(creationSrc.includes("await ctx.navigate('suivi')"), 'creation.js validate() must navigate directly to suivi');
    assert(!creationCss.includes('data-action=follow'), 'creation.css must not contain follow button rules');
    assert(!appSrc.includes('data-action="follow"'), 'app.js must not reference data-action="follow"');
    assert(appSrc.includes('d.stale') && /const show=.*d\.stale/.test(appSrc), 'app.js show must include d.stale');
    assert(appSrc.includes('id="launchBlocked"'), 'app.js must render #launchBlocked');
  }

  // 11. Accepts 0-1 step jitter at home ([1,1,10]), rejects [2,0,10], stops polling on firmware mismatch.
  {
    sessionStorage.clear();
    const media = mod.createMediaGuide(async () => ({
      etat_brut: '0', position_brute: [1, 1, 10], tr1_brut: '1', tp1_brut: '8', outils_bruts: '7,0', feutre_1_et_2_vide: true, deux_vides: false,
    }));
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(media.ready(), true, 'Should accept [1,1,10] at home');

    const far = mod.createMediaGuide(async () => ({
      etat_brut: '0', position_brute: [2, 0, 10], tr1_brut: '1', tp1_brut: '8', outils_bruts: '7,0', feutre_1_et_2_vide: true, deux_vides: false,
    }));
    const farNode = makeNode();
    far.bind(farNode, a4);
    await far.prepare();
    assert.equal(far.ready(), false, 'Should reject [2,0,10]');
    assert.match(farNode.els['.mediaStep span'].textContent, /2,0,10/);
    far.stopWaiting();

    const wrongFw = mod.createMediaGuide(async () => {
      throw new Error('Lecture média réservée à la Curio 2 V1.16 (firmware détecté : CURIO 2 V1.14).');
    });
    const wrongFwNode = makeNode();
    wrongFw.bind(wrongFwNode, a4);
    await wrongFw.prepare();
    assert.equal(timers.pendingCount(), 0, 'Firmware mismatch must stop polling immediately');
    assert.match(wrongFwNode.els['.mediaStep span'].textContent, /firmware détecté/);
  }

  // 12. Exports reason() for every blocker state, recovers after disconnect(), and handles [1,1,10] in mesure_a4 and non-A4 calibrer_hauteur.
  {
    sessionStorage.clear();
    let mode = 'plate_off';
    const media = mod.createMediaGuide(async (name) => {
      if (name === 'mesurer_hauteur_a4') {
        return {
          mesure_fraiche: true,
          tr1_brut: '01',
          tp1_brut: '7',
          evenement: '11111111-1111-4111-8111-111111111111',
          position_mesure: [3000, 3000, 10],
          position_finale: [1, 1, 10],
        };
      }
      if (mode === 'plate_off') return { etat_brut: '0', position_brute: [1, 1, 10], tr1_brut: '0', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
      if (mode === 'unmeasured') return { etat_brut: '0', position_brute: [1, 1, 10], tr1_brut: '1', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
      if (mode === 'no_pen') return { etat_brut: '0', position_brute: [1, 1, 10], tr1_brut: '1', tp1_brut: '6', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
      return { etat_brut: '0', position_brute: [1, 1, 10], tr1_brut: '1', tp1_brut: '6', outils_bruts: '7,0', feutre_1_et_2_vide: true, deux_vides: false };
    });
    assert.equal(typeof media.reason, 'function', 'media.reason must be exported');
    const node = makeNode();
    media.bind(node, a4);
    assert.match(media.reason(), /connexion|montage/i);

    await media.prepare({ force: true });
    assert.equal(media.ready(), false);
    assert.match(media.reason(), /plateau/i);

    mode = 'unmeasured';
    await media.prepare({ force: true });
    assert.equal(media.ready(), false);
    assert.match(media.reason(), /hauteur/i);

    // mesurer_hauteur_a4 accepts tr1_brut '01' and position_finale [1,1,10]
    await node.els['.mediaNext'].onclick({ detail: 1 });
    assert.equal(media.raw(), '7');
    assert.match(media.reason(), /feutre/i);

    mode = 'no_pen';
    await media.prepare({ force: true });
    assert.equal(media.ready(), false);
    assert.match(media.reason(), /feutre/i);

    mode = 'ready';
    await media.prepare({ force: true });
    assert.equal(media.ready(), true);
    assert.equal(media.reason(), '');

    // disconnect() sets error in UI & reason(); prepare({force:true}) and prepare() both recover cleanly.
    media.disconnect();
    assert.equal(media.ready(), false);
    assert.equal(media.reason(), 'Connexion interrompue. Vérifie le montage.');
    assert.equal(node.els['.mediaStep span'].textContent, 'Connexion interrompue. Vérifie le montage.');
    await media.prepare({ force: true });
    assert.equal(media.ready(), true);
    assert.equal(media.reason(), '');
    assert.equal(node.els['[data-hold]'].classList.contains('confirmed'), true);
    assert.equal(node.els['[data-height]'].classList.contains('confirmed'), true);
    assert.equal(node.els['[data-pen]'].classList.contains('confirmed'), true);

    media.disconnect();
    await media.prepare();
    assert.equal(media.ready(), true);
    assert.equal(media.reason(), '');

    // Non-A4 calibrer_hauteur accepts [1,1,10]
    const nonA4 = mod.createMediaGuide(async (name) => {
      if (name === 'identifier_outils') return { etat_brut: '0', position_brute: [1, 1, 10], feutre_1_et_2_vide: true, deux_vides: false };
      if (name === 'surveiller_travail') return { status: 'idle' };
      if (name === 'calibrer_hauteur') return { lecture: { etat_brut: '0', position_brute: [1, 1, 10], feutre_1_et_2_vide: true, deux_vides: false } };
      throw new Error('unexpected ' + name);
    });
    const nonA4Node = makeNode();
    nonA4.bind(nonA4Node, { type: 'dessin', w: 150, h: 150 });
    await nonA4.prepare();
    await nonA4Node.els['.mediaNext'].onclick({ detail: 1 });
    await nonA4Node.els['.mediaNext'].onclick({ detail: 1 });
    assert.equal(nonA4.ready(), true);
    assert.equal(nonA4.reason(), '');
  }

  // 13. Structural checks: app.js resets repaint on navigate and tracks usbPresent; creation.js registers onLive.
  {
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    assert(appSrc.includes('let current,cleanup,live,connected=false,usbPresent=null'), 'app.js must track usbPresent');
    assert(appSrc.includes('repaint=()=>{}'), 'app.js must reset repaint on navigate');
    assert(appSrc.includes('onLive:fn=>{repaint=fn}'), 'app.js must expose onLive in ctx');
    assert(!creationSrc.includes('id="mountGuide"'), 'creation.js must not render mountGuide bar');
  }

  // 14. Layout stability checks: #cr-note sits below .cr-mat, drag caches inv, #cr-note reserves height, scrollbar-gutter is stable.
  {
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    const creationCss = fs.readFileSync(path.join(__dirname, 'public/creation.css'), 'utf8');
    const styleCss = fs.readFileSync(path.join(__dirname, 'public/style.css'), 'utf8');
    assert(creationSrc.indexOf('id="cr-note"') > creationSrc.indexOf('class="cr-mat"'), '#cr-note must appear below .cr-mat');
    assert(creationSrc.includes('point(e,drag.inv)'), 'creation.js must reuse cached drag.inv during drag');
    assert(creationSrc.includes('reset(true)'), 'creation.js must preserve #cr-note during pointermove');
    assert(!creationCss.includes('#cr-note:empty{display:none}'), 'creation.css must not collapse #cr-note with display:none');
    assert(creationCss.includes('#cr-note:empty{visibility:hidden'), 'creation.css must hide empty #cr-note with visibility:hidden');
    assert(styleCss.includes('scrollbar-gutter:stable'), 'style.css must stabilize scrollbar gutter');
  }

  // 15. live-plot.js renders bold black confirmed/partial strokes, full-canvas X/Y crosshair axes, mm badges, and clamps parked origin.
  {
    const { drawLivePath } = await import(pathToFileURL(path.join(__dirname, 'public/live-plot.js')).href);
    const makeCtx = () => {
      const strokes = [], lines = [], texts = [];
      let cur = [];
      return {
        strokes, lines, texts,
        strokeStyle: '', fillStyle: '', lineWidth: 0, lineJoin: '', lineCap: '', font: '', textBaseline: '', textAlign: '',
        clearRect() {},
        beginPath() { cur = []; },
        moveTo(x, y) { cur.push(['M', x, y]); },
        lineTo(x, y) { cur.push(['L', x, y]); lines.push([cur.at(-2), cur.at(-1)]); },
        arc() { cur.push(['A']); },
        setLineDash(d) { this._dash = d; },
        stroke() { strokes.push({ style: this.strokeStyle, width: this.lineWidth, dash: this._dash || [], ops: cur.slice() }); },
        fill() {},
        fillRect() {},
        fillText(t, x, y) { texts.push({ t, x, y }); },
      };
    };
    const trace = {
      box: [0, 0, 1000, 1000],
      paths: [
        [[0, 0], [500, 0]],
        [[500, 0], [500, 500], [1000, 500], [500, 0]], // closed loop partial stroke
        [[1000, 500], [1000, 1000]],
      ],
    };
    const g = makeCtx();
    const res = drawLivePath(g, trace, { completed: 1, position_pas: [500, 500, 11], parked: false }, 1300, 1100);
    assert.equal(res.penDown, true);
    assert(g.strokes.some(s => s.style === '#c7cfc9' && s.width === 2), 'Remaining strokes must be grey lineWidth 2');
    assert(g.strokes.some(s => s.style === '#111111' && s.width >= 4), 'Completed strokes must be bold black');
    assert(g.strokes.some(s => s.style === '#000000' && s.width >= 5), 'Partial pen-down stroke must be bold black');
    const dashed = g.strokes.find(s => s.dash.length > 0 && s.style === '#d9481f');
    assert(dashed, 'Crosshair must draw dashed X/Y axes');
    assert(dashed.ops.some(o => o[0] === 'M' && o[1] === 0) && dashed.ops.some(o => o[0] === 'L' && o[1] === 1300), 'Horizontal axis must span 0..1300');
    assert(dashed.ops.some(o => o[0] === 'M' && o[2] === 0) && dashed.ops.some(o => o[0] === 'L' && o[2] === 1100), 'Vertical axis must span 0..1100');
    assert(g.texts.some(t => /^X 25\.0 mm$/.test(t.t)), 'Must draw X mm badge');
    assert(g.texts.some(t => /^Y 25\.0 mm$/.test(t.t)), 'Must draw Y mm badge');

    const gp = makeCtx();
    const parked = drawLivePath(gp, trace, { completed: 0, parked: true }, 1300, 1100);
    assert.equal(parked.penDown, false);
    assert.deepEqual(parked.pos, [0, 0, 10]);
  }

  // 16. app.js launches directly with direct:true (no separate confirmation popup window).
  {
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    assert(appSrc.includes("direct:true"), 'app.js must pass direct:true to executer_');
  }

  // 17. Hot reload unblocked during passive polling; 403 Accès refusé stops polling; server boot salt and reloadIfIdle present.
  {
    sessionStorage.clear();
    const media = mod.createMediaGuide(async () => ({
      etat_brut: '0', position_brute: [1, 1, 10], tr1_brut: '0', tp1_brut: '200', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true,
    }));
    const node = makeNode();
    media.bind(node, a4);
    await media.prepare();
    assert.equal(timers.pendingCount(), 1, 'Passive poll must be scheduled');
    assert.equal(node.dataset.guiding, 'false', 'Passive polling must not block hot reload');
    media.stopWaiting();

    const denied = mod.createMediaGuide(async () => {
      throw new Error('Accès refusé. Recharge la fenêtre de l’atelier.');
    });
    const deniedNode = makeNode();
    denied.bind(deniedNode, a4);
    await denied.prepare();
    assert.equal(timers.pendingCount(), 0, '403 Accès refusé must stop polling immediately');

    const serverSrc = fs.readFileSync(path.join(__dirname, 'server.cjs'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    assert(serverSrc.includes('hash.update(boot)'), 'server.cjs must mix boot salt into uiVersion');
    assert(appSrc.includes('function reloadIfIdle()'), 'app.js must define reloadIfIdle');
    assert(appSrc.includes('if(r.status===403){reloadIfIdle();'), 'app.js must trigger reloadIfIdle on 403');
  }

  // 18. Resume flow: server.cjs allows reprendre_en_cours and guards auto-exit; app.js renders #resumeRun and keeps #plot visible when resumable.
  {
    const serverSrc = fs.readFileSync(path.join(__dirname, 'server.cjs'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    assert(serverSrc.includes('reprendre_en_cours'), 'server.cjs must allow reprendre_en_cours');
    assert(serverSrc.includes('!jobActive&&!clients.size'), 'server.cjs must not auto-exit during an active job');
    assert(appSrc.includes('id="resumeRun"'), 'app.js must render #resumeRun button');
    assert(appSrc.includes('show&&(active||!!d.resumable)'), 'app.js must keep #plot visible when job is resumable');
  }

  // 19. live-plot.js zoom/pan view transform, partial interpolation, and geometry-weighted ETA stability.
  {
    const { drawLivePath, createEtaTracker } = await import(pathToFileURL(path.join(__dirname, 'public/live-plot.js')).href);
    const makeCtx = () => {
      const strokes = [], texts = [];
      let cur = [];
      return {
        strokes, texts,
        strokeStyle: '', fillStyle: '', lineWidth: 0, lineJoin: '', lineCap: '', font: '', textBaseline: '', textAlign: '',
        clearRect() {}, beginPath() { cur = []; },
        moveTo(x, y) { cur.push(['M', x, y]); },
        lineTo(x, y) { cur.push(['L', x, y]); },
        arc() { cur.push(['A']); },
        setLineDash(d) { this._dash = d; },
        stroke() { strokes.push({ style: this.strokeStyle, width: this.lineWidth, dash: this._dash || [], ops: cur.slice() }); },
        fill() {}, fillRect() {}, fillText(t, x, y) { texts.push({ t, x, y }); },
      };
    };
    const trace = {
      box: [0, 0, 1000, 1000],
      paths: [
        [[0, 0], [40, 0]],         // 2 mm
        [[40, 0], [40, 40]],       // 2 mm
        [[40, 40], [2040, 40]],    // 100 mm
      ],
    };
    const g = makeCtx();
    const res = drawLivePath(g, trace, { completed: 1, position_pas: [40, 20, 11] }, 1300, 1100, {
      view: { zoom: 4, panX: -120, panY: 80 },
      pos: [40, 20, 11],
      partialIndex: 0.5,
    });
    assert.equal(res.penDown, true);
    assert(g.strokes.some(s => s.style === '#111111' && s.width < 4.6), 'Zoomed stroke width must scale down cleanly');
    assert(g.strokes.some(s => s.style === '#000000'), 'Interpolated partial stroke must render in bold black');
    assert.notEqual(res.X(500), res.X0(500), 'Zoom/pan view must transform coordinates');

    const tracker = createEtaTracker(trace, 2);
    const e1 = tracker.update(1, 1.0, 'running');
    const e2 = tracker.update(2, 2.0, 'running');
    assert(e1.eta_s > 0 && e2.eta_s > 0, 'ETA must be positive');
    assert(e2.eta_s < e1.eta_s || Math.abs(e2.eta_s - e1.eta_s) <= 2, 'Geometry-weighted ETA must decrease steadily across mixed strokes');
    assert(e2.progressPct > e1.progressPct, 'Geometry progress must advance');

    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    const styleCss = fs.readFileSync(path.join(__dirname, 'public/style.css'), 'utf8');
    assert(appSrc.includes('class="plotBar"'), 'app.js must render .plotBar zoom controls');
    assert(appSrc.includes('id="followHead"'), 'app.js must render #followHead button');
    assert(appSrc.includes('requestAnimationFrame'), 'app.js must animate smoothly with requestAnimationFrame');
    assert(appSrc.includes('createEtaTracker'), 'app.js must use createEtaTracker');
    assert(styleCss.includes('#path.dragging'), 'style.css must style grabbing cursor for pan');
  }

  // 20. Speed slider 1-10 in Création and live speed slider in Suivi calling changer_vitesse.
  {
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    const serverSrc = fs.readFileSync(path.join(__dirname, 'server.cjs'), 'utf8');
    assert(creationSrc.includes("control('speed','Vitesse du feutre',1,10,1,'')"), 'creation.js must render 1-10 speed slider');
    assert(appSrc.includes('id="liveSpeedRange"'), 'app.js must render #liveSpeedRange slider');
    assert(appSrc.includes("tool('changer_vitesse'"), 'app.js must call changer_vitesse');
    assert(serverSrc.includes('changer_vitesse'), 'server.cjs must allow changer_vitesse');
  }

  // 21. Création zoom + path simplification, Suivi Revérifier double-check button + toast, companion simplify arg.
  {
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    const creationCss = fs.readFileSync(path.join(__dirname, 'public/creation.css'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    const compSrc = fs.readFileSync(path.join(__dirname, 'companion.py'), 'utf8');
    assert(creationSrc.includes('class="cr-zoom"'), 'creation.js must render .cr-zoom toolbar');
    assert(creationSrc.includes("control('simplify','Lissage tracé'"), 'creation.js must render simplify control');
    assert(creationSrc.includes('lissage:s.simplify'), 'creation.js must pass lissage in composition');
    assert(creationCss.includes('.cr-zoom'), 'creation.css must style .cr-zoom');
    assert(appSrc.includes('id="recheckMount"'), 'app.js must render #recheckMount button');
    assert(appSrc.includes('Check effectué'), 'app.js must toast Check effectué');
    assert(compSrc.includes('args.get("simplify",0.06)'), 'companion.py must forward simplify');
  }

  // 22. End-of-job release & free mode buttons wired in server.cjs, index.html, and app.js.
  {
    const serverSrc = fs.readFileSync(path.join(__dirname, 'server.cjs'), 'utf8');
    const htmlSrc = fs.readFileSync(path.join(__dirname, 'public/index.html'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    assert(serverSrc.includes('liberer_machine'), 'server.cjs must allow liberer_machine');
    assert(!serverSrc.includes('/api/manoeuvre'), 'server.cjs must not expose /api/manoeuvre');
    assert(htmlSrc.includes('id="railRelease"'), 'index.html must render #railRelease in sidebar');
    assert(!htmlSrc.includes('id="disarm"'), 'index.html must not render #disarm button');
    assert(!htmlSrc.includes('id="lockStatus"'), 'index.html must not render #lockStatus');
    assert(/actions\.innerHTML=.*id="releaseMachine"/.test(appSrc), 'app.js must place #releaseMachine in top #actions bar');
    assert(appSrc.includes('function syncReleaseButtons()'), 'app.js must define syncReleaseButtons()');
    assert(appSrc.includes('async function runReleaseMachine()'), 'app.js must define runReleaseMachine()');
    assert(appSrc.includes('btn.hidden=active'), 'app.js must keep #releaseMachine visible whenever !active');
    assert(appSrc.includes("const canRelease=connected&&!active&&['idle','complete','stopped','error','stale'].includes(status)"), 'canRelease must not block on disarmed');
    assert(!/disarm|lockView/i.test(appSrc), 'app.js must not contain disarm/lockView UI');
    assert(appSrc.includes('remonter outils 1 & 2'), 'app.js must mention raising tools 1 & 2 in #releaseMachine');
    assert(appSrc.includes("tool('liberer_machine')"), 'app.js must call liberer_machine');
    assert(appSrc.includes('d.released===true'), 'app.js must reset media on auto-released completion');
  }

  // 23. Gravure mode: NEVER auto-validates stale TP1; real probe via mesurer_hauteur_support, polling change detection, fallback, and perimeter dry-run checks.
  {
    // 23a. TR1=0, non-felt tools, pre-existing TP1=18 -> MUST NOT auto-validate; shows Mesurer la hauteur button; click runs mesurer_hauteur_support.
    sessionStorage.clear();
    const calls = [];
    const media = mod.createMediaGuide(async (name, args) => {
      calls.push([name, args]);
      if (name === 'lire_media_v116') {
        return { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '18', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
      }
      if (name === 'mesurer_hauteur_support') {
        return {
          etat_brut: '0', mesure_fraiche: true, mode: 'support', tp1_brut: '18', tr1_brut: '0',
          evenement: args.evenement, position_mesure: [1500, 1500, 10], position_finale: [0, 0, 10],
        };
      }
      throw new Error('unexpected ' + name);
    });
    const node = makeNode();
    media.bind(node, { type: 'gravure', w: 150, h: 150 });
    assert.equal(node.els['[data-hold]'].hidden, true, 'gravure must hide [data-hold]');
    assert.equal(node.els['[data-pen]'].hidden, true, 'gravure must hide [data-pen]');
    assert.equal(node.els['[data-height]'].hidden, false, 'gravure must show [data-height]');
    await media.prepare();
    assert.equal(media.ready(), false, 'gravure must NOT blindly accept stale TP1=18');
    assert.equal(media.reason(), 'Vérifie la hauteur du support.');
    assert(!/électrostatique|plateau|feutre/i.test(media.reason()));
    assert.equal(node.els['.mediaNext'].hidden, false, 'Mesurer la hauteur button must be visible');
    assert.equal(node.els['.mediaNext'].textContent, 'Mesurer la hauteur (75 × 75 mm)');

    // prepare({force:true}) must still NOT auto-validate stale TP1
    await media.prepare({ force: true });
    assert.equal(media.ready(), false, 'force prepare in gravure must still require real probe or changed TP1');
    media.stopWaiting();

    // Clicking Mesurer la hauteur runs real probe and validates
    await node.els['.mediaNext'].onclick({ detail: 1 });
    assert(calls.some(([n, a]) => n === 'mesurer_hauteur_support' && a.x_mm === 75 && a.y_mm === 75 && a.support_pret === true));
    assert.equal(media.ready(), true);
    assert.equal(media.restored(), false);
    assert.equal(media.reason(), '');

    // 23b. TR1=0, TP1=6 -> polling detects real TP1 change 6 -> 18 automatically.
    sessionStorage.clear();
    const seq = [
      { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '6', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true },
      { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '18', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true },
    ];
    let i = 0;
    const gPoll = mod.createMediaGuide(async (name) => {
      assert.equal(name, 'lire_media_v116');
      return seq[Math.min(i++, seq.length - 1)];
    });
    const gNode = makeNode();
    gPoll.bind(gNode, { type: 'gravure', w: 210, h: 297 });
    await gPoll.prepare();
    assert.equal(gPoll.ready(), false);
    assert.equal(gNode.els['.mediaNext'].hidden, false);
    assert.equal(gNode.els['.mediaNext'].textContent, 'Mesurer la hauteur (105 × 149 mm)');
    assert.equal(gNode.dataset.guiding, 'false', 'gravure passive polling must not block hot reload');
    assert.equal(timers.pendingCount(), 1);
    const polling = timers.flushOne();
    assert.equal(gPoll.checking(), false, 'passive polling must not flip buttons to busy');
    assert.equal(gNode.els['.mediaNext'].disabled, false, 'passive polling must not disable Mesurer la hauteur');
    await polling;
    assert.equal(gPoll.ready(), true, 'changed TP1 6->18 must auto-validate');
    assert.equal(gPoll.reason(), '');
    assert.equal(timers.pendingCount(), 0);

    // 23b'. measure() (Vérifier / Revérifier) in gravure ALWAYS runs a real mesurer_hauteur_support, even when already measured.
    sessionStorage.clear();
    const reCalls = [];
    const reMedia = mod.createMediaGuide(async (name, args) => {
      reCalls.push(name);
      if (name === 'lire_media_v116') return { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '18', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
      if (name === 'mesurer_hauteur_support') return { etat_brut: '0', mesure_fraiche: true, mode: 'support', tp1_brut: '19', tr1_brut: '0', evenement: args.evenement, position_finale: [0, 0, 10] };
      throw new Error('unexpected ' + name);
    });
    reMedia.bind(makeNode(), { type: 'gravure', w: 150, h: 150 });
    let r1 = await reMedia.measure();
    assert.equal(r1.measured, true);
    assert.equal(reMedia.ready(), true);
    r1 = await reMedia.measure();
    assert.equal(r1.measured, true, 'Revérifier must re-measure');
    assert.equal(reCalls.filter(n => n === 'mesurer_hauteur_support').length, 2);
    assert.equal(reMedia.checking(), false);
    reMedia.stopWaiting();

    // 23c. Fallback to identifier_outils when lire_media_v116 fails on V1.16/TR1/TP1 in gravure -> manual Mesure terminée works.
    for (const errMsg of [
      'Lecture média réservée à la Curio 2 V1.16 (firmware détecté : CURIO 2 V1.14).',
      'Réponse TR1 non reconnue',
      'Réponse TP1 non reconnue',
    ]) {
      sessionStorage.clear();
      const fbCalls = [];
      const gFb = mod.createMediaGuide(async (name) => {
        fbCalls.push(name);
        if (name === 'lire_media_v116') throw new Error(errMsg);
        if (name === 'identifier_outils') return { etat_brut: '0', position_brute: [0, 0, 10], feutre_1_et_2_vide: false, deux_vides: true };
        if (name === 'surveiller_travail') return { status: 'idle' };
        if (name === 'calibrer_hauteur') return { lecture: { etat_brut: '0', position_brute: [0, 0, 10], feutre_1_et_2_vide: false, deux_vides: true } };
        throw new Error('unexpected ' + name);
      });
      const fbNode = makeNode();
      gFb.bind(fbNode, { type: 'gravure', w: 210, h: 297 });
      await gFb.prepare();
      assert(fbCalls.includes('lire_media_v116') && fbCalls.includes('identifier_outils'), 'gravure must fall back to identifier_outils on: ' + errMsg);
      assert.equal(gFb.ready(), false);
      assert.equal(gFb.reason(), 'Vérifie la hauteur du support.');
      assert.equal(fbNode.els['.mediaNext'].hidden, false);
      assert.equal(fbNode.els['.mediaNext'].textContent, 'Mesure terminée');
      await fbNode.els['.mediaNext'].onclick({ detail: 1 });
      assert.equal(gFb.ready(), true);
      gFb.stopWaiting();
    }

    // 23d. Fresh support cycle in dernier_cycle validates gravure directly.
    sessionStorage.clear();
    const freshMedia = mod.createMediaGuide(async () => ({
      etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '12',
      outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true,
      dernier_cycle: { id: 'sup-1', date: Date.now() / 1000 - 1, mode: 'support' },
    }));
    const freshNode = makeNode();
    freshMedia.bind(freshNode, { type: 'gravure', w: 150, h: 150 });
    await freshMedia.prepare();
    assert.equal(freshMedia.ready(), true);
    assert.equal(freshMedia.raw(), '12');

    // 23e. Switching dessin (TP1=6, TR1=1) -> gravure (TP1=6, TR1=0) does not reuse paper height.
    sessionStorage.clear();
    let curTp = '6', curTr = '1', curPen = true;
    const sw = mod.createMediaGuide(async () => ({
      etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: curTr, tp1_brut: curTp,
      outils_bruts: curPen ? '7,0' : '0,0', feutre_1_et_2_vide: curPen, deux_vides: !curPen,
    }));
    const swNode = makeNode();
    sw.bind(swNode, a4);
    await sw.prepare();
    assert.equal(sw.ready(), true);

    curTr = '0'; curPen = false;
    sw.bind(swNode, { type: 'gravure', w: 210, h: 297 });
    assert.equal(swNode.els['[data-hold]'].hidden, true);
    assert.equal(swNode.els['[data-pen]'].hidden, true);
    await sw.prepare();
    assert.equal(sw.ready(), false, 'must not reuse dessin TP1=6 in gravure');
    assert.equal(sw.reason(), 'Vérifie la hauteur du support.');
    assert(!/électrostatique|plateau|feutre/i.test(sw.reason()));
    sw.stopWaiting();

    curTp = '22';
    await sw.prepare();
    assert.equal(sw.ready(), true);

    // 23f. media.configure() updates mode without DOM node.
    sessionStorage.clear();
    const cfgMedia = mod.createMediaGuide(async (name) => {
      assert.equal(name, 'lire_media_v116');
      return { etat_brut: '0', position_brute: [0, 0, 10], tr1_brut: '0', tp1_brut: '15', outils_bruts: '0,0', feutre_1_et_2_vide: false, deux_vides: true };
    });
    assert.equal(typeof cfgMedia.configure, 'function', 'media.configure must be exported');
    cfgMedia.configure({ type: 'gravure', w: 150, h: 150 });
    assert.equal(await cfgMedia.check(), true);
    assert.equal(cfgMedia.ready(), false, 'configure+check alone in gravure must not auto-validate stale TP1');

    // 23g. Structural checks on server.cjs, creation.js and app.js for gravure flow & perimeter button.
    const serverSrc = fs.readFileSync(path.join(__dirname, 'server.cjs'), 'utf8');
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    assert(serverSrc.includes('mesurer_hauteur_support'), 'server.cjs must allow mesurer_hauteur_support');
    assert(serverSrc.includes('mettre_en_pause') && serverSrc.includes('reprendre_pause'), 'server.cjs must allow mettre_en_pause and reprendre_pause');
    assert(appSrc.includes('id="pauseRun"'), 'app.js must render #pauseRun button');
    assert(appSrc.includes("isPaused?'reprendre_pause':'mettre_en_pause'"), 'app.js must toggle mettre_en_pause and reprendre_pause');
    assert(creationSrc.includes('ctx.media.configure(s)'), 'creation.js must call ctx.media.configure(s)');
    assert(creationSrc.includes("if(s.type==='decoupe'||s.layout==='cards')"), 'creation.js must only call media.check() for decoupe or cards');
    assert(creationSrc.includes("if(s.type==='gravure'){"), 'creation.js must navigate gravure plans to suivi');
    assert(appSrc.includes("const isGravure=plan?.profil==='plexi_scotch'"), 'app.js must distinguish isGravure');
    assert(appSrc.includes('const canLaunch='), 'app.js must guard launch buttons with canLaunch');
    assert(appSrc.includes('const canGravure='), 'app.js must expose canGravure for gravure runs');
    assert(appSrc.includes('const canPerimeter='), 'app.js must expose canPerimeter for gravure dry run');
    assert(appSrc.includes('id="gravSettings"'), 'app.js must render #gravSettings panel');
    for (const id of ['gravSpeed', 'gravForce', 'gravPasses', 'gravDepth']) {
      assert(appSrc.includes(`id="${id}"`), `app.js must render #${id} slider`);
    }
    assert(appSrc.includes('fresh.gravure_disponible'), 'app.js must re-check gravure_disponible before launch');
    assert(appSrc.includes('estimateGravure'), 'app.js must compute live gravure estimate');
    assert(appSrc.includes('Temps estimé de la gravure'), 'app.js must label gravure estimate');
    assert(appSrc.includes('catch(err){toast(err.message'), 'app.js must toast launch errors instead of silently ignoring them');
    assert(appSrc.includes('id="adaptiveSpeed"'), 'app.js must render #adaptiveSpeed checkbox');
    assert(appSrc.includes('vitesse_adaptative:!!gs.adaptiveSpeed'), 'app.js must forward vitesse_adaptative');
    assert(appSrc.includes('pression:gr.pression,passes:gr.passes,profondeur:gr.profondeur'), 'app.js must forward gravure settings to executer_*');
    // ETA tracker: lifts 4x cap and adapts to live speed changes
    const { createEtaTracker } = await import(pathToFileURL(path.join(__dirname, 'public/live-plot.js')).href);
    const trace = { box: [0, 0, 200, 0], paths: Array.from({ length: 40 }, () => [[0, 0], [200, 0]]) };
    const tracker = createEtaTracker(trace, 1);
    const base = tracker.update(1, 1, 'running', 1);
    // Feed several polls reflecting ~7x slower pace than model (200s for ~37s model weight)
    let slow = base;
    for (let k = 0; k < 15; k++) slow = tracker.update(20, 280, 'running', 1);
    assert(slow.eta_s > base.eta_s * 2.5, `ETA must adapt beyond old 4x cap (base=${base.eta_s}, slow=${slow.eta_s})`);
    const faster = createEtaTracker(trace, 1);
    const e1 = faster.update(0, 0, 'running', 1);
    let e8 = e1;
    for (let k = 0; k < 10; k++) e8 = faster.update(0, 0, 'running', 8);
    assert(e8.eta_s < e1.eta_s, `speed 1->8 must reduce ETA (${e1.eta_s} -> ${e8.eta_s})`);
    assert(appSrc.includes('!canPerimeter||!setupOk()'), 'app.js must require height calibration (!setupOk()) before gravure perimeter');
    assert(appSrc.includes("profil:'plexi_scotch'"), 'app.js must call executer_perimetre with plexi_scotch in gravure');
    assert(appSrc.includes('if(!canLaunch||busy||!setupOk())return'), 'app.js click handler must check canLaunch');
  }

  // 24. Création board-snap (demis, quarts, support, autres motifs, écart, milieu, bornes, seuil) et centrage H/V indépendant.
  {
    const { snapPosition } = await import(pathToFileURL(path.join(__dirname, 'public/board-snap.js')).href);
    const bounds = [20, 20, 210, 285]; // A4 dessin: width 190 (mid 115, q1 67.5, q3 162.5), height 265 (mid 152.5, q1 86.25, q3 218.75)
    const sheetSize = { w: 210, h: 297 }; // half: x=105, y=148.5

    // 24a. Half zone (centre et bord du motif)
    const halfCenter = snapPosition(91.2, 130, { w: 50, h: 40 }, { bounds, sheetSize, threshold: 3 });
    assert.equal(halfCenter.x, 90, 'center of 50mm item must snap to zone half 115 (x=90)');
    assert(halfCenter.guides.some(g => g.axis === 'x' && g.pos === 115 && g.label === '½ zone'));

    const halfEdge = snapPosition(115.8, 130, { w: 40, h: 40 }, { bounds, sheetSize, threshold: 3 });
    assert.equal(halfEdge.x, 115, 'left edge must snap to zone half 115');
    assert(halfEdge.guides.some(g => g.axis === 'x' && g.pos === 115 && g.label === '½ zone'));

    // 24b. Quarter and three-quarter zone
    const q1 = snapPosition(48.8, 130, { w: 40, h: 40 }, { bounds, sheetSize, threshold: 3 });
    assert.equal(q1.x, 47.5, 'center must snap to ¼ zone (67.5 -> x=47.5)');
    assert(q1.guides.some(g => g.axis === 'x' && g.pos === 67.5 && g.label === '¼ zone'));

    const q3 = snapPosition(144, 196, { w: 40, h: 40 }, { bounds, sheetSize, threshold: 3 });
    assert.equal(q3.x, 142.5, 'center must snap to ¾ zone (162.5 -> x=142.5)');
    assert(q3.guides.some(g => g.axis === 'x' && g.pos === 162.5 && g.label === '¾ zone'));
    assert.equal(q3.y, 198.75, 'center must snap to ¾ zone Y (218.75 -> y=198.75)');
    assert(q3.guides.some(g => g.axis === 'y' && g.pos === 218.75 && g.label === '¾ zone'));

    // 24c. Full support half when different from useful zone
    const halfSheet = snapPosition(86.2, 127, { w: 40, h: 40 }, { bounds, sheetSize, threshold: 3 });
    assert.equal(halfSheet.x, 85, 'center must snap to full sheet half 105 (x=85)');
    assert(halfSheet.guides.some(g => g.axis === 'x' && g.pos === 105 && g.label === '½ support'));
    assert.equal(halfSheet.y, 128.5, 'center must snap to full sheet half Y 148.5 (y=128.5)');
    assert(halfSheet.guides.some(g => g.axis === 'y' && g.pos === 148.5 && g.label === '½ support'));

    // 24d. Alignment with another motif (left, center, right, top, bottom)
    const other = { x: 40, y: 50, w: 30, h: 20 };
    const alignLeft = snapPosition(40.8, 110, { w: 20, h: 20 }, { bounds, sheetSize, others: [other], threshold: 3 });
    assert.equal(alignLeft.x, 40);
    assert(alignLeft.guides.some(g => g.axis === 'x' && g.pos === 40 && g.label === 'Aligné'));

    const alignCenter = snapPosition(45.8, 110, { w: 20, h: 20 }, { bounds, sheetSize, others: [other], threshold: 3 });
    assert.equal(alignCenter.x, 45, 'center of 20mm item aligns with center 55 of other');
    assert(alignCenter.guides.some(g => g.axis === 'x' && g.pos === 55 && g.label === 'Aligné'));

    const alignRight = snapPosition(50.8, 110, { w: 20, h: 20 }, { bounds, sheetSize, others: [other], threshold: 3 });
    assert.equal(alignRight.x, 50, 'right edge aligns with 70');

    const alignTop = snapPosition(100, 50.8, { w: 20, h: 30 }, { bounds, sheetSize, others: [other], threshold: 3 });
    assert.equal(alignTop.y, 50);

    const alignBottom = snapPosition(100, 39.2, { w: 20, h: 30 }, { bounds, sheetSize, others: [other], threshold: 3 });
    assert.equal(alignBottom.y, 40, 'bottom edge aligns with 70');

    // 24e. Exact gap snap
    const gapSnap = snapPosition(75.8, 50, { w: 20, h: 20 }, { bounds, sheetSize, others: [other], gap: 5, threshold: 3 });
    assert.equal(gapSnap.x, 75, 'left edge snaps to 70 + 5 gap');
    assert(gapSnap.guides.some(g => g.axis === 'x' && g.pos === 75 && g.label === 'Écart 5 mm'));

    // 24f. Midpoint between two motifs
    const leftBox = { x: 30, y: 40, w: 20, h: 20 }; // ends at 50
    const rightBox = { x: 110, y: 40, w: 20, h: 20 }; // starts at 110 -> mid = 80
    const midSnap = snapPosition(70.8, 40, { w: 20, h: 20 }, { bounds, sheetSize, others: [leftBox, rightBox], gap: 5, threshold: 3 });
    assert.equal(midSnap.x, 70, 'center aligns to midpoint 80 between 50 and 110');
    assert(midSnap.guides.some(g => g.axis === 'x' && g.pos === 80 && g.label === 'Milieu'));

    // 24g. Never pushes item outside bounds & respects threshold
    const noOut = snapPosition(20.5, 25, { w: 50, h: 40 }, { bounds, sheetSize, others: [{ x: 10, y: 25, w: 15, h: 40 }], gap: 0, threshold: 3 });
    assert(noOut.x >= bounds[0], 'snap must never push item left of useful zone');
    assert(noOut.x + 50 <= bounds[2], 'snap must never push item right of useful zone');

    const far = snapPosition(100, 100, { w: 20, h: 20 }, { bounds: [20, 20, 210, 285], sheetSize: { w: 210, h: 297 }, threshold: 0.5 });
    assert.equal(far.x, 100, 'must not snap outside threshold');
    assert.equal(far.y, 100, 'must not snap outside threshold');
    assert.equal(far.guides.length, 0);

    // 24h. Structural checks on creation.js and creation.css
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    const creationCss = fs.readFileSync(path.join(__dirname, 'public/creation.css'), 'utf8');
    assert(creationSrc.includes("import { snapPosition } from './board-snap.js'"), 'creation.js must import board-snap.js');
    assert(creationSrc.includes('data-action="center-x"'), 'creation.js must expose center-x button');
    assert(creationSrc.includes('data-action="center-y"'), 'creation.js must expose center-y button');
    assert(!creationSrc.includes('data-action="center"'), 'old double-axis center button must be removed');
    assert(creationSrc.includes('locate(a,(l+r-a.w)/2,a.y)'), 'center-x must preserve a.y');
    assert(creationSrc.includes('locate(a,a.x,(t+b-a.h)/2)'), 'center-y must preserve a.x');
    assert(creationSrc.includes('data-action="snap"'), 'creation.js must expose Aimant snap toggle');
    assert(creationSrc.includes('e.altKey'), 'creation.js must disable snap while holding Alt');
    assert(creationCss.includes('.cr-guide'), 'creation.css must style .cr-guide');
    assert(creationCss.includes('.cr-midline'), 'creation.css must style .cr-midline');
  }

  // 25. Workspace draft persistence: server /api/draft, localStorage fallback, hydration guard, savedAt selection, and creation sheet restore.
  {
    const serverSrc = fs.readFileSync(path.join(__dirname, 'server.cjs'), 'utf8');
    const appSrc = fs.readFileSync(path.join(__dirname, 'public/app.js'), 'utf8');
    const creationSrc = fs.readFileSync(path.join(__dirname, 'public/creation.js'), 'utf8');
    assert(serverSrc.includes("route==='/api/draft'"), 'server.cjs must expose /api/draft');
    assert(serverSrc.includes('delete clean.plan;delete clean.validation;'), 'server.cjs must strip plan and validation from persisted draft');
    assert(appSrc.includes('if(!hydrated||!current)return false'), 'app.js must block saveWorkspace until hydrated');
    assert(appSrc.includes('if(reloading||!hydrated||'), 'app.js must block reloadIfIdle until hydrated');
    assert(appSrc.includes('savedAt:Date.now()'), 'app.js must timestamp saved drafts');
    assert(appSrc.includes('localStorage.setItem(draftKey,data)'), 'app.js must mirror draft to localStorage');
    assert(appSrc.includes("fetch('/api/draft'"), 'app.js must sync draft with /api/draft');
    assert(appSrc.includes('ctx={media,canPoll:canPollMedia,onLive:fn=>{repaint=fn},save:()=>queueSave()'), 'app.js must expose ctx.save');
    assert(creationSrc.includes('if(!state.source&&cur.item)state.source=cur.item'), 'creation.js must restore state.source from sheet.items');
    assert(creationSrc.includes('ctx.save?.()'), 'creation.js must trigger ctx.save on drag/position/spacing updates');
    assert(appSrc.includes("if(targetPage==='suivi')"), 'app.js must redirect suivi to creation on reload when no active/resumable job');
    assert(appSrc.includes("status!=='idle'"), 'app.js must hide stale #runInfo card when status is idle');
  }

  // 26. Agenda details formatter: renders structured metrics/objects instead of raw Composition JSON, escapes XSS, keeps plain notes.
  {
    const { formatAgendaDetails } = await import(pathToFileURL(path.join(__dirname, 'public/agenda-format.js')).href);
    const sample = [
      'Support largeur mm 150 · Support hauteur mm 150 · Marge mm 10 · Composition {"ecart":5,"objets":[{"id":"c:\\\\users\\\\jemih\\\\pictures\\\\gravures japonaises études oct 2026\\\\dessins et projetrs\\\\sage dans la bibliotheque.jpeg","methode":"equilibre","pointe":0.35,"lissage":0.06,"x":35.2,"y":30,"width":79.7,"rotation":0,"mirror":false}]} · Largeur mm 79.7 · Profil plexi_scotch · Rotation 0 · Miroir False · Geometrie ok True · Traits 591',
      'Traits 591 → 591 • déplacement à vide 24546 → 1049 mm',
      'Estimation 00:12:44 → 00:04:54 (modèle 50 mm/s + 0,35 s/trait, hors temps réel)',
    ].join('\n');
    const html = formatAgendaDetails(sample);
    assert(html.includes('<dl class="ev-metrics">'), 'must render semantic dl metrics');
    assert(html.includes('<ul class="ev-objects"'), 'must render placed objects list');
    assert(html.includes('Gravure · Plexiglas'), 'must format plexi_scotch profile');
    assert(html.includes('150 × 150 mm'), 'must combine support dimensions');
    assert(html.includes('591'), 'must display stroke count');
    assert(html.includes('−96 %'), 'must compute idle travel gain percentage');
    assert(html.includes('sage dans la bibliotheque.jpeg'), 'must show short filename');
    assert(!html.includes('{"ecart"'), 'must not leak raw JSON');
    assert(!html.toLowerCase().includes('c:\\users'), 'must not leak full filesystem path');
    assert(html.includes('<details class="ev-more">'), 'must collapse secondary technical details');
    assert(html.includes('<img class="ev-thumb" src="/api/preview?id='), 'must render object thumbnail from /api/preview');
    const withFile = formatAgendaDetails('Gravure terminée : 591 traits.', { fichier: 'C:\\dessins\\sage.jpeg' });
    assert(withFile.includes('<img class="ev-source" src="/api/preview?id='), 'must render source thumbnail when fichier is provided');
    const xss = formatAgendaDetails('Note simple <script>alert(1)</script>');
    assert(xss === '<p>Note simple &lt;script&gt;alert(1)&lt;/script&gt;</p>', 'plain text must stay escaped in <p>');
  }

  console.log('media-guide tests OK (26 scenarios)');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
