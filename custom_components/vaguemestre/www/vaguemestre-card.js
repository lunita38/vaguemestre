/* Carte « Mes colis », livrée avec l'intégration Vaguemestre. */
(() => {
  const VERSION = "0.1.4";
  if (customElements.get("vaguemestre-card")) return;

  const VIDE = ["unknown", "unavailable", undefined, null, ""];
  const SRC = ["incoming_parcels", "awaiting_pickup", "en_route_to_pickup_point", "delivered_parcels", "outgoing_parcels", "outgoing_delivered_parcels"];
  const CARS = [["colis_prive", "Colis Privé"], ["mondial_relay", "Mondial Relay"], ["gls", "GLS"], ["laposte", "La Poste / Colissimo / Chronopost"], ["dhl", "DHL"], ["dpd", "DPD"], ["gofo", "GOFO"]];
  // Proposés seulement si leur intégration est installée.
  const CARS_EN_PLUS = [["ups", "UPS"], ["fedex", "FedEx"], ["colisweb", "Colisweb"], ["paack", "Paack"], ["nova_post", "Nova Post"], ["yunexpress", "YunExpress"], ["cainiao", "Cainiao"], ["fourpx", "4PX"], ["sunyou", "SunYou"], ["equick", "Equick"]];
  const SECTIONS = [["cours", "En cours"], ["relais", "À retirer / point relais"], ["livres", "Livrés récemment"], ["envoyes", "Envoyés"], ["agenda", "Agenda des livraisons"], ["liste", "Colis sans suivi"], ["delais", "Délais de livraison"], ["sources", "Fraîcheur des sources"], ["ajout", "Suivre un colis"]];
  const SURVEILLE = /^sensor\.parcel_aggregator_|^sensor\.amazon_|derniere_mise_a_jour_reussie|last_successful_update|en_attente_de_retrait|awaiting_pickup|^sensor\.prochaine_mise_a_jour_prevue_/;

  // État de l'affichage, gardé quand on quitte puis retrouve la page.
  const U = { open: {}, car: "colis_prive", per: "30", tt: "🏠", mrg: null, conf: null, err: null, version: null, cal: { t: 0, ev: null, busy: false }, todo: { key: null, items: [], busy: false } };

  const ent = k => "sensor.parcel_aggregator_" + k;
  const list0 = (st, k) => { const s = st[ent(k)]; return (s && s.attributes && s.attributes.parcels) || []; };
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const enc = s => encodeURIComponent(String(s == null ? "" : s));
  const nomDeLigne = s => String(s || "").replace(/ (La Poste|Colissimo|Chronopost|DPD|Colis Privé|Mondial Relay|GLS|DHL|GOFO|UPS|FedEx|Colisweb|Paack|Nova Post|YunExpress|Cainiao|4PX|SunYou|Equick) [A-Z0-9]{6,}$/i, "").replace(/^(🏠|📍) /u, "").trim();
  const memoire = states => Object.values(states).find(s => s.attributes && s.attributes.vaguemestre === "carte");

  /** Toute la carte, en HTML. */
  function dessiner(hass, cfg, refresh) {
    const states = hass.states;
    const MEM = memoire(states);
    const LISTE = (MEM && MEM.attributes.liste) || "todo.colis";
    const COMPTEUR = (MEM && MEM.attributes.compteur) || "counter.colis_en_pickup";
    const cache = k => (cfg.masquer || []).includes(k);
    const BLU = 'hsl(205, 85%, 55%)', AMB = 'hsl(38, 95%, 50%)', GRN = 'hsl(135, 55%, 42%)', RED = 'hsl(6, 85%, 56%)', GRY = 'hsl(220, 15%, 55%)', VIO = 'hsl(280, 60%, 58%)', ORA = 'hsl(24, 92%, 52%)';
    const HATCH = 'repeating-linear-gradient(45deg, color-mix(in srgb, var(--disabled-text-color) 25%, transparent) 0 4px, transparent 4px 8px)';
    const ic = (n, s, c) => `<ha-icon icon="${n}" style="--mdc-icon-size:${s || 16}px;width:${s || 16}px;height:${s || 16}px;margin:0;display:inline-block;${c ? 'color:' + c + ';' : ''}flex-shrink:0"></ha-icon>`;
    const mixC = c => `color-mix(in srgb, ${c} 85%, var(--primary-text-color))`;
    const chip = (c, t) => `<span style="display:inline-flex;align-items:center;padding:2px 9px;border-radius:10px;font-size:11px;font-weight:800;white-space:nowrap;color:${mixC(c)};background:color-mix(in srgb, ${c} 14%, transparent);border:1px solid color-mix(in srgb, ${c} 35%, transparent)">${esc(t)}</span>`;
    const hatchBox = t => `<div style="padding:9px;border-radius:10px;background:${HATCH};border:1px dashed var(--divider-color);font-size:12px;font-weight:700;text-align:center;color:var(--secondary-text-color)">${esc(t)}</div>`;
    const S0 = states[ent('incoming_parcels')];
    if (!S0 || VIDE.includes(S0.state)) return hatchBox('Parcel Aggregator indisponible');

    const AU_RELAIS = /(vous attend |est disponible ).{0,50}(relais|retrait|consigne|locker)/i;
    const DEJA = list0(states, 'awaiting_pickup').concat(list0(states, 'en_route_to_pickup_point')).map(p => p.barcode);
    const RELAIS = list0(states, 'incoming_parcels').filter(p => AU_RELAIS.test(p.raw_status || '') && !['delivered', 'returning', 'returned'].includes(p.status) && !DEJA.includes(p.barcode)).map(p => Object.assign({}, p, { status: 'at_pickup_point', pickup: true }));
    const EST_REMIS = /vous a (bien )?[ée]t[ée] (remis|livr[ée]|distribu[ée]|d[ée]livr[ée])/i;
    const LIVRES0 = list0(states, 'delivered_parcels').map(p => p.barcode);
    const remis = p => EST_REMIS.test(p.raw_status || '') && !['delivered', 'returning', 'returned'].includes(p.status);
    const REMIS = list0(states, 'incoming_parcels').filter(p => remis(p) && !LIVRES0.includes(p.barcode)).map(p => { const h = p.history || []; return Object.assign({}, p, { status: 'delivered', delivered: true, delivered_at: p.delivered_at || (h.length ? h[h.length - 1].timestamp : null), pickup: /relais|retrait|consigne|locker/i.test(p.raw_status) }); });
    const list = k => k === 'awaiting_pickup' ? list0(states, k).concat(RELAIS) : k === 'delivered_parcels' ? list0(states, k).concat(REMIS) : k === 'incoming_parcels' ? list0(states, k).filter(p => !remis(p)) : list0(states, k);
    const cnt = k => { const s = states[ent(k)]; return s && !['unavailable', 'unknown'].includes(s.state) ? Number(s.state) + (k === 'awaiting_pickup' ? RELAIS.length : k === 'delivered_parcels' ? REMIS.length : k === 'incoming_parcels' ? list(k).length - list0(states, k).length : 0) : 0; };
    const merge = arr => {
      const m = {}; const out = [];
      arr.forEach(p => {
        const k = p.barcode || Math.random();
        if (!m[k]) { m[k] = Object.assign({}, p); out.push(m[k]); return; }
        const q = m[k];
        Object.keys(p).forEach(f => { if (f === 'history') { if ((p.history || []).length > (q.history || []).length) q.history = p.history; } else if ((q[f] === null || q[f] === undefined || q[f] === false) && p[f]) q[f] = p[f]; });
        if (p.carrier && q.carrier !== p.carrier && q.carrier.indexOf(p.carrier) < 0) q.carrier = q.carrier + ' / ' + p.carrier;
      });
      return out;
    };
    const inc = merge(list('incoming_parcels')), pick0 = merge(list('awaiting_pickup').concat(list('en_route_to_pickup_point')));
    const idsPick = {}; pick0.forEach(p => { idsPick[p.barcode] = 1; });
    const enCours0 = inc.filter(p => !idsPick[p.barcode]);
    const GR = MEM ? MEM.attributes.fusions || [] : [];
    const GID = {}; GR.forEach(g => g.forEach(b => { GID[b] = g[0]; }));
    const RANK = { registered: 1, in_transit: 2, returning: 2, out_for_delivery: 3, problem: 4, at_pickup_point: 5, delivered: 6, returned: 6 };
    const fuse = lists => {
      const m = {}; const res = lists.map(() => []);
      lists.forEach((l, i) => l.forEach(p => {
        const g = GID[p.barcode];
        if (!g) { res[i].push(p); return; }
        const q = m[g];
        if (!q) { m[g] = Object.assign({}, p, { gid: g, members: [p] }); res[i].push(m[g]); return; }
        if (q.members.some(x => x.barcode === p.barcode)) return;
        q.members.push(p);
        if ((RANK[p.status] || 0) > (RANK[q.status] || 0)) { q.status = p.status; q.raw_status = p.raw_status; }
        Object.keys(p).forEach(f => { if (f !== 'history' && (q[f] === null || q[f] === undefined || q[f] === '' || q[f] === false) && p[f]) q[f] = p[f]; });
        const seen = {};
        q.history = (q.history || []).concat(p.history || []).filter(x => { const k = x.timestamp + '|' + x.raw_status; if (seen[k]) return false; seen[k] = 1; return true; }).sort((x, y) => new Date(x.timestamp) - new Date(y.timestamp));
        const cs = []; q.members.forEach(x => { if (x.carrier && cs.indexOf(x.carrier) < 0) cs.push(x.carrier); }); q.carrier = cs.join(' / ');
      }));
      return res;
    };
    const F1 = fuse([merge(list('delivered_parcels')), pick0, enCours0]), F2 = fuse([merge(list('outgoing_delivered_parcels')), merge(list('outgoing_parcels'))]);
    const liv = F1[0], pick = F1[1], enCours = F1[2], outL = F2[0], out = F2[1];
    const ALLP = [].concat(liv, pick, enCours);
    const OF = {}; (MEM ? MEM.attributes.commandes || [] : []).map(o => ({ n: o.nom, b: o.numeros })).forEach(o => { ALLP.forEach(p => { const c = (p.members || [p]).find(x => o.b.indexOf(x.barcode) >= 0); if (c && !OF[p.barcode]) { OF[p.barcode] = o; o.ps = (o.ps || []).concat([p]); o.k = o.k || {}; o.k[p.barcode] = c.barcode; } }); });
    const nameOf = p => { const o = OF[p.barcode]; return (o && o.n) || p.contents || p.barcode; };
    const byCmd = a => { const done = []; const res = []; a.forEach(p => { if (done.indexOf(p) >= 0) return; const o = OF[p.barcode]; (o ? a.filter(x => OF[x.barcode] === o) : [p]).forEach(x => { done.push(x); res.push(x); }); }); return res; };
    const gone = {}; [pick, enCours].forEach(l => l.forEach(p => { gone[p.gid || p.barcode] = 1; }));
    const dup = ks => { const s = {}; let d = 0; merge([].concat.apply([], ks.map(list))).forEach(p => { const k = GID[p.barcode]; if (!k) return; if (s[k] || !gone[k]) d++; s[k] = 1; }); return d; };

    const CAR = { 'colis priv': ['CP', '#a878f8', 'colis_prive'], 'mondial': ['MR', '#d00058', 'mondial_relay'], 'dpd': ['DPD', '#dc0032', '', 'dpd'], 'gls': ['GLS', '#061ab1', 'gls'], 'chronopost': ['CH', '#1e5fbf', 'laposte'], 'colissimo': ['CS', '#f8c800', 'laposte'], 'lp': ['LP', '#f8c800', 'laposte'], 'la poste': ['LP', '#f8c800', 'laposte'], 'dhl': ['DHL', '#d40511', 'dhl'], 'gofo': ['GF', '#00a676', 'gofo'], 'ups': ['UPS', '#5b3a1e', 'ups'], 'fedex': ['FX', '#4d148c', 'fedex'], 'colisweb': ['CW', '#0b7a75', 'colisweb'], 'paack': ['PK', '#3d3db4', 'paack'], 'nova post': ['NP', '#c8102e', 'nova_post'], 'yunexpress': ['YE', '#0a5bd3', 'yunexpress'], 'cainiao': ['CN', '#1a66ff', 'cainiao'], '4px': ['4PX', '#c04a00', 'fourpx'], 'sunyou': ['SY', '#8a5a00', 'sunyou'], 'equick': ['EQ', '#3b6e22', 'equick'], 'amazon': ['AZ', '#ff9900', ''] };
    const car = n => { const l = String(n || '').toLowerCase(); const k = Object.keys(CAR).find(x => l.indexOf(x) >= 0); return k ? CAR[k] : [String(n || '?').slice(0, 2).toUpperCase(), GRY, '']; };
    const STEP = { registered: 0, in_transit: 1, out_for_delivery: 2, at_pickup_point: 2, delivered: 3 };
    const STL = { registered: 'Enregistré', in_transit: 'En transit', out_for_delivery: 'En livraison', delivered: 'Livré', at_pickup_point: 'Au point relais', problem: 'Problème', returning: 'Retour expéditeur', returned: 'Retour expéditeur', unknown: 'Statut inconnu' };
    const fmtD = iso => { try { return new Date(iso).toLocaleString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); } catch (e) { return ''; } };
    const fmtS = iso => { try { const d0 = new Date(iso); if (d0.getHours() === 0 && d0.getMinutes() === 0) return d0.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }); return d0.toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); } catch (e) { return ''; } };
    const FAIL = /[ée]chec|absent|impossible|refus|tent[ée] de (vous )?livrer|tentative de livraison/i;

    const btn = (i, c, t, data) => `<div data-v="${data}" style="touch-action:manipulation;cursor:pointer;flex:1 1 calc(50% - 3px);box-sizing:border-box;min-width:0;display:flex;align-items:center;justify-content:center;gap:5px;padding:7px 6px;border-radius:10px;font-size:11.5px;font-weight:800;line-height:1.15;text-align:center;color:${mixC(c)};background:color-mix(in srgb, ${c} 12%, var(--card-background-color));border:1px solid color-mix(in srgb, ${c} 30%, var(--divider-color))">${ic(i, 15)}<span>${t}</span></div>`;
    const BOX = 'border-radius:14px;padding:10px;background:color-mix(in srgb, var(--primary-text-color) 4%, var(--card-background-color));border:1px solid var(--divider-color)';
    const steps = (n, cur, third) => `<div style="display:flex;gap:3px;margin:10px 0 2px">${['Enregistré', 'En transit', third || 'En livraison', 'Livré'].map((l, i) => `<div style="flex:1;text-align:center;font-size:10px;line-height:1.2;color:${i <= n ? 'var(--primary-text-color)' : 'var(--secondary-text-color)'};font-weight:${i === n ? 800 : 600}"><div style="height:6px;border-radius:3px;margin-bottom:4px;background:${i <= n ? (n === 3 ? GRN : (i === n && cur ? cur : BLU)) : 'color-mix(in srgb, var(--primary-text-color) 12%, transparent)'}"></div>${l}</div>`).join('')}</div>`;
    const sec = (key, defOpen, i, title, body, pre) => {
      const o = U.open[key] !== undefined ? U.open[key] : !!defOpen;
      return `<details ${o ? 'open' : ''} style="border-radius:14px;overflow:hidden;background:color-mix(in srgb, var(--primary-text-color) 3%, var(--card-background-color));border:1px solid var(--divider-color)"><summary data-v="sec|${key}" style="touch-action:manipulation;list-style:none;cursor:pointer;display:flex;align-items:center;gap:7px;padding:10px 12px;font-size:12.5px;font-weight:800;color:var(--primary-text-color);background:color-mix(in srgb, #546e7a 16%, transparent)">${ic(i, 18)}<span style="flex:1">${title}</span>${pre || ''}<span class="chev" style="display:inline-flex">${ic('mdi:chevron-down', 18)}</span></summary><div style="padding:8px 10px 10px;display:flex;flex-direction:column;gap:8px">${body}</div></details>`;
    };
    const histHtml = hh => {
      const rows = hh.slice().reverse();
      let lastDay = '';
      return `<div style="padding-left:2px">` + rows.map((x, i) => {
        const raw = x.raw_status || ''; const st = x.status;
        const bad = FAIL.test(raw) || st === 'problem';
        const cc = bad ? [RED, 'mdi:alert-circle'] : (st === 'delivered' ? [GRN, 'mdi:check-circle'] : (st === 'out_for_delivery' ? [ORA, 'mdi:truck-delivery'] : (st === 'registered' ? [GRY, 'mdi:clipboard-text-clock'] : [BLU, 'mdi:package-variant'])));
        const d = new Date(x.timestamp);
        const day = d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });
        const head = day !== lastDay ? `<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.3px;color:var(--secondary-text-color);margin:${i ? 8 : 0}px 0 6px">${esc(day)}</div>` : '';
        lastDay = day;
        const tm = (d.getHours() === 0 && d.getMinutes() === 0) ? '' : d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
        const isLast = i === rows.length - 1;
        const line = isLast ? '' : `<span style="flex:1;width:2px;min-height:10px;background:var(--divider-color)"></span>`;
        return head + `<div style="display:flex;gap:10px"><div style="display:flex;flex-direction:column;align-items:center;width:26px;flex:none"><span style="width:26px;height:26px;box-sizing:border-box;flex:none;line-height:0;border-radius:50%;display:flex;align-items:center;justify-content:center;background:color-mix(in srgb, ${cc[0]} 18%, var(--card-background-color));border:1.5px solid ${cc[0]}"><span style="display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;line-height:0"><ha-icon icon="${cc[1]}" style="display:flex;width:15px;height:15px;--mdc-icon-size:15px;margin:0;color:${cc[0]}"></ha-icon></span></span>${line}</div><div style="flex:1;min-width:0;padding-bottom:10px"><div style="font-size:12.5px;font-weight:${(bad || st === 'delivered') ? 800 : 600};color:${bad ? mixC(RED) : 'var(--primary-text-color)'};overflow-wrap:anywhere">${esc(raw)}</div>${tm ? `<div style="font-size:11px;color:var(--secondary-text-color)">${tm}</div>` : ''}</div></div>`;
      }).join('') + `</div>`;
    };
    // Code de retrait : gardé par l'intégration du transporteur dans « raw », que Parcel Aggregator ne recopie pas.
    const CODK = /^(resolved)?(pickup|pick|collect|collection|locker|parcellocker|open|opening|unlock|access|withdrawal|retrait)(code|pin|pincode)(display)?$|^(pin|pincode|shipmentpin|codederetrait|coderetrait)$/;
    const codeIn = (o, d) => { if (!o || typeof o !== 'object' || d > 4) return ''; for (const k of Object.keys(o)) { const v = o[k]; if (v && typeof v === 'object') { const r = codeIn(v, d + 1); if (r) return r; } else if (CODK.test(k.toLowerCase().replace(/[^a-z]/g, '')) && /^[A-Za-z0-9][A-Za-z0-9 -]{2,15}$/.test(String(v)) && /\d/.test(String(v))) return String(v); } return ''; };
    const CODES = {}; Object.keys(states).forEach(k => { const a = k.startsWith('sensor.') && states[k].attributes; if (!a) return; (Array.isArray(a.parcels) ? a.parcels : a.raw && a.barcode ? [a] : []).forEach(x => { const c = x && x.barcode && codeIn(x.raw, 0); if (c) CODES[x.barcode] = c; }); });
    const parcel = (p, mode) => {
      const c = car(p.carrier); const code = c[2];
      const hist = (p.history && p.history.length) ? p.history : (p.delivered_at ? [{ timestamp: p.delivered_at, status: 'delivered', raw_status: (p.pickup ? 'Colis retiré' : 'Colis livré') + ' (le transporteur ne donne pas plus de détails)' }] : []);
      const st = p.status || 'unknown';
      const prob = st === 'problem';
      const known = hist.map(h => STEP[h.status]).filter(v => v !== undefined);
      const n = STEP[st] !== undefined ? STEP[st] : (known.length ? Math.max.apply(null, known) : undefined);
      const fails = hist.filter(h => FAIL.test(h.raw_status || '')).length;
      const cmd = mode === 'out' ? null : OF[p.barcode];
      const title = (cmd && cmd.n) || p.contents || (p.sender ? 'Colis de ' + p.sender : p.barcode);
      const subP = [p.carrier, cmd && p.contents && p.contents !== title ? p.contents : '', p.sender && p.contents ? 'de ' + p.sender : '', p.receiver ? 'pour ' + p.receiver : ''].filter(Boolean).join(' · ');
      const dt = p.delivered_at ? (p.pickup ? 'retiré le ' : 'livré le ') + fmtS(p.delivered_at) : '';
      const planned = p.planned_from ? 'Prévu ' + fmtD(p.planned_from) + (p.planned_to ? ' → ' + fmtD(p.planned_to) : '') : '';
      const last = hist.length ? hist[hist.length - 1] : null;
      const col = st === 'delivered' ? GRN : (prob ? RED : (st === 'out_for_delivery' ? ORA : (st === 'at_pickup_point' ? AMB : (STL[st] && st !== 'unknown' ? BLU : GRY))));
      let days = '';
      if (hist.length && p.delivered_at) { const d = Math.round((new Date(p.delivered_at) - new Date(hist[0].timestamp)) / 86400000); if (d >= 1) days = d + ' jour' + (d > 1 ? 's' : '') + ' de trajet'; }
      const extra = [p.weight ? p.weight : '', p.dimensions ? p.dimensions : ''].filter(Boolean).join(' · ');
      const fail = fails ? `<div style="margin-top:7px;padding:6px 9px;border-radius:9px;font-size:12px;background:color-mix(in srgb, ${RED} 14%, var(--card-background-color));border:1px solid color-mix(in srgb, ${RED} 30%, transparent)">⚠️ ${fails} échec${fails > 1 ? 's' : ''} de livraison${days ? ' · ' + days : ''}</div>` : (days ? `<div style="margin-top:6px;font-size:11.5px;color:var(--secondary-text-color)">${days}</div>` : '');
      const waitD = mode === 'pick' ? Math.floor((Date.now() - (hist.length ? new Date(hist[hist.length - 1].timestamp).getTime() : Date.now())) / 86400000) : 0;
      const waitBox = waitD >= 1 ? `<div style="margin-top:7px;padding:6px 9px;border-radius:9px;font-size:12px;font-weight:700;background:color-mix(in srgb, ${waitD >= 5 ? RED : (waitD >= 3 ? AMB : GRY)} 14%, var(--card-background-color))">⏳ En attente depuis ${waitD} jour${waitD > 1 ? 's' : ''}</div>` : '';
      const key = 'h_' + p.barcode;
      const tl = hist.length ? sec(key, false, 'mdi:timeline-clock-outline', 'Historique', histHtml(hist), chip(GRY, hist.length)) : '';
      const acts = [];
      const mem = p.members && p.members.length > 1 ? p.members : null;
      const gid = p.gid || p.barcode; const side = mode === 'out' ? 'out' : 'in';
      const ed = (mem || [p]).map(x => { const k = car(x.carrier); return { c: k[2] || k[3], b: x.barcode, t: x.contents }; }).filter(x => x.c);
      const edt = ed.find(x => x.t) || ed[0];
      if (!mem && p.url) acts.push(btn('mdi:open-in-new', BLU, 'Suivi', 'url|' + enc(p.url)));
      if (edt) acts.push(btn('mdi:pencil-outline', GRY, 'Contenu', 'edit|' + enc(edt.c) + '|' + enc(edt.b) + '|' + enc(p.contents || '')));
      if (!mem && code) acts.push(btn('mdi:delete-outline', RED, 'Retirer', 'untrack|' + enc(code) + '|' + enc(p.barcode)));
      const MG = U.mrg;
      if (MEM && p.barcode && !MG) acts.push(btn('mdi:call-merge', VIO, 'Fusionner', 'mrg|' + enc(gid) + '|' + side + '|' + enc(title) + '|' + enc((cmd && cmd.k[p.barcode]) || p.barcode)));
      if (mem) acts.push(btn('mdi:call-split', GRY, 'Séparer', 'split|' + enc(gid)));
      if (cmd) acts.push(btn('mdi:link-variant-off', GRY, 'Détacher', 'cmddel|' + enc(cmd.k[p.barcode])));
      const sibs = cmd ? cmd.ps.filter(x => x !== p) : [];
      const nL = cmd ? cmd.ps.filter(x => x.status === 'delivered').length : 0;
      const cmdBox = sibs.length ? `<div style="margin-top:8px;padding:8px 10px;border-radius:10px;background:color-mix(in srgb, ${AMB} 10%, var(--card-background-color));border:1px solid color-mix(in srgb, ${AMB} 32%, var(--divider-color))"><div style="font-size:11.5px;font-weight:800;color:${mixC(AMB)}">🛒 Commande en ${cmd.ps.length} colis · ${nL} livré${nL > 1 ? 's' : ''}</div>${sibs.map(x => `<div style="display:flex;align-items:center;gap:6px;margin-top:6px"><div style="flex:1;min-width:0;font-size:12px;line-height:1.25;overflow-wrap:anywhere;color:var(--primary-text-color)"><b>${esc(x.carrier)}</b><br>${esc(x.barcode)}</div>${chip(x.status === 'delivered' ? GRN : (x.status === 'problem' ? RED : BLU), STL[x.status] || STL.unknown)}</div>`).join('')}</div>` : '';
      const memBox = mem ? `<div style="margin-top:8px;padding:8px 10px;border-radius:10px;background:color-mix(in srgb, ${VIO} 9%, var(--card-background-color));border:1px solid color-mix(in srgb, ${VIO} 28%, var(--divider-color))"><div style="font-size:11.5px;font-weight:800;color:${mixC(VIO)}">${mem.length} suivis fusionnés</div>${mem.map(x => { const k = car(x.carrier); return `<div style="display:flex;align-items:center;gap:6px;margin-top:6px"><div style="flex:1;min-width:0;font-size:12px;line-height:1.25;overflow-wrap:anywhere;color:var(--primary-text-color)"><b>${esc(x.carrier)}</b><br>${esc(x.barcode)}</div>${x.url ? `<div style="flex:none;display:flex">${btn('mdi:open-in-new', BLU, 'Suivi', 'url|' + enc(x.url))}</div>` : ''}${k[2] ? `<div style="flex:none;display:flex">${btn('mdi:delete-outline', RED, 'Retirer', 'untrack|' + enc(k[2]) + '|' + enc(x.barcode))}</div>` : ''}</div>`; }).join('')}</div>` : '';
      const big = (c, i, t, d) => `<div data-v="${d}" style="touch-action:manipulation;cursor:pointer;margin-top:8px;padding:11px;border-radius:10px;display:flex;align-items:center;justify-content:center;gap:7px;text-align:center;font-size:13px;font-weight:800;line-height:1.25;color:#fff;background:${c}">${ic(i, 18, '#fff')}<span style="min-width:0;overflow-wrap:anywhere">${t}</span></div>`;
      const mrgBox = !MG ? '' : (MG.id === gid ? `<div style="margin-top:8px;font-size:12.5px;font-weight:700;color:var(--primary-text-color)">Choisis l’autre colis dans la liste${side === 'in' && U.todo.items.length ? ', ou une ligne de « Colis sans suivi » plus bas' : ''}.</div>` + big('#546e7a', 'mdi:close', 'Annuler la fusion', 'mrgno') : (MG.side === side ? `<div style="margin-top:8px;font-size:12.5px;font-weight:700;overflow-wrap:anywhere;color:var(--primary-text-color)">Avec « ${esc(MG.t)} », c’est :</div>` + big('hsl(280, 45%, 48%)', 'mdi:call-merge', 'Le même colis (doublon)', 'mrgok|' + enc(gid)) + (side === 'in' && !(cmd && cmd.b.indexOf(MG.code) >= 0) ? big('hsl(30, 85%, 40%)', 'mdi:cart-outline', 'Un autre colis de la même commande', 'cmdadd|' + enc((cmd && cmd.k[p.barcode]) || p.barcode)) : '') : (MG.side === 'todo' && side === 'in' ? big('hsl(280, 45%, 48%)', 'mdi:call-merge', 'Fusionner avec « ' + esc(MG.t) + ' »', 'cmdtodo|' + enc(MG.id) + '|' + enc((cmd && cmd.k[p.barcode]) || p.barcode)) : '')));
      const codR = ['delivered', 'returned', 'returning'].includes(st) ? '' : [p].concat(mem || []).map(x => CODES[x.barcode]).find(Boolean) || '';
      return `<div style="${BOX}"><div style="display:flex;gap:9px;align-items:center"><div style="width:34px;height:34px;border-radius:50%;flex:none;display:grid;place-items:center;background:${c[1]};color:${c[1] === '#f8c800' ? '#222' : '#fff'};font-size:10.5px;font-weight:800">${esc(c[0])}</div><div style="flex:1;min-width:0"><div style="font-size:13.5px;font-weight:800;overflow-wrap:anywhere;color:var(--primary-text-color)">${esc(title)}</div><div style="font-size:11.5px;color:var(--secondary-text-color);overflow-wrap:anywhere">${esc(subP)}${dt ? ' · ' + esc(dt) : ''}</div></div>${chip(col, p.pickup && st === 'delivered' ? 'Retiré' : STL[st] || STL.unknown)}</div>`
        + (n !== undefined ? steps(n, prob ? RED : '', st === 'at_pickup_point' ? 'Au relais' : '') : (hist.length ? '' : `<div style="margin-top:8px">${hatchBox('Pas de détail du transporteur pour le moment')}</div>`))
        + (last && st !== 'delivered' ? `<div style="margin-top:8px;padding:8px 10px;border-radius:10px;font-size:13px;font-weight:700;background:color-mix(in srgb, ${prob ? RED : BLU} 12%, var(--card-background-color));border:1px solid color-mix(in srgb, ${prob ? RED : BLU} 28%, var(--divider-color))">${ic(prob ? 'mdi:alert-circle-outline' : 'mdi:map-marker-radius-outline', 16, prob ? RED : BLU)} ${esc(last.raw_status || '')} <span style="color:var(--secondary-text-color)">· ${esc(fmtS(last.timestamp))}</span></div>` : '')
        + (planned ? `<div style="font-size:12px;margin-top:6px;font-weight:700">${ic('mdi:calendar-clock', 14, BLU)} ${esc(planned)}</div>` : '')
        + (codR ? `<div data-codr style="margin-top:8px;padding:9px 11px;border-radius:10px;display:flex;align-items:center;gap:9px;background:color-mix(in srgb, ${AMB} 14%, var(--card-background-color));border:1px solid color-mix(in srgb, ${AMB} 40%, var(--divider-color))">${ic('mdi:lock-open-variant-outline', 22, AMB)}<div style="min-width:0"><div style="font-size:11.5px;font-weight:800;color:${mixC(AMB)}">Code de retrait</div><div style="font-size:21px;font-weight:800;letter-spacing:2px;line-height:1.2;overflow-wrap:anywhere;color:var(--primary-text-color)">${esc(codR)}</div></div></div>` : '')
        + (p.pickup_point ? `<div style="font-size:12px;margin-top:6px">${ic('mdi:store-marker-outline', 14, AMB)} ${esc(typeof p.pickup_point === 'object' ? (p.pickup_point.name || JSON.stringify(p.pickup_point)) : p.pickup_point)}</div>` : '')
        + (extra ? `<div style="font-size:11.5px;color:var(--secondary-text-color);margin-top:4px">${esc(extra)}</div>` : '')
        + fail + waitBox + cmdBox + memBox + mrgBox + `<div style="margin-top:8px">${tl}</div><div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px">${acts.join('')}</div></div>`;
    };
    const many = (a, mode, empty) => a.length ? byCmd(a).map(p => parcel(p, mode)).join('') : hatchBox(empty);

    const kpi = (n, l, g, e) => `<div style="border-radius:14px;padding:8px 2px;text-align:center;color:#fff;background:linear-gradient(135deg, ${g});min-width:0"><div style="font-size:11px;opacity:.9">${e}</div><div style="font-size:21px;font-weight:800;line-height:1.1">${n}</div><div style="font-size:10.5px;font-weight:700">${l}</div></div>`;
    const nx = states[ent('next_delivery')];
    const nxOk = nx && !['unknown', 'unavailable'].includes(nx.state);
    const upd = S0.last_updated ? fmtS(S0.last_updated) : '';
    const head = `<div style="border-radius:14px 14px 0 0;background:#546e7a;color:#fff;padding:12px 14px;position:relative;overflow:hidden"><div style="position:absolute;right:-4px;top:-10px;font-size:76px;opacity:.14">📦</div><div style="display:flex;align-items:center;gap:8px;position:relative"><div style="flex:1"><div style="font-size:17px;font-weight:800">📦 ${esc(cfg.titre || 'Mes colis')}</div><div style="font-size:11.5px;opacity:.88">Mis à jour le ${esc(upd)}</div></div><div data-v="refresh|${SRC.map(k => ent(k)).join(',')}" style="touch-action:manipulation;cursor:pointer;padding:6px 10px;border-radius:10px;background:rgba(255,255,255,.18);font-size:12px;font-weight:800;display:flex;gap:5px;align-items:center">${ic('mdi:refresh', 16, '#fff')}Actualiser</div></div></div>`;
    const kpis = `<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;padding:10px">${kpi(cnt('incoming_parcels') - dup(['incoming_parcels']), 'En route', '#1e88e5, #64b5f6', '🚚') + kpi(cnt('awaiting_pickup') + cnt('en_route_to_pickup_point') - dup(['awaiting_pickup', 'en_route_to_pickup_point']), 'À retirer', '#fb8c00, #ffb74d', '🏪') + kpi(cnt('delivered_parcels') - (merge(list('delivered_parcels')).length - liv.length), 'Livrés', '#43a047, #81c784', '✅') + kpi(cnt('outgoing_parcels') + cnt('outgoing_delivered_parcels') - (merge(list('outgoing_parcels')).length + merge(list('outgoing_delivered_parcels')).length - out.length - outL.length), 'Envoyés', '#8e24aa, #ba68c8', '📤')}</div>`;
    const fmtJ = iso => { const d = new Date(iso); return d.getHours() || d.getMinutes() ? fmtD(iso) : d.toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' }); };
    const estJour = p => { const f = p.planned_to || p.planned_from; return p.status === 'out_for_delivery' || (!!f && p.status !== 'returning' && new Date(f).toDateString() === new Date().toDateString()); };
    const duJour = enCours.filter(estJour);
    const next = duJour.length ? '' : `<div style="margin:0 10px 10px;padding:8px 10px;border-radius:10px;font-size:12.5px;background:color-mix(in srgb, ${BLU} 14%, var(--card-background-color))">🚚 Prochaine livraison : <b>${nxOk ? esc(fmtJ(nx.state)) : 'aucune date annoncée'}</b></div>`;
    const inpS = 'padding:9px;border-radius:10px;border:1px solid var(--divider-color);background:var(--card-background-color);color:var(--primary-text-color);font-size:13px';
    const carChips = `<div style="display:flex;flex-wrap:wrap;gap:6px">${CARS.concat(CARS_EN_PLUS.filter(x => hass.services && hass.services[x[0]] && hass.services[x[0]].track_parcel)).map(x => `<div data-v="pick|${x[0]}" data-car="${x[0]}" style="touch-action:manipulation;cursor:pointer;padding:7px 11px;border-radius:10px;font-size:12px;font-weight:800;border:1px solid var(--divider-color);${U.car === x[0] ? 'background:#546e7a;color:#fff' : 'color:var(--primary-text-color)'}">${x[1]}</div>`).join('')}</div>`;
    const form = `<div style="display:grid;gap:7px">${carChips}<input data-in="code" placeholder="Numéro de suivi" style="${inpS}"><input data-in="contents" placeholder="Contenu (facultatif)" style="${inpS}"><div data-v="add" style="touch-action:manipulation;cursor:pointer;text-align:center;padding:10px;border-radius:10px;background:#546e7a;color:#fff;font-size:13px;font-weight:800">Suivre ce colis</div></div>`;
    const CK = U.cal;
    if (!CK.busy && Date.now() - CK.t > 600000) {
      const h0 = hass; const s0 = new Date(); const e0 = new Date(s0.getTime() + 14 * 86400000);
      if (h0) {
        CK.busy = true;
        h0.callApi('GET', 'calendars/calendar.parcel_aggregator_deliveries?start=' + s0.toISOString() + '&end=' + e0.toISOString())
          .then(r => { CK.ev = r || []; CK.t = Date.now(); CK.busy = false; refresh(); })
          .catch(() => { CK.ev = []; CK.t = Date.now(); CK.busy = false; });
      }
    }
    const evStart = e => (e.start && (e.start.dateTime || e.start.date)) || '';
    const evFmt = s => s.length === 10 ? new Date(s + 'T12:00:00').toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' }) : fmtD(s);
    const agBody = CK.ev === null ? hatchBox('Chargement de l’agenda…') : (CK.ev.length ? CK.ev.map(e => `<div style="${BOX};display:flex;gap:8px;align-items:center">${ic('mdi:truck-delivery-outline', 20, BLU)}<div style="min-width:0"><div style="font-size:12px;font-weight:800;color:var(--primary-text-color)">${esc(evFmt(evStart(e)))}</div><div style="font-size:12px;color:var(--secondary-text-color);overflow-wrap:anywhere">${esc(e.summary || '')}</div></div></div>`).join('') : hatchBox('Aucune livraison prévue ces 14 jours'));
    const NOW = Date.now();
    const per = U.per;
    const livF = liv.filter(p => per === 'all' || !p.delivered_at || (NOW - new Date(p.delivered_at).getTime()) <= Number(per) * 86400000);
    const perChips = `<div style="display:flex;gap:6px">${[['7', '7 jours'], ['30', '30 jours'], ['all', 'Tout']].map(x => `<div data-v="per|${x[0]}" style="touch-action:manipulation;cursor:pointer;padding:6px 11px;border-radius:10px;font-size:12px;font-weight:800;border:1px solid var(--divider-color);${per === x[0] ? 'background:#546e7a;color:#fff' : 'color:var(--primary-text-color)'}">${x[1]}</div>`).join('')}</div>`;
    const lastTs = p => { const hh = p.history || []; return hh.length ? new Date(hh[hh.length - 1].timestamp).getTime() : 0; };
    const alerts = [];
    const nPick = cnt('awaiting_pickup') - dup(['awaiting_pickup']); const nCtr = states[COMPTEUR] ? Number(states[COMPTEUR].state) : null;
    const low = nCtr !== null && nCtr < nPick;
    if (low) alerts.push([RED, 'mdi:counter', 'Compteur « Colis en pickup » à ' + nCtr + ' alors que ' + nPick + ' colis attendent en point relais selon le capteur. À corriger.']);
    const nLiv = duJour.length;
    if (nLiv) { const hs = duJour.map(p => p.planned_from).filter(x => x && new Date(x).toDateString() === new Date().toDateString() && (new Date(x).getHours() || new Date(x).getMinutes())).sort((a, b) => new Date(a) - new Date(b)); alerts.push([ORA, 'mdi:truck-delivery', nLiv + (nLiv > 1 ? ' livraisons' : ' livraison') + ' aujourd’hui' + (hs.length ? ' · dès ' + new Date(hs[0]).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }) : '')]); }
    enCours.forEach(p => { const f = (p.history || []).filter(x => FAIL.test(x.raw_status || '')).pop(); if (f && NOW - new Date(f.timestamp).getTime() < 3 * 86400000) alerts.push([RED, 'mdi:alert-circle-outline', 'Échec de livraison (' + nameOf(p) + ') le ' + fmtS(f.timestamp)]); else if (!f && p.status === 'problem') alerts.push([RED, 'mdi:alert-circle-outline', 'Problème signalé (' + nameOf(p) + ') : ' + (p.raw_status || 'sans détail')]); });
    pick.forEach(p => { const d = Math.floor((NOW - (lastTs(p) || NOW)) / 86400000); if (d >= 3) alerts.push([d >= 5 ? RED : AMB, 'mdi:store-clock-outline', nameOf(p) + ' attend depuis ' + d + ' jours au point relais']); });
    const alertBox = alerts.length ? `<div style="margin:0 10px 10px;display:flex;flex-direction:column;gap:6px">${alerts.map(a => `<div style="display:flex;gap:8px;align-items:center;padding:8px 10px;border-radius:10px;font-size:12.5px;font-weight:700;background:color-mix(in srgb, ${a[0]} 14%, var(--card-background-color));border:1px solid color-mix(in srgb, ${a[0]} 35%, transparent)">${ic(a[1], 18, a[0])}<span style="min-width:0;overflow-wrap:anywhere">${esc(a[2])}</span></div>`).join('')}</div>` : '';
    const stat = {};
    liv.concat(outL).forEach(p => { const hh = p.history || []; if (!hh.length || !p.delivered_at) return; const d = (new Date(p.delivered_at).getTime() - new Date(hh[0].timestamp).getTime()) / 86400000; if (d < 0 || d > 60) return; const k = String(p.carrier || '?').split(' / ')[0]; (stat[k] = stat[k] || []).push(d); });
    const statKeys = Object.keys(stat);
    const statBody = statKeys.length ? statKeys.map(k => { const a = stat[k]; const avg = a.reduce((x, y) => x + y, 0) / a.length; return `<div style="${BOX};display:flex;gap:8px;align-items:center">${ic('mdi:timer-sand', 20, VIO)}<div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:800">${esc(k)}</div><div style="font-size:11.5px;color:var(--secondary-text-color)">${a.length} colis</div></div>${chip(VIO, avg.toFixed(1).replace('.', ',') + ' j en moyenne')}</div>`; }).join('') : hatchBox('Pas assez de colis livrés avec un historique');
    const srcIds = Object.keys(states).filter(k => /^sensor\..*(derniere_mise_a_jour_reussie|last_successful_update)/.test(k) && /(colis|amazon|dpd|gls|dhl|mondial|poste|parcel|chrono|_ups(_|$)|\.ups_)/i.test(k));
    const nextIds = Object.keys(states).filter(k => /^sensor\.prochaine_mise_a_jour_prevue_/.test(k));
    const ago = ms => { const m = Math.round(ms / 60000); return m < 1 ? 'à l’instant' : (m < 90 ? 'il y a ' + m + ' min' : (m < 2880 ? 'il y a ' + Math.round(m / 60) + ' h' : 'il y a ' + Math.round(m / 1440) + ' j')); };
    const srcBody = srcIds.length ? srcIds.map(id => { const s = states[id]; const okS = s.state && !['unknown', 'unavailable'].includes(s.state); const ms = okS ? NOW - new Date(s.state).getTime() : null; const att = s.state === 'unknown'; const col = att ? GRY : ms === null ? RED : (ms < 7200000 ? GRN : (ms < 43200000 ? AMB : RED)); const base = id.replace(/^sensor\./, '').replace(/_?(derniere_mise_a_jour_reussie|last_successful_update)_?/, ''); const nid = nextIds.find(x => x.indexOf(base) >= 0); const nxs = nid && !['unknown', 'unavailable'].includes(states[nid].state) ? 'prochaine : ' + new Date(states[nid].state).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }) : ''; const nm = String((s.attributes && s.attributes.friendly_name) || base).replace(/ (Dernière mise à jour réussie|Last successful update)$/, ''); return `<div style="${BOX};display:flex;gap:8px;align-items:center">${ic('mdi:cloud-sync-outline', 20, col)}<div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:800;overflow-wrap:anywhere">${esc(nm)}</div><div style="font-size:11.5px;color:var(--secondary-text-color)">${att ? 'aucun colis relevé' : ms === null ? 'indisponible' : ago(ms)}${nxs ? ' · ' + nxs : ''}</div></div>${chip(col, att ? 'En attente' : ms === null ? 'Échec' : (col === GRN ? 'OK' : 'Ancien'))}</div>`; }).join('') : hatchBox('Aucune source trouvée');
    const CTR = states[COMPTEUR];
    const cBtn = (s, t) => `<div data-v="svc|counter.${s}|${enc(COMPTEUR)}" style="touch-action:manipulation;cursor:pointer;width:34px;height:34px;border-radius:10px;display:grid;place-items:center;font-size:18px;font-weight:800;border:1px solid var(--divider-color);color:var(--primary-text-color)">${t}</div>`;
    const pickCounter = CTR ? `<div style="${BOX};${low ? 'border-color:' + RED + ';' : ''}display:flex;gap:8px;align-items:center">${ic('mdi:store-check-outline', 22, low ? RED : AMB)}<div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:800">Colis en pickup</div><div style="font-size:11.5px;color:${low ? mixC(RED) : 'var(--secondary-text-color)'}">${low ? 'Inférieur au capteur (' + nPick + ') : à corriger' : 'Compteur manuel · capteur : ' + nPick}</div></div>${cBtn('decrement', '−')}<div data-ctrval="1" style="min-width:26px;text-align:center;font-size:18px;font-weight:800">${esc(CTR.state)}</div>${cBtn('increment', '+')}</div>` : '';
    const TDS = states[LISTE];
    const TD = U.todo;
    const tdKey = TDS ? TDS.state + '|' + TDS.last_updated : null;
    if (TDS && !TD.busy && TD.key !== tdKey) {
      const h1 = hass; const k0 = tdKey;
      if (h1) {
        TD.busy = true;
        h1.callWS({ type: 'call_service', domain: 'todo', service: 'get_items', service_data: { entity_id: LISTE, status: 'needs_action' }, return_response: true })
          .then(r => { const x = r && r.response && r.response[LISTE]; TD.items = (x && x.items) || []; TD.key = k0; TD.busy = false; refresh(); })
          .catch(() => { TD.key = k0; TD.busy = false; });
      }
    }
    const TM = U.mrg;
    const tdBtn = (c, i, t, d) => `<div data-v="${d}" style="touch-action:manipulation;cursor:pointer;margin-top:8px;padding:9px;border-radius:10px;display:flex;align-items:center;justify-content:center;gap:7px;text-align:center;font-size:12.5px;font-weight:800;line-height:1.25;color:#fff;background:${c}">${ic(i, 17, '#fff')}<span style="min-width:0;overflow-wrap:anywhere">${t}</span></div>`;
    const tdMrg = s => {
      if (!MEM) return '';
      if (!TM) return `<div style="display:flex;margin-top:8px">${btn('mdi:call-merge', VIO, 'Fusionner avec un colis suivi', 'mrg|' + enc(s) + '|todo|' + enc(nomDeLigne(s)))}</div>`;
      if (TM.side === 'todo') return TM.id === s ? `<div style="margin-top:8px;font-size:12.5px;font-weight:700">${ALLP.length ? 'Remonte et choisis le colis suivi qui correspond.' : 'Aucun colis suivi pour le moment.'}</div>` + tdBtn('#546e7a', 'mdi:close', 'Annuler la fusion', 'mrgno') : '';
      return TM.side === 'in' ? tdBtn('hsl(280, 45%, 48%)', 'mdi:call-merge', 'Fusionner avec « ' + esc(TM.t) + ' »', 'cmdtodo|' + enc(s) + '|' + enc(TM.code)) : '';
    };
    const errBox = U.err ? `<div style="margin:0 10px 10px;padding:8px 10px;border-radius:10px;font-size:12.5px;font-weight:700;background:color-mix(in srgb, ${RED} 14%, var(--card-background-color))">${esc(U.err)}</div>` : '';
    const tdBody = (TD.items.length ? TD.items.map(i => { const m = /^(📍|🏠) /u.exec(i.summary); const pk = m && m[1] === '📍'; return `<div style="${BOX}"><div style="display:flex;gap:8px;align-items:center"><div data-v="todoDone|${enc(i.summary)}" style="touch-action:manipulation;cursor:pointer;flex:1;min-width:0;display:flex;gap:8px;align-items:center">${ic('mdi:checkbox-blank-circle-outline', 20, GRY)}<span style="flex:1;min-width:0;overflow-wrap:anywhere;font-size:13px;font-weight:700">${esc(m ? i.summary.slice(m[0].length) : i.summary)}</span></div><div data-v="todoSwap|${enc(i.summary)}" style="touch-action:manipulation;cursor:pointer;flex:none">${m ? chip(pk ? AMB : BLU, pk ? '📍 Pickup' : '🏠 Domicile') : chip(GRY, 'Préciser')}</div></div>${tdMrg(i.summary)}</div>`; }).join('') : hatchBox('Aucun colis sans suivi')) + `<div style="display:flex;gap:6px">${[['🏠', 'Domicile'], ['📍', 'Pickup']].map(x => `<div data-v="todoType|${x[0]}" style="touch-action:manipulation;cursor:pointer;flex:1;text-align:center;padding:8px;border-radius:10px;font-size:12px;font-weight:800;border:1px solid var(--divider-color);${U.tt === x[0] ? 'background:#546e7a;color:#fff' : 'color:var(--primary-text-color)'}">${x[0]} ${x[1]}</div>`).join('')}</div><div style="display:flex;gap:6px"><input data-in="todoadd" placeholder="Ajouter à la liste" style="flex:1;min-width:0;${inpS}"><div data-v="todoadd" style="touch-action:manipulation;cursor:pointer;padding:9px 14px;border-radius:10px;background:#546e7a;color:#fff;font-size:13px;font-weight:800">+</div></div>`;
    const outAll = out.concat(outL);
    const lk = (id, icn, name, g) => { const s = states[id]; const v = s && !['unavailable', 'unknown'].includes(s.state) ? s.state : '–'; return `<div data-v="more|${enc(id)}" style="touch-action:manipulation;cursor:pointer;border-radius:14px;padding:8px 12px;color:#fff;min-height:64px;box-sizing:border-box;min-width:0;background:linear-gradient(135deg, ${g})"><div style="display:flex;align-items:center;gap:8px">${ic(icn, 26, '#fff')}<span style="font-size:24px;font-weight:800">${esc(v)}</span></div><div style="font-size:12px;font-weight:700">${name}</div></div>`; };
    const amz = f => Object.keys(states).find(k => /^sensor\.amazon_/.test(k) && k.endsWith(f));
    const lkA = amz('_en_route_vers_le_point_relais'), lkB = amz('_en_attente_de_retrait');
    const lkU = states[amz('_derniere_mise_a_jour_reussie')];
    const lkMs = lkU && !VIDE.includes(lkU.state) ? NOW - new Date(lkU.state).getTime() : null;
    const lockerBox = cfg.amazon === false || !lkA || !lkB ? '' : `<div style="margin:0 10px 10px"><div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px">${lk(lkA, 'mdi:truck-fast', 'En route vers le locker', '#fb8c00, #ef6c00')}${lk(lkB, 'mdi:lock-open-variant', 'En attente au locker', '#1e88e5, #1565c0')}</div><div style="text-align:right;font-size:11px;color:var(--secondary-text-color);padding:4px 4px 0">📦 Amazon Locker · MAJ ${lkMs === null ? 'inconnue' : ago(lkMs)}</div></div>`;
    const barre = (c, i, t, d, b) => `<div style="margin:0 10px 10px;display:flex;gap:8px;align-items:center;padding:8px 10px;border-radius:10px;font-size:12.5px;font-weight:700;background:color-mix(in srgb, ${c} 14%, var(--card-background-color));border:1px solid color-mix(in srgb, ${c} 35%, transparent)">${ic(i, 18, c)}<span style="flex:1;min-width:0;overflow-wrap:anywhere">${esc(t)}</span>${d ? `<div style="flex:none;display:flex">${btn('mdi:refresh', c, b, d)}</div>` : ''}</div>`;
    const infos = (U.version && U.version !== VERSION ? barre(BLU, 'mdi:update', 'La carte (' + VERSION + ') et l’intégration (' + U.version + ') n’ont pas la même version.', 'recharger', 'Recharger') : '')
      + (!MEM ? barre(RED, 'mdi:email-off-outline', 'Vaguemestre n’est pas configuré : fusions et commandes indisponibles.') : (MEM.attributes.observation ? barre(VIO, 'mdi:eye-outline', 'Mode observation : les mails sont lus, rien n’est ajouté.') : ''));
    return `<div class="racine"><div style="border-radius:14px;overflow:hidden;background:var(--card-background-color);border:1px solid var(--divider-color)">${head}${kpis}${infos}${next}${errBox}${alertBox}${lockerBox}</div><div style="display:flex;flex-direction:column;gap:10px;margin-top:10px">`
      + (cache('cours') ? '' : sec('cours', true, 'mdi:truck-fast-outline', 'En cours', many(enCours, 'in', 'Aucun colis en route'), chip(BLU, enCours.length)))
      + (cache('relais') ? '' : sec('relais', true, 'mdi:store-marker-outline', 'À retirer / point relais', pickCounter + many(pick, 'pick', 'Rien à retirer'), chip(AMB, pick.length)))
      + (cache('livres') ? '' : sec('livres', true, 'mdi:package-variant-closed-check', 'Livrés récemment', perChips + many(livF, 'in', 'Aucun colis livré'), chip(GRN, livF.length)))
      + (cache('envoyes') ? '' : sec('envoyes', false, 'mdi:send-outline', 'Envoyés', many(outAll, 'out', 'Aucun colis envoyé'), chip(VIO, outAll.length)))
      + (cache('agenda') ? '' : sec('agenda', true, 'mdi:calendar-clock', 'Agenda des livraisons', agBody, chip(BLU, CK.ev ? CK.ev.length : '…')))
      + (cache('liste') ? '' : sec('liste', false, 'mdi:format-list-checks', 'Colis sans suivi', tdBody, chip(AMB, TD.key === null && !TD.items.length && TDS ? TDS.state : TD.items.length)))
      + (cache('delais') ? '' : sec('delais', false, 'mdi:timer-sand', 'Délais de livraison', statBody))
      + (cache('sources') ? '' : sec('sources', false, 'mdi:cloud-sync-outline', 'Fraîcheur des sources', srcBody))
      + (cache('ajout') ? '' : sec('ajout', false, 'mdi:plus-box-outline', 'Suivre un colis', form))
      + `</div></div>`;
  }

  const CSS = `
    :host { display: block; }
    .racine { text-align: left; color: var(--primary-text-color); width: 100%; min-width: 0; box-sizing: border-box; }
    summary { outline: none; user-select: none; -webkit-user-select: none; }
    summary::-webkit-details-marker { display: none; }
    details[open] > summary .chev { transform: rotate(180deg); }
    [data-v] { -webkit-tap-highlight-color: transparent; }
    input { font-family: inherit; }
    :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }`;

  class VaguemestreCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" }).innerHTML = `<style>${CSS}</style><div id="c"></div>`;
      this._zone = this.shadowRoot.getElementById("c");
      this._vus = {};
      this.shadowRoot.addEventListener("click", ev => {
        const el = ev.composedPath().find(e => e.getAttribute && e.getAttribute("data-v"));
        if (!el) return;
        ev.preventDefault();
        this._agir(el, el.getAttribute("data-v").split("|").map(decodeURIComponent));
      });
      this.shadowRoot.addEventListener("keydown", ev => {
        if (ev.key !== "Enter" || ev.target.tagName !== "INPUT") return;
        const cible = { edit: "editok", todoadd: "todoadd", code: "add", contents: "add" }[ev.target.dataset.in];
        const el = cible && this.shadowRoot.querySelector(`[data-v^="${cible}"]`);
        if (el) el.click();
      });
      this.shadowRoot.addEventListener("focusout", () => setTimeout(() => this._attend && this._dessiner(), 300));
    }

    setConfig(config) {
      this._cfg = config || {};
      this._dessiner(true);
    }

    set hass(hass) {
      const premier = !this._hass;
      this._hass = hass;
      if (premier && !U.version) this._lireVersion();
      const mem = memoire(hass.states);
      const suivis = [mem && mem.entity_id, (mem && mem.attributes.liste) || "todo.colis", (mem && mem.attributes.compteur) || "counter.colis_en_pickup"];
      let change = premier;
      for (const k of Object.keys(hass.states)) {
        if ((SURVEILLE.test(k) || suivis.includes(k)) && this._vus[k] !== hass.states[k]) { this._vus[k] = hass.states[k]; change = true; }
      }
      if (change) this._dessiner();
    }

    connectedCallback() {
      this._minuteur = setInterval(() => this._dessiner(), 60000);
      this._dessiner();
    }

    disconnectedCallback() { clearInterval(this._minuteur); }

    async _lireVersion() {
      try { U.version = (await this._hass.callWS({ type: "vaguemestre/version" })).version; } catch (e) { return; }
      if (U.version !== VERSION) this._dessiner();
    }

    _dessiner(force) {
      if (!this._hass || !this._cfg) return;
      const actif = this.shadowRoot.activeElement;
      // Jamais pendant une saisie : le texte tapé et le clavier du téléphone restent en place.
      if (!force && ((actif && actif.tagName === "INPUT") || this.shadowRoot.querySelector('[data-in="edit"]'))) { this._attend = true; return; }
      this._attend = false;
      const html = dessiner(this._hass, this._cfg, () => this._dessiner());
      if (!force && html === this._html) return;
      this._html = html;
      const textes = {};
      this.shadowRoot.querySelectorAll("[data-in]").forEach(e => { textes[e.dataset.in] = e.value; });
      this._zone.innerHTML = html;
      this.shadowRoot.querySelectorAll("[data-in]").forEach(e => { if (textes[e.dataset.in]) e.value = textes[e.dataset.in]; });
    }

    /** Appelle une action ; en cas d'échec, le dit dans la carte. */
    async _appeler(domaine, action, donnees, echec) {
      U.err = null;
      try {
        await this._hass.callService(domaine, action, donnees);
        return true;
      } catch (e) {
        U.err = (echec || "L’action n’a pas marché, réessaie.") + (e && e.message ? " (" + e.message + ")" : "");
        this._dessiner(true);
        return false;
      }
    }

    async _todo(action, donnees, optimiste) {
      const avant = U.todo.items;
      U.todo.items = optimiste(avant);
      this._dessiner(true);
      const ok = await this._appeler("todo", action, { entity_id: this._liste, ...donnees });
      if (!ok) U.todo.items = avant;
      U.todo.key = null;
      this._dessiner(true);
    }

    get _liste() {
      const mem = memoire(this._hass.states);
      return (mem && mem.attributes.liste) || "todo.colis";
    }

    _champ(nom) {
      const e = this.shadowRoot.querySelector(`[data-in="${nom}"]`);
      return e ? e.value.trim() : "";
    }

    _vider(...noms) {
      noms.forEach(n => { const e = this.shadowRoot.querySelector(`[data-in="${n}"]`); if (e) e.value = ""; });
    }

    async _agir(el, [t, a, b, c, d]) {
      const actif = this.shadowRoot.activeElement;
      if (actif && actif.blur) actif.blur();
      const fusionRatee = "La fusion n’a pas été enregistrée : rien n’est supprimé, réessaie.";
      switch (t) {
        case "sec": {
          const bloc = el.parentNode;
          bloc.open = !bloc.open;
          U.open[a] = bloc.open;
          break;
        }
        case "more":
          this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: a } }));
          break;
        case "url":
          if (/^https?:/i.test(a)) window.open(a, "_blank", "noopener");
          break;
        case "recharger":
          try { for (const k of await caches.keys()) await caches.delete(k); } catch (e) { /* cache inaccessible : le rechargement suffit */ }
          location.reload();
          break;
        case "refresh":
          el.style.opacity = ".45";
          await this._appeler("homeassistant", "update_entity", { entity_id: a.split(",") });
          el.style.opacity = "1";
          break;
        case "pick": U.car = a; this._dessiner(true); break;
        case "per": U.per = a; this._dessiner(true); break;
        case "todoType": U.tt = a; this._dessiner(true); break;
        case "svc": {
          const v = el.parentNode.querySelector("[data-ctrval]");
          const actuel = Number(v.textContent);
          const [domaine, action] = a.split(".");
          if (action === "decrement" && actuel <= 0) return;
          v.textContent = String(actuel + (action === "increment" ? 1 : -1));
          if (!(await this._appeler(domaine, action, { entity_id: b }))) this._dessiner(true);
          break;
        }
        case "mrg":
          U.mrg = { id: a, side: b, t: c, code: d };
          if (b === "in" && U.todo.items.length) U.open.liste = true;
          if (b === "todo") { U.open.cours = true; U.open.relais = true; }
          this._dessiner(true);
          break;
        case "mrgno": U.mrg = null; this._dessiner(true); break;
        case "mrgok": {
          const m = U.mrg;
          U.mrg = null;
          this._dessiner(true);
          await this._appeler("vaguemestre", "fusionner", { numeros: [m.id, a] }, fusionRatee);
          break;
        }
        case "split": await this._appeler("vaguemestre", "separer", { numero: a }); break;
        case "cmdadd": {
          const m = U.mrg;
          U.mrg = null;
          this._dessiner(true);
          await this._appeler("vaguemestre", "regrouper", { nom: m.t, numeros: [m.code, a] }, fusionRatee);
          break;
        }
        case "cmddel": await this._appeler("vaguemestre", "detacher", { numero: a }); break;
        case "cmdtodo":
          U.mrg = null;
          this._dessiner(true);
          await this._appeler("vaguemestre", "fusionner_ligne", { ligne: a, numero: b }, fusionRatee);
          break;
        case "todoDone":
          await this._todo("update_item", { item: a, status: "completed" }, l => l.filter(x => x.summary !== a));
          break;
        case "todoSwap": {
          const nn = (a.startsWith("📍 ") ? "🏠 " : "📍 ") + a.replace(/^(📍|🏠) /u, "");
          await this._todo("update_item", { item: a, rename: nn }, l => l.map(x => (x.summary === a ? { ...x, summary: nn } : x)));
          break;
        }
        case "todoadd": {
          const texte = this._champ("todoadd");
          if (!texte) return;
          const ligne = U.tt + " " + texte;
          this._vider("todoadd");
          await this._todo("add_item", { item: ligne }, l => l.concat([{ summary: ligne }]));
          break;
        }
        case "untrack": {
          const cle = a + "/" + b;
          if (U.conf !== cle) {
            U.conf = cle;
            el.textContent = "Confirmer ?";
            el.style.background = "hsl(6, 85%, 56%)";
            el.style.color = "#fff";
            setTimeout(() => { if (U.conf === cle) { U.conf = null; this._dessiner(true); } }, 4000);
          } else {
            U.conf = null;
            el.textContent = "Retrait…";
            await this._appeler(a, "untrack_parcel", { tracking_code: b });
          }
          break;
        }
        case "edit": {
          const bs = "touch-action:manipulation;cursor:pointer;padding:8px 12px;border-radius:10px;font-size:12px;font-weight:800;border:1px solid var(--divider-color);";
          el.parentNode.innerHTML = `<input data-in="edit" value="${esc(c)}" placeholder="Contenu du colis" style="flex:1;min-width:0;padding:8px;border-radius:10px;border:1px solid var(--divider-color);background:var(--card-background-color);color:var(--primary-text-color);font-size:13px"><div data-v="editok|${enc(a)}|${enc(b)}" style="${bs}background:#546e7a;color:#fff">OK</div><div data-v="editno" style="${bs}color:var(--primary-text-color)">✕</div>`;
          const champ = this.shadowRoot.querySelector('[data-in="edit"]');
          champ.focus();
          champ.setSelectionRange(champ.value.length, champ.value.length);
          break;
        }
        case "editno": this._dessiner(true); break;
        case "editok": {
          const contenu = this._champ("edit");
          el.parentNode.innerHTML = '<span style="font-size:12px;font-weight:800;padding:8px">Enregistré ✔ (la carte se met à jour sous peu)</span>';
          await this._appeler(a, "track_parcel", { tracking_code: b, contents: contenu });
          break;
        }
        case "add": {
          const numero = this._champ("code");
          if (!numero) { el.textContent = "Il manque le numéro de suivi"; setTimeout(() => this._dessiner(true), 2500); return; }
          const contenu = this._champ("contents");
          this._vider("code", "contents");
          el.textContent = "Ajouté ✔";
          setTimeout(() => this._dessiner(true), 2500);
          await this._appeler("vaguemestre", "suivre", { transporteur: U.car, numero, contenu }, "Le colis n’a pas été ajouté.");
          break;
        }
      }
    }

    getCardSize() { return 12; }
    getGridOptions() { return { columns: "full", min_columns: 6 }; }
    static getStubConfig() { return {}; }
    static getConfigForm() {
      return {
        schema: [
          { name: "titre", selector: { text: {} } },
          { name: "amazon", default: true, selector: { boolean: {} } },
          { name: "masquer", selector: { select: { multiple: true, mode: "list", options: SECTIONS.map(([value, label]) => ({ value, label })) } } },
        ],
        computeLabel: s => ({ titre: "Titre", amazon: "Afficher Amazon Locker", masquer: "Sections à masquer" }[s.name]),
      };
    }
  }

  customElements.define("vaguemestre-card", VaguemestreCard);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "vaguemestre-card", name: "Vaguemestre : mes colis", description: "Colis en cours, à retirer et livrés, avec fusions et commandes.", preview: false, documentationURL: "https://github.com/lunita38/vaguemestre" });
})();
