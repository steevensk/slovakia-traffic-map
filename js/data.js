// Loading the datasets listed in data/manifest.json and turning each country's
// own property names into one common shape (feature.n). Adding a new year or
// country means: prepare the GeoJSON, list it in the manifest, and (only for a
// new source format) add an adapter below. Texts are kept as later(), so
// they follow a change of language.
import { t, later, joined, dataNote } from './i18n.js';
export const DATA = 'data/';

const num = v => {
  if (v === null || v === undefined || String(v).trim() === '') return null;
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  const n = Number(String(v).replace(/\s/g, '').replace(',', '.'));
  return Number.isFinite(n) ? n : null;
};
const str = v => (v === null || v === undefined) ? '' : String(v);
const notesOf = (...list) => list.filter(x => x && String(x).trim()).map(x => dataNote(String(x)));
const regionName = r => later('region.' + r);
const noiseSource = later('src.noise', { name: 'Umweltbundesamt / BMK' }), noiseSource2025 = later('src.noise2025', { name: 'Umweltbundesamt / BMIMI' });
const gip = later('src.geometry', { name: 'GIP' });
const osmLines = later('src.lines', { name: 'OpenStreetMap' });
const counterOf = p => later('src.counter', { id: str(p.station), name: str(p.stationName) });
// drawn: 'junction' = L road (V29.17). Counters up to 3,000 vehicles a day run on to the next town or busy road, however far; busier ones to
// the next numbered road or village, at most 5 km. L counters without it could not be extended and keep 1 km. farKm: the far end from the counter.
const junctionNote = p => num(p.average) <= 3000 ? 'conf.counterQuiet' : 'conf.counterJunction';
const farKm = p => p.farKm ? Math.max(1, Math.round(p.farKm)) : null;
const counterNote = (p, isB) => later(isB ? 'conf.counterB' : p.drawn === 'junction' ? junctionNote(p) : 'conf.counterL', { id: str(p.station), name: str(p.stationName) });
const COUNT_TYPE = { 'short-term count scaled to a year': 'src.shortCount', 'permanent counter': 'src.permanent', 'Side radar (SDR)': 'src.sideRadar', 'Permanent counter (AUT)': 'src.permanentAut' };
const countType = v => COUNT_TYPE[v] ? later(COUNT_TYPE[v]) : str(v); // Upper Austria's are in German, as published

function lengthKm(geom) {
  if (!geom) return 0;
  const lines = geom.type === 'LineString' ? [geom.coordinates] : geom.coordinates;
  let m = 0;
  for (const line of lines) for (let i = 1; i < line.length; i++) {
    const [x1, y1] = line[i - 1], [x2, y2] = line[i];
    const r = Math.PI / 180, dLat = (y2 - y1) * r, dLon = (x2 - x1) * r;
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(y1 * r) * Math.cos(y2 * r) * Math.sin(dLon / 2) ** 2;
    m += 2 * 6371008.8 * Math.asin(Math.sqrt(a));
  }
  return m / 1000;
}

const HU_SOURCE = { 'mért': 'conf.measured', 'felszorzott': 'conf.scaled', 'képzett': 'conf.derived', 'becsült': 'conf.estimated' };

