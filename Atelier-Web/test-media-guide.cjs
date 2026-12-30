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
    assert(creationSrc.includes('ctx.onLive?.(checkMount)'), 'creation.js must register onLive');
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

  console.log('media-guide tests OK (18 scenarios)');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