// --- one adapter per source format -------------------------------------------
export const ADAPTERS = {
  SK(p) {
    const cls = ['I', 'II', 'III'].includes(p.c) ? p.c : null;
    return {
      road: str(p.r).replace(/^0+(?=\d)/, ''), // SSC pads its numbers: 000075 is road 75
      cls, aadt: num(p.s), heavy: num(p.t), cars: num(p.o), moto: num(p.m),
      model: 'SK', confidence: 'high', confidenceNote: later('conf.sk'),
      meta: [p.k, p.d, p.u ? later('src.section', { id: p.u }) : '', 'SSC CSD 2022/2023'], valueYear: '2022/2023'
    };
  },
  HU(p) {
    const c = str(p.category);
    const cls = (c === 'autópálya' || c === 'autóút') ? 'ME' : c === 'I. rendű főút' ? 'I' : c === 'II. rendű főút' ? 'II' : 'III';
    let aadt = num(p.aadt_motor); if (!aadt) aadt = num(p.aadt_total);
    let heavy = num(p.aadt_heavy_motor);
    // A heavy-vehicle total of 0 next to non-zero bus and truck columns is a gap in the table
    // (2025: station 3120), so the columns are summed instead, as V29.1 did.
    if (!heavy) { const parts = [p.bus_single, p.bus_articulated, p.truck_solo, p.truck_trailer, p.truck_artic_special].map(num); const sum = parts.reduce((a, b) => a + (b || 0), 0); if (heavy === null || sum > 0) heavy = parts.some(x => x !== null) ? sum : heavy; }
    // Same confidence logic as V29.1's badge.
    const src = str(p.data_source).toLowerCase(), yr = Number(p.last_count_year) || 0, acc = num(p.accuracy_pct);
    const dataYear = Number(p.source_year) || 2024;
    let confidence = 'low';
    if (src.includes('mért') && yr === dataYear && (acc === null || acc <= 5)) confidence = 'high';
    else if ((src.includes('mért') || src.includes('felszorzott')) && yr >= 2020 && (acc === null || acc <= 20)) confidence = 'medium';
    const how = HU_SOURCE[src] ? later(HU_SOURCE[src]) : str(p.data_source) || later('conf.unknown');
    const km = v => (num(v) / 1000).toFixed(3);
    return {
      road: str(p.road_display || p.road), cls, aadt, heavy, model: 'HU', profile: str(p.profile || 'c1').charAt(0).toLowerCase(),
      confidence, countYear: p.last_count_year ? str(p.last_count_year) : '',
      confidenceNote: joined(', ', [how, p.last_count_year ? later('conf.lastCounted', { year: str(p.last_count_year) }) : later('conf.noYear'), acc !== null ? later('conf.accuracy', { pct: String(acc) }) : '']),
      meta: [p.county_display || p.county, later('src.sectionKm', { from: km(p.start_chainage_m), to: km(p.end_chainage_m) }), later('src.station', { id: str(p.station) }), later('src.profile', { id: str(p.profile) || '—' }), `Magyar Közút ${dataYear}`],
      valueYear: String(dataYear)
    };
  },
  PL(p) {
    const r = str(p.roadDisplay || p.road).trim().toUpperCase().replace(/\s+/g, '');
    const cls = (/^A\d/.test(r) || /^S\d/.test(r)) ? 'ME' : (/^DK\d/.test(r) || p.network === 'NATIONAL' || p.network === 'DK') ? 'I' : 'II';
    const tier = str(p.confidenceTier);
    const confidence = tier.startsWith('A') ? 'high' : tier === 'B' ? 'medium' : 'low';
    return {
      road: str(p.roadDisplay || p.road), cls, aadt: num(p.average), heavy: num(p.heavyCount),
      workday: num(p.workday_total), workdayHeavy: num(p.workday_heavy), summer: num(p.summer_total), summerHeavy: num(p.summer_heavy),
      model: 'PL', confidence, confidenceNote: later('conf.pl', { tier: tier || '—' }), notes: notesOf(p.historicalNote, p.note),
      meta: [p.voivodeship, str(p.roadDisplay || p.road), p.name, p.gpr_id ? later('src.gpr', { id: str(p.gpr_id) }) : '', p.source || 'GDDKiA GPR 2025'],
      valueYear: p.dataYear || '2025'
    };
  },
  CZ(p) {
    const n = str(p.network).toUpperCase();
    const cls = n === 'D' ? 'ME' : (n === 'I' || n === 'II' || n === 'III') ? n : 'II';
    const tier = str(p.confidenceTier);
    const confidence = tier.startsWith('B') ? 'medium' : 'high';
    return {
      road: str(p.roadDisplay || p.road), cls, aadt: num(p.average), heavy: num(p.heavyCount), model: 'CZ',
      // ŘSD's own workday (Mon–Fri) and weekend values (without public holidays): estimated from patterns, not counted.
      estimated: { WORK: [num(p.workday), num(p.workday_heavy)], WEEKEND: [num(p.weekend), num(p.weekend_heavy)] },
      confidence, confidenceNote: later(tier.startsWith('B') ? 'conf.czLoose' : 'conf.czStrict', { tier: tier || '—' }),
      meta: [p.region, p.name, p.section_id ? later('src.csd', { id: str(p.section_id) }) : '', p.source || 'ŘSD CSD 2025 V2', later('src.geometry', { name: 'OSM' })],
      notes: notesOf(p.note),
      // ŘSD's number at the census and today's number in OpenStreetMap, where they differ (I/3 beside the D3 is now II/603).
      renumbered: p.roadNow ? { old: str(p.roadDisplay || p.road), now: str(p.roadNow) } : null,
      neighbour: /^Not counted in 2025/.test(p.note || ''), valueYear: later('src.preliminary', { year: '2025' })
    };
  },
  // Lower Austria: permanent counters; B roads drawn halfway to the next counter, L roads: see junctionNote.
  ATN(p) {
    const n = str(p.network).toUpperCase();
    const isB = n === 'B';
    if (p.kind === 'noise') {
      // Busy road with no counter: annual flow from EU noise mapping, no heavy or weekday values.
      return {
        road: str(p.roadDisplay || p.road), cls: isB ? 'I' : 'II', aadt: num(p.average), heavy: null, model: 'ATN', measured: {}, noDays: true,
        confidence: 'medium',
        confidenceNote: later('conf.noiseLower'),
        region: 'Niederösterreich', roadType: isB ? 'Landesstraße B' : 'Landesstraße L',
        notes: notesOf(p.note),
        meta: [regionName('Niederösterreich'), str(p.name), noiseSource, later('src.noiseLine')],
        valueYear: later('src.yearUnknown')
      };
    }
    const day = k => num(p[k]);
    const mean = (a, b) => a === null || b === null ? null : (a + b) / 2;
    return {
      road: str(p.roadDisplay || p.road), cls: isB ? 'I' : 'II', aadt: num(p.average), heavy: num(p.heavyCount), model: 'ATN', region: 'Niederösterreich', drawn: str(p.drawn), farKm: farKm(p),
      measured: { WORK: [day('workday'), day('workday_heavy')], Mon: [day('mon'), day('mon_heavy')], Tue: [day('tuethu'), day('tuethu_heavy')],
        Wed: [day('tuethu'), day('tuethu_heavy')], Thu: [day('tuethu'), day('tuethu_heavy')], Fri: [day('fri'), day('fri_heavy')],
        Sat: [day('sat'), day('sat_heavy')], Sun: [day('sunhol'), day('sunhol_heavy')],
        WEEKEND: [mean(day('sat'), day('sunhol')), mean(day('sat_heavy'), day('sunhol_heavy'))] },
      confidence: isB || p.drawn === 'junction' ? 'medium' : 'high',
      confidenceNote: counterNote(p, isB),
      roadType: isB ? 'Landesstraße B' : 'Landesstraße L',
      notes: notesOf(p.note),
      meta: [regionName('Niederösterreich'), counterOf(p), num(p.stationKm) !== null ? `km ${num(p.stationKm).toFixed(3)}` : '', str(p.directions),
        str(p.municipality), 'Land Niederösterreich, CC BY 4.0', p.drawn === 'junction' ? osmLines : gip],
      valueYear: '2025'
    };
  },
  // Upper Austria: permanent counters (latest full-year count); B roads drawn halfway to the next counter, L roads: see junctionNote.
  // Only a workday value is published besides the all-days average, so there is no chart by day.
  ATO(p) {
    const isB = str(p.network).toUpperCase() === 'B';
    const yr = num(p.trafficYear);
    return {
      road: str(p.roadDisplay || p.road), cls: isB ? 'I' : 'II', aadt: num(p.average), heavy: num(p.heavyCount), model: 'ATN', region: 'Oberösterreich', drawn: str(p.drawn), farKm: farKm(p),
      measured: { WORK: [num(p.workday), num(p.workday_heavy)] }, noWeek: true,
      confidence: isB || p.drawn === 'junction' ? 'medium' : 'high',
      confidenceNote: counterNote(p, isB),
      roadType: isB ? 'Landesstraße B' : 'Landesstraße L',
      notes: [later('note.shareApplied')],
      meta: [regionName('Oberösterreich'), counterOf(p), p.stationKm ? `km ${str(p.stationKm)}` : '', str(p.municipality),
        countType(p.countType), 'Land Oberösterreich, CC BY 4.0', p.drawn === 'junction' ? osmLines : later('src.lines', { name: 'Land Oberösterreich' })],
      valueYear: yr !== null ? String(yr) : '—'
    };
  },
  // Salzburg: counters of the 2025 census; B roads drawn halfway to the next counter, L roads: see junctionNote.
  // Workday (Mon–Fri) and weekend (Sat, Sun and holidays) are measured; single days are not published.
  // Side-radar stations (SDR) were counted for one to four weeks; the state calculated the yearly averages.
  ATS(p) {
    const isB = str(p.network).toUpperCase() === 'B';
    const sample = str(p.countType).includes('SDR');
    return {
      road: str(p.roadDisplay || p.road), cls: isB ? 'I' : 'II', aadt: num(p.average), heavy: num(p.heavyCount), model: 'ATN', region: 'Salzburg', drawn: str(p.drawn), farKm: farKm(p),
      measured: { WORK: [num(p.workday), num(p.workday_heavy)], WEEKEND: [num(p.weekend), num(p.weekend_heavy)] }, noWeek: true, sampled: sample,
      confidence: isB || sample || p.drawn === 'junction' ? 'medium' : 'high',
      confidenceNote: counterNote(p, isB),
      roadType: isB ? 'Landesstraße B' : 'Landesstraße L',
      notes: sample ? [later('note.sampled')] : [],
      meta: [regionName('Salzburg'), counterOf(p), `km ${str(p.stationKm)}`, countType(p.countType), 'Land Salzburg, Verkehrsstärken 2025', p.drawn === 'junction' ? osmLines : gip],
      valueYear: '2025'
    };
  },
  // Carinthia, Tyrol and Vorarlberg, and sections of the ministry's 2020 count in Upper Austria and Styria (V29.17).
  // drawn: 'carinthia' whole road, limits between two counts estimated; 'half' halfway to the next counter; 'junction' see
  // junctionNote; 'border' a quiet value that runs on from the road fromRoad of the state fromRegion; 'section' the published kilometres. Tyrol has measured workday and weekend values.
  ATR(p) {
    const isB = str(p.network).toUpperCase() === 'B', drawn = str(p.drawn);
    const name = { id: str(p.station), name: str(p.stationName) };
    const note = { carinthia: 'conf.countPoint', half: 'conf.counterB', junction: junctionNote(p), border: 'conf.border' }[drawn];
    const from = drawn === 'border' ? { road: str(p.fromRoad), state: regionName(str(p.fromRegion)) } : null, counted = str(p.fromRegion || p.region);
    return {
      road: str(p.roadDisplay || p.road), cls: isB || (p.region === 'Vorarlberg' && drawn === 'half') ? 'I' : 'II', aadt: num(p.average), heavy: num(p.heavyCount), model: 'ATN', region: str(p.region), drawn, farKm: farKm(p), from,
      measured: { WORK: [num(p.workday), num(p.workday_heavy)], WEEKEND: [num(p.weekend), num(p.weekend_heavy)] }, noWeek: true,
      confidence: drawn === 'section' ? 'high' : 'medium',
      confidenceNote: note ? later(note, { ...name, ...from }) : later('conf.section', { km: str(p.sectionKm) }),
      roadType: isB ? 'Landesstraße B' : 'Landesstraße L',
      notes: counted === 'Kärnten' ? [later('note.shareApplied'), later('note.carinthia')] : p.kind === 'hours' ? [later('note.hours')] : [],
      meta: [regionName(str(p.region)), drawn === 'section' ? str(p.stationName) : counterOf(p), num(p.stationKm) !== null ? `km ${num(p.stationKm).toFixed(1)}` : '', str(p.source), osmLines],
      valueYear: str(p.trafficYear)
    };
  },
  // Every other state: busy roads (over about 3 million vehicles a year) from EU noise mapping, annual value only.
  ATM(p) {
    const n = str(p.network).toUpperCase();
    return {
      road: str(p.roadDisplay || p.road), cls: n === 'L' ? 'II' : 'I', aadt: num(p.average), heavy: null, model: 'ATN', measured: {}, noDays: true,
      confidence: str(p.confidence) === 'low' ? 'low' : 'medium',
      confidenceNote: later('conf.noise'),
      roadType: n === 'B' ? 'Landesstraße B' : n === 'L' ? 'Landesstraße L' : 'Privatstraße des Bundes',
      notes: notesOf(p.note),
      region: str(p.region), oneValueKm: (str(p.note).match(/one value for (\d+) km/) || [])[1],
      meta: [regionName(str(p.region)), str(p.name), str(p.noiseId), noiseSource2025, later('src.noiseLine')],
      valueYear: later('src.yearUnknown')
    };
  },
  // Burgenland: official counting sections (latest count 2008–2023 per section) placed on GIP roads.
  AT(p) {
    const n = str(p.network).toUpperCase();
    const tier = str(p.confidenceTier);
    const yr = num(p.trafficYear);
    return {
      road: str(p.roadDisplay || p.road), cls: n === 'B' ? 'I' : 'II', aadt: num(p.average), heavy: num(p.heavyCount), model: 'AT', region: 'Burgenland',
      confidence: tier === 'B' ? 'medium' : 'high',
      confidenceNote: later(tier === 'B' ? 'conf.gipLoose' : 'conf.gip', { tier: tier || '—' }),
      roadType: n === 'B' ? 'Landesstraße B' : 'Landesstraße L',
      notes: notesOf(p.note),
      meta: [regionName('Burgenland'), str(p.name), p.section_id ? later('src.section', { id: str(p.section_id) }) : '', countType(p.countType),
        p.stationName ? counterOf(p) : '', 'Land Burgenland, CC BY 4.0', gip],
      valueYear: yr !== null ? String(yr) : '—'
    };
  }
};

// A download that receives nothing for this long counts as failed, so it can be retried.
const STALL_MS = 30000;

// An error whose message is shown on the map: text follows the language, message stays in the one of the moment.
class LoadError extends Error { constructor(key, p) { super(t(key, p)); this.text = later(key, p); } }

export async function fetchJson(url, onBytes = () => {}, cache = 'default') {
  const abort = new AbortController();
  let timer; const alive = () => { clearTimeout(timer); timer = setTimeout(() => abort.abort(), STALL_MS); };
  alive();
  try {
    const r = await fetch(url, { cache, signal: abort.signal });
    if (!r.ok) throw new LoadError('error.http', { code: String(r.status) });
    const reader = r.body.getReader(), chunks = []; let got = 0;
    for (;;) { const { done, value } = await reader.read(); if (done) break; alive(); chunks.push(value); got += value.length; onBytes(got); }
    const buf = new Uint8Array(got); let o = 0; for (const c of chunks) { buf.set(c, o); o += c.length; }
    return JSON.parse(new TextDecoder().decode(buf));
  } catch (e) {
    if (abort.signal.aborted) throw new LoadError('error.silent');
    if (e instanceof SyntaxError) throw new LoadError('error.damaged');
    if (e instanceof TypeError) throw new LoadError('error.offline');
    throw e;
  } finally { clearTimeout(timer); }
}

export async function loadManifest() {
  const m = await fetchJson(DATA + 'manifest.json', undefined, 'no-cache');
  if (!Array.isArray(m?.datasets) || !m.datasets.length) throw new LoadError('error.damaged');
  return m;
}

// A line, or several lines, that the map can draw.
const isPoint = c => Array.isArray(c) && Number.isFinite(c[0]) && Number.isFinite(c[1]);
const isLine = l => Array.isArray(l) && l.length > 1 && l.every(isPoint);
function drawable(g) {
  if (g?.type === 'LineString') return isLine(g.coordinates);
  return g?.type === 'MultiLineString' && Array.isArray(g.coordinates) && g.coordinates.length > 0 && g.coordinates.every(isLine);
}

// Returns {features, noCount, broken} for one dataset entry of the manifest.
// A road whose record or line is unusable is left out and logged; it never stops the others.
export async function loadDataset(ds, onBytes) {
  const url = `${DATA}${ds.file}?v=${(ds.sha256 || '').slice(0, 12)}`;
  const gj = await fetchJson(url, onBytes);
  const adapter = ADAPTERS[ds.adapter || ds.id];
  if (!adapter) throw new Error(`no adapter for ${ds.id}`);
  if (!Array.isArray(gj?.features)) throw new LoadError('error.damaged');
  const kept = [];
  let noCount = 0, broken = 0;
  for (const f of gj.features) {
    let n;
    try {
      n = adapter(f.properties);
      if (!drawable(f.geometry)) throw new Error('unusable line');
    } catch (e) { broken++; console.warn(`${ds.id}: road ${n?.road || '?'} left out (${e.message})`); continue; }
    n.country = ds.id;
    n.meta = n.meta.filter(x => x !== null && x !== undefined && String(x).trim() !== ''); // texts, or later() texts
    if (n.cls === 'ME' || !n.cls) continue;
    if (n.aadt === null) { noCount++; continue; }   // missing count: hidden, never shown as quiet
    n.km = lengthKm(f.geometry);
    f.n = n;
    kept.push(f);
  }
  return { features: kept, noCount, broken };
}
