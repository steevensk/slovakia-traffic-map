
(async()=>{
try{await window.__leafletReady;}catch(e){
  const st=document.getElementById('status');
  if(st)st.innerHTML='<b>Map library could not be loaded on this device.</b><br>Please disable content blocking for this page or try another browser.';
  return;
}
const HU_DATA_URL='./hungary_traffic_2024.geojson?v=mobile1';
let HU_FEATURES=[];
const SK_DATA_URL='./slovakia_traffic_2022_2023.geojson?v=opt1';
const PL_DATA_URL='./poland_traffic_2025.geojson?v=pl4';
let PL_FEATURES=[];
const CZ_DATA_URL='./czech_traffic_2025.geojson?v=cz2';
let CZ_FEATURES=[];
const catLabels={ME:'Motorway / expressway',I:'Primary road · Class I',II:'Secondary road · Class II',III:'Minor road · Class III'};
const cycleBands=[
 {max:500,color:'#2c7bb6',label:'Very quiet'},
 {max:1000,color:'#74add1',label:'Quiet'},
 {max:2000,color:'#1a9850',label:'Moderate'},
 {max:3000,color:'#a6d96a',label:'Noticeable'},
 {max:5000,color:'#fee08b',label:'Busy'},
 {max:10000,color:'#fdae61',label:'Heavy'},
 {max:20000,color:'#e34a33',label:'Very heavy'},
 {max:Infinity,color:'#8b0000',label:'Extremely heavy'}
];
const comfort=['Excellent','Comfortable','Generally suitable','Usually acceptable','Caution advised','Usually unattractive','Generally avoid','Avoid'];
const days=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],di={Mon:0,Tue:1,Wed:2,Thu:3,Fri:4,Sat:5,Sun:6};
// Hungary comparative profile factors, normalized to weekly mean 1.0.
const huRawFactors={a:[1.10,1.11,1.11,1.11,1.14,.76,.67],b:[1.07,1.09,1.09,1.09,1.13,.82,.71],c:[1.02,1.03,1.03,1.03,1.07,.94,.88],d:[1.00,1.01,1.01,1.01,1.05,.99,.93],e:[.94,.96,.96,.96,1.03,1.08,1.14],f:[.84,.87,.87,.87,.98,1.23,1.34]};
const huFactors={};for(const [k,a] of Object.entries(huRawFactors)){const m=a.reduce((x,y)=>x+y,0)/7;huFactors[k]=a.map(v=>v/m)}
// Slovakia SSC weekly-variation factors.
const skPass={I:[1.00,.97,1.00,1.04,1.15,.90,.89],H:[1.05,1.02,1.03,1.06,1.15,.88,.79],Z:[1.00,.96,.99,1.02,1.18,.98,.88],R:[.89,.88,.89,.93,1.10,1.18,1.13]};
const skTruck={I:[1.19,1.20,1.23,1.20,1.26,.55,.38],H:[1.18,1.22,1.27,1.21,1.28,.51,.34],Z:[1.17,1.19,1.21,1.24,1.31,.56,.32],R:[1.19,1.16,1.19,1.14,1.23,.65,.43]};
const isMob=()=>matchMedia('(max-width:768px)').matches;
const useHoverTooltip=()=>!isMob() && matchMedia('(hover:hover) and (pointer:fine)').matches;
const map=L.map('map',{preferCanvas:true}).setView([47.9,19.1],7);
let searchMarker=null;
const osmBase=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors | Traffic: SSC + Magyar Közút + GPR Poland + ŘSD Czechia'});
const esriLegacy=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:18,attribution:'Tiles © Esri (legacy) | Traffic: SSC + Magyar Közút + GPR Poland + ŘSD Czechia'});
osmBase.addTo(map);
L.control.layers({'OpenStreetMap · current':osmBase,'Esri World Street Map · legacy':esriLegacy},null,{position:'topright',collapsed:true}).addTo(map);
let skRaw=[],skFeatures=[],skMeta={},allFeatures=[],tierLayers={},currentBounds=null;const rend=L.canvas({padding:.5});const tierRenderers={major:rend,II:rend,III:rend};
function num(v){if(v===null||v===undefined)return 0;if(typeof v==='number')return v;const n=Number(String(v).replace(/\s/g,'').replace(',','.'));return Number.isFinite(n)?n:0}
function norm(s){return String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()}
function scoreKey(keys,exacts,patterns){for(const e of exacts){const k=keys.find(x=>norm(x)===norm(e));if(k)return k}for(const p of patterns){const k=keys.find(x=>p.test(norm(x)));if(k)return k}return null}
function inferSkMeta(features){const s=new Set();features.slice(0,300).forEach(f=>Object.keys(f.properties||{}).forEach(k=>s.add(k)));const keys=[...s];return{keys,total:scoreKey(keys,['s','S','SPOLU','SUMA','RPDI_S'],[/rpdi.*s/,/sucet/,/spolu/,/suma/,/celk/]),trucks:scoreKey(keys,['t','T','NA','RPDI_T'],[/rpdi.*t/,/naklad/,/truck/,/^t_/]),cars:scoreKey(keys,['o','O','OA','RPDI_O'],[/osob/,/rpdi.*o/]),moto:scoreKey(keys,['m','M','RPDI_M'],[/moto/,/rpdi.*m/]),road:scoreKey(keys,['cisloPK','CISLOPK','CESTA','Cesta','ROAD'],[/cislopk/,/cesta/,/road/,/komunik/]),roadClassField:scoreKey(keys,['triedaPAK','TRIEDAPAK','triedaPK','TRIEDAPK'],[/trieda.*pak/,/trieda.*pk/,/road.*class/]),section:scoreKey(keys,['cisloSU','CISLOSU','USEK','ÚSEK','C_USEKU','SCIT_USEK'],[/cislosu/,/usek/,/scit/]),district:scoreKey(keys,['Okres','OKRES'],[/okres/,/district/]),region:scoreKey(keys,['Kraj','KRAJ'],[/kraj/,/region/]),direction:scoreKey(keys,['smerPK','SMERPK','SMER'],[/smerpk/,/^smer$/, /direction/])}}
function skClass(p){if(skMeta.roadClassField){let c=String(p[skMeta.roadClassField]??'').trim().toUpperCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/\s+/g,'');if(c==='ME')return 'ME';if(c==='3'||c==='III'||c.startsWith('III.')||c.startsWith('III-'))return 'III';if(c==='2'||c==='II'||c.startsWith('II.')||c.startsWith('II-'))return 'II';if(c==='1'||c==='I'||c.startsWith('I.')||c.startsWith('I-'))return 'I'}const v=String(p[skMeta.road]??'').trim().toUpperCase().replace(/\s+/g,'');if(/^III[\/\-]/.test(v))return 'III';if(/^II[\/\-]/.test(v))return 'II';if(/^I[\/\-]/.test(v))return 'I';const n=parseInt(v.replace(/\D/g,''),10);if(Number.isFinite(n)){if(n<100)return'I';if(n<1000)return'II';return'III'}return null}
function aggregateSk(features){if(!skMeta.section)return features.slice();const groups=new Map();for(const f of features){const p=f.properties||{},key=String(p[skMeta.road]??'')+'|'+String(p[skMeta.section]??'');if(!groups.has(key)){const clone={type:'Feature',geometry:f.geometry,properties:{...p,__country:'SK',__directionCount:1,__directions:skMeta.direction?[String(p[skMeta.direction]??'')]:[]}};for(const k of[skMeta.total,skMeta.trucks,skMeta.cars,skMeta.moto])if(k)clone.properties[k]=num(p[k]);groups.set(key,clone)}else{const g=groups.get(key);g.properties.__directionCount++;if(skMeta.direction){const d=String(p[skMeta.direction]??'');if(d&&!g.properties.__directions.includes(d))g.properties.__directions.push(d)}for(const k of[skMeta.total,skMeta.trucks,skMeta.cars,skMeta.moto])if(k)g.properties[k]=num(g.properties[k])+num(p[k])}}return[...groups.values()]}
function huCat(c){c=String(c||'');if(c==='autópálya'||c==='autóút')return'ME';if(c==='I. rendű főút')return'I';if(c==='II. rendű főút')return'II';return'III'}
function plCat(p){const r=String(p.roadDisplay||p.road||'').trim().toUpperCase().replace(/\s+/g,'');if(/^A\d/.test(r)||/^S\d/.test(r))return'ME';if(/^DK\d/.test(r)||p.network==='NATIONAL')return'I';if(/^DW\d/.test(r)||p.network==='DW')return'II';return'II'}
function czCat(p){const n=String(p.network||'').toUpperCase();return n==='D'?'ME':n==='I'?'I':n==='II'?'II':n==='III'?'III':'II'}
function country(f){return f.properties.__country||'HU'}
function stdCat(f){const c=country(f);return c==='SK'?skClass(f.properties||{}):c==='PL'?plCat(f.properties||{}):c==='CZ'?czCat(f.properties||{}):huCat(f.properties.category)}
function rawTraffic(f){const p=f.properties||{},c=country(f);return c==='SK'?num(p[skMeta.total]):(c==='PL'||c==='CZ')?num(p.average):num(p.aadt_motor||p.aadt_total)}
function truckCount(f){const p=f.properties||{},c=country(f);return c==='SK'?num(p[skMeta.trucks]):(c==='PL'||c==='CZ')?num(p.heavyCount):num(p.aadt_heavy_motor||(num(p.bus_single)+num(p.bus_articulated)+num(p.truck_solo)+num(p.truck_trailer)+num(p.truck_artic_special)))}
function truckPct(f){const m=rawTraffic(f);return m?100*truckCount(f)/m:0}
function rawBandIndex(v){for(let i=0;i<cycleBands.length;i++)if(v<=cycleBands[i].max)return i;return cycleBands.length-1}
function truckPenalty(f){const t=truckCount(f),p=truckPct(f);let pen=t>=1000?2:t>=250?1:0;if(t>=250&&p>=30)pen+=1;return Math.min(3,pen)}
function truckRiskOn(){return document.getElementById('truckRisk').checked}
function cycleBandIndex(f){return Math.min(cycleBands.length-1,rawBandIndex(rawTraffic(f))+(truckRiskOn()?truckPenalty(f):0))}
function cycleBand(f){return cycleBands[cycleBandIndex(f)]}
function rawBand(f){return cycleBands[rawBandIndex(rawTraffic(f))]}
function truckBadge(f){const t=truckCount(f),p=truckPct(f);if(t>=1000)return'<span class="truck-warn truck-high">High heavy-vehicle exposure</span>';if(t>=250)return'<span class="truck-warn truck-mid">Elevated heavy-vehicle exposure</span>';if(p>=20)return'<span class="truck-warn truck-mid">High heavy-vehicle share, low absolute exposure</span>';if(p>=10)return'<span class="truck-warn truck-mid">Elevated heavy-vehicle share</span>';return''}
function whyRating(f){const rb=rawBand(f),p=truckPct(f),t=Math.round(truckCount(f)),pen=truckRiskOn()?truckPenalty(f):0;if(!truckRiskOn())return`${rb.label} · heavy-vehicle adjustment off`;if(pen)return`${rb.label} → ${t.toLocaleString()} heavy vehicles/day (${p.toFixed(1)}%) → +${pen} traffic severity band${pen>1?'s':''}`;if(p>=10)return`${rb.label} · ${t.toLocaleString()} heavy vehicles/day (${p.toFixed(1)}%) · no traffic severity band increase`;return`${rb.label} · ${t.toLocaleString()} heavy vehicles/day (${p.toFixed(1)}%) · no heavy-vehicle adjustment`}
function huProf(p){return String(p.profile||'c1').charAt(0).toLowerCase()}
function skComponents(f,day){const p=f.properties||{},total=rawTraffic(f),t=truckCount(f),non=Math.max(0,total-t);if(day==='AVG')return{total,truck:t,non};let prof=skClass(p)==='I'?'I':document.getElementById('skProfile').value,i=di[day],pf=prof==='AVG'?(skPass.H[i]+skPass.Z[i]+skPass.R[i])/3:skPass[prof][i],tf=prof==='AVG'?(skTruck.H[i]+skTruck.Z[i]+skTruck.R[i])/3:skTruck[prof][i];return{non:non*pf,truck:t*tf,total:non*pf+t*tf}}
function huComponents(f,day){const total=rawTraffic(f),tp=Math.max(0,Math.min(1,truckPct(f)/100));if(day==='AVG')return{total,truck:truckCount(f),non:Math.max(0,total-truckCount(f))};const fac=(huFactors[huProf(f.properties)]||huFactors.c)[di[day]],v=total*fac;return{total:v,truck:v*tp,non:v*(1-tp)}}
function plComponents(f,day){const total=rawTraffic(f),truck=truckCount(f);return{total,truck,non:Math.max(0,total-truck)}}
function czComponents(f,day){const total=rawTraffic(f),truck=truckCount(f);return{total,truck,non:Math.max(0,total-truck)}}
function comps(f,day){const c=country(f);return c==='SK'?skComponents(f,day):c==='PL'?plComponents(f,day):c==='CZ'?czComponents(f,day):huComponents(f,day)}
function selectedValue(f){return comps(f,document.getElementById('day').value).total}
function compact(v){return v>=1000?(v/1000).toFixed(1)+'k':Math.round(v).toString()}
function sourceConfidence(p){const src=String(p.data_source||'').toLowerCase(),yr=Number(p.last_count_year)||0,acc=Number(p.accuracy_pct);let cls='conf-low',lab='Lower confidence';if(src.includes('mért')&&yr===2024&&(isNaN(acc)||acc<=5)){cls='conf-high';lab='High confidence'}else if((src.includes('mért')||src.includes('felszorzott'))&&yr>=2020&&(isNaN(acc)||acc<=20)){cls='conf-mid';lab='Moderate confidence'}return`<span class="confidence-badge ${cls}">${lab}</span>`}
function sourceLabel(p){const m={'mért':'Measured','felszorzott':'Scaled','képzett':'Derived','becsült':'Estimated'};return m[String(p.data_source||'').toLowerCase()]||p.data_source||'Unknown'}
function week(f){if(country(f)==='PL'||country(f)==='CZ')return`<div class="week"><div class="week-head"><span>Modelled traffic by weekday</span></div><div class="note">Weekday estimates are currently unavailable for ${country(f)==='CZ'?'Czech CSD 2025 preview':'Polish GPR data'}.</div></div>`;const vals=days.map(d=>comps(f,d)),mx=Math.max(...vals.map(x=>x.total),1),sel=document.getElementById('day').value;return`<div class="week"><div class="week-head"><span>Modelled traffic by weekday</span><span class="truck-legend-text">incl. heavy vehicles</span></div><div class="week-bars">${vals.map((c,i)=>{const h=Math.max(4,Math.round(c.total/mx*72)),th=Math.max(c.truck>0?1:0,Math.round(h*(c.total?c.truck/c.total:0))),nh=Math.max(0,h-th);return`<div class="witem"><div class="wv">${compact(c.total)}</div><div class="wb${sel===days[i]?' sel':''}" style="height:${h}px"><div class="wb-nontruck" style="height:${nh}px"></div><div class="wb-truck" style="height:${th}px"></div></div><div class="wl">${days[i]}</div></div>`}).join('')}</div><div class="note">Warm red shows heavy vehicles within each total. Weekday values are comparative two-way estimates.</div></div>`}
function km(m){return(num(m)/1000).toFixed(3)}
function popup(f){const p=f.properties||{},d=document.getElementById('day'),day=d.value,name=day==='AVG'?'Annual average':d.selectedOptions[0].text+' estimate',c=comps(f,day),tp=c.total?100*c.truck/c.total:0,cb=cycleBand(f),cty=country(f);let title,meta=[];if(cty==='SK'){title=`${String(p[skMeta.road]??'Road')} · ${catLabels[stdCat(f)]}`;if(skMeta.region&&p[skMeta.region])meta.push(String(p[skMeta.region]));if(skMeta.district&&p[skMeta.district])meta.push(String(p[skMeta.district]));if(skMeta.section)meta.push(`section ${String(p[skMeta.section]??'—')}`);meta.push('SSC CSD 2022/2023')}else if(cty==='PL'){title=`${p.roadDisplay||p.road||'Road'} · ${catLabels[stdCat(f)]}`;meta.push(p.voivodeship||'Podkarpackie');meta.push(String(p.roadDisplay||p.road||'Road'));if(p.gpr_id)meta.push(`GPR section ${p.gpr_id}`);meta.push(p.source||'GDDKiA GPR 2025')}else if(cty==='CZ'){title=`${p.roadDisplay||p.road||'Road'} · ${catLabels[stdCat(f)]}`;if(p.region)meta.push(p.region);if(p.section_id)meta.push(`CSD section ${p.section_id}`);meta.push(p.source||'ŘSD CSD 2025 V2');meta.push('OSM geometry · strict QA')}else{title=`${p.road_display||p.road||'Road'} · ${catLabels[stdCat(f)]}`;const conf=sourceConfidence(p);meta.push(conf);if(p.county_display||p.county)meta.push(p.county_display||p.county);meta.push(`section ${km(p.start_chainage_m)}–${km(p.end_chainage_m)} km`);meta.push(`station ${p.station}`);meta.push(`profile ${p.profile||'—'}`);meta.push(sourceLabel(p));if(p.last_count_year)meta.push(`last count ${p.last_count_year}`);if(p.accuracy_pct!=null)meta.push(`accuracy ±${p.accuracy_pct}%`)}const valueLabel=(cty==='PL'||cty==='CZ')?'Daily average':(day==='AVG'?'Daily average':name),pen=truckRiskOn()?truckPenalty(f):0,bandText=!truckRiskOn()?'heavy-vehicle adjustment off':(pen?`increasing the traffic severity rating by <b>+${pen} band${pen>1?'s':''}</b>`:'with no traffic severity band increase'),totalTxt=Math.round(c.total).toLocaleString(),heavyTxt=Math.round(c.truck).toLocaleString();return`<div class="popup-title">${title}</div><div class="popup-assessment">Traffic: ${cb.label} <span class="comfort-badge" style="color:${cb.color}">· ${comfort[cycleBandIndex(f)]}</span></div><div class="popup-primary">${valueLabel}: <span style="color:${cb.color};font-weight:800">${totalTxt}</span> vehicles, of which ${tp.toFixed(1)}% (<span style="color:${cb.color};font-weight:800">${heavyTxt}</span>) are heavy vehicles (trucks, lorries, buses, etc.), ${bandText}.</div>${week(f)}<div class="popup-meta">${meta.join(' · ')}<br>Annual daily average baseline · Both road directions combined</div>`}
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function roadName(f){const p=f.properties||{},c=country(f);return c==='SK'?String(p[skMeta.road]??''):(c==='PL'||c==='CZ')?String(p.roadDisplay||p.road||''):String(p.road_display||p.road||'')}
function countryLabel(c){return c==='SK'?'Slovakia':c==='HU'?'Hungary':c==='PL'?'Poland':c==='CZ'?'Czechia':c}
function roadKey(s){return norm(s).replace(/\b(road|route|cesta|ut|út)\b/g,'').replace(/[.\s_-]+/g,'').replace(/^([ivx]+)\//,'$1').trim()}
function roadSearchGroups(q){
  const k=roadKey(q); if(!k)return[];
  const by=new Map();
  for(const f of allFeatures){
    const n=roadName(f); if(!n)continue;
    const nk=roadKey(n);
    const digits=String(n).match(/\d+[a-z]?/i)?.[0]?.toLowerCase()||'';
    const qdigits=String(q).match(/\d+[a-z]?/i)?.[0]?.toLowerCase()||'';
    const exact=nk===k || (qdigits && digits===qdigits && (k===qdigits || nk.endsWith(qdigits)));
    if(!exact)continue;
    const id=country(f)+'|'+n;
    if(!by.has(id))by.set(id,{country:country(f),name:n,features:[]});
    by.get(id).features.push(f);
  }
  return [...by.values()].sort((a,b)=>a.country.localeCompare(b.country)||a.name.localeCompare(b.name));
}
function boundsForFeatures(fs){
  const g=L.geoJSON({type:'FeatureCollection',features:fs},{interactive:false});
  const b=g.getBounds(); return b&&b.isValid()?b:null;
}
function clearSearchMarker(){if(searchMarker){map.removeLayer(searchMarker);searchMarker=null}}
function closeMobilePanelsAfterSearch(){if(isMob())document.getElementById('side').classList.remove('open');const sh=document.getElementById('sheet');sh.classList.remove('open');sh.style.display='';sh.style.visibility=''}
function showRoadResults(groups,q){
  const box=document.getElementById('searchResults'),msg=document.getElementById('searchMsg');box.innerHTML='';
  if(!groups.length)return false;
  groups.slice(0,12).forEach(g=>{const b=document.createElement('button');b.type='button';b.className='search-result';b.innerHTML=`${esc(countryLabel(g.country))} · ${esc(g.name)}<small>${g.features.length.toLocaleString()} traffic section${g.features.length===1?'':'s'}</small>`;b.onclick=()=>{clearSearchMarker();const bd=boundsForFeatures(g.features);if(bd)map.fitBounds(bd,{padding:[28,28],maxZoom:13});msg.textContent=`Focused on ${g.country==='SK'?'Slovakia':g.country==='PL'?'Poland':'Hungary'} road ${g.name}.`;closeMobilePanelsAfterSearch();setTimeout(()=>map.invalidateSize(false),120)};box.appendChild(b)});
  if(groups.length>12)msg.textContent=`Found ${groups.length} matching roads; showing the first 12.`;else msg.textContent=`Found ${groups.length} matching road${groups.length===1?'':'s'}.`;
  return true;
}
async function townSearch(q){
  const box=document.getElementById('searchResults'),msg=document.getElementById('searchMsg');box.innerHTML='<div class="search-loading">Searching towns…</div>';msg.textContent='';
  try{
    const url='https://nominatim.openstreetmap.org/search?format=jsonv2&limit=6&countrycodes=sk,hu,pl,cz&addressdetails=1&namedetails=1&q='+encodeURIComponent(q);
    const r=await fetch(url,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);
    const data=await r.json();box.innerHTML='';
    const places=data.filter(x=>x.lat&&x.lon);
    if(!places.length){msg.textContent='No matching road or town found in Slovakia, Hungary, Poland or Czechia.';return}
    places.forEach(x=>{const b=document.createElement('button');b.type='button';b.className='search-result';const a=x.address||{},cc=String(a.country_code||'').toLowerCase(),countryName=cc==='sk'?'Slovakia':cc==='hu'?'Hungary':cc==='pl'?'Poland':cc==='cz'?'Czechia':(a.country||''),nd=x.namedetails||{},localKey=cc==='sk'?'name:sk':cc==='hu'?'name:hu':cc==='pl'?'name:pl':cc==='cz'?'name:cs':'',title=(localKey&&nd[localKey])||nd.name||x.name||a.city||a.town||a.village||String(x.display_name).split(',')[0];b.innerHTML=`${esc(title)}<small>${esc(countryName)}${a.state?' · '+esc(a.state):''}</small>`;b.onclick=()=>{clearSearchMarker();const lat=Number(x.lat),lon=Number(x.lon);searchMarker=L.marker([lat,lon]).addTo(map);if(x.boundingbox&&x.boundingbox.length===4){const bb=L.latLngBounds([Number(x.boundingbox[0]),Number(x.boundingbox[2])],[Number(x.boundingbox[1]),Number(x.boundingbox[3])]);map.fitBounds(bb,{padding:[32,32],maxZoom:14})}else map.setView([lat,lon],13);msg.textContent=`Focused on ${title}.`;closeMobilePanelsAfterSearch();setTimeout(()=>map.invalidateSize(false),120)};box.appendChild(b)});
    msg.textContent=`Found ${places.length} place result${places.length===1?'':'s'}.`;
  }catch(e){box.innerHTML='';msg.textContent='Town search is temporarily unavailable. Road-number search still works locally.'}
}
async function runMapSearch(){
  const input=document.getElementById('mapSearch'),q=input.value.trim(),box=document.getElementById('searchResults'),msg=document.getElementById('searchMsg');
  if(!q){box.innerHTML='';msg.textContent='Enter a road number or town name.';return}
  const roads=roadSearchGroups(q);if(showRoadResults(roads,q))return;
  await townSearch(q);
}
function selected(){const countries=[...document.querySelectorAll('.country:checked')].map(x=>x.value),cats=[...document.querySelectorAll('.cat:checked')].map(x=>x.value),mx=Number(document.getElementById('maxTraffic').value||Infinity);return allFeatures.filter(f=>countries.includes(country(f))&&cats.includes(stdCat(f))&&rawTraffic(f)<=mx)}
function openRoadSheet(f,e){
  if(e)L.DomEvent.stopPropagation(e);
  const side=document.getElementById('side'), sheet=document.getElementById('sheet'), hdr=document.querySelector('header');
  side.classList.remove('open');
  document.getElementById('sheetc').innerHTML=popup(f);
  sheet.classList.add('open');
  sheet.style.display='block';
  sheet.style.visibility='visible';
  if(hdr){hdr.style.display='flex';hdr.style.visibility='visible';}
}
function zoomProminence(f){
  const z=map.getZoom(),cat=stdCat(f);
  // Common cross-country hierarchy: ME > I > II > III. Traffic colour is never altered by zoom.
  if(cat==='ME'||cat==='I')return{visible:true,scale:1,opacity:.96,haloOpacity:.82};
  if(cat==='II'){
    if(z<=5)return{visible:false,scale:0,opacity:0,haloOpacity:0};
    if(z===6)return{visible:true,scale:.36,opacity:.34,haloOpacity:.28};
    if(z===7)return{visible:true,scale:.68,opacity:.70,haloOpacity:.56};
    return{visible:true,scale:1,opacity:.96,haloOpacity:.82};
  }
  if(z<=7)return{visible:false,scale:0,opacity:0,haloOpacity:0};
  if(z===8)return{visible:true,scale:.36,opacity:.38,haloOpacity:.30};
  if(z===9)return{visible:true,scale:.68,opacity:.70,haloOpacity:.55};
  return{visible:true,scale:1,opacity:.96,haloOpacity:.82};
}
function haloStyle(f){const p=zoomProminence(f),i=cycleBandIndex(f),base=6+Math.min(3,i*.45);return{color:'#fff',weight:base*p.scale,opacity:p.haloOpacity,lineCap:'round'}}
function trafficStyle(f){const p=zoomProminence(f),i=cycleBandIndex(f),base=3.2+Math.min(2.8,i*.4);return{color:cycleBand(f).color,weight:base*p.scale,opacity:p.opacity,lineCap:'round'}}
function hitStyle(f){const p=zoomProminence(f);return{color:'#000',weight:p.visible?(isMob()?22:9):0,opacity:p.visible?.001:0}}
function zoomTierState(cat){
  const z=map.getZoom();
  if(cat==='major')return'full';
  if(cat==='II')return z<=5?'hidden':z===6?'faint':z===7?'mid':'full';
  return z<=7?'hidden':z===8?'faint':z===9?'mid':'full';
}
function tierCat(f){const c=stdCat(f);return(c==='ME'||c==='I')?'major':c==='II'?'II':'III'}
function removeTier(t){if(!t)return;for(const k of['halo','traffic','hit'])if(t[k]&&map.hasLayer(t[k]))map.removeLayer(t[k]);t.added=false}
function addTier(t){if(!t||t.added)return;for(const k of['halo','traffic','hit'])if(t[k])t[k].addTo(map);t.added=true}
function styleTier(t){if(!t)return;if(t.halo)t.halo.setStyle(haloStyle);if(t.traffic)t.traffic.setStyle(trafficStyle);if(t.hit)t.hit.setStyle(hitStyle)}
function applyZoomStyles(){
  for(const cat of ['II','III']){
    const t=tierLayers[cat];if(!t)continue;
    const st=zoomTierState(cat);if(st===t.state)continue;
    t.state=st;
    if(st==='hidden'){removeTier(t);continue}
    styleTier(t);addTier(t);
  }
}
function makeTier(cat,features){
  if(!features.length)return null;
  const fc={type:'FeatureCollection',features},renderer=tierRenderers[cat];
  const t={cat,state:zoomTierState(cat),added:false};
  t.halo=L.geoJSON(fc,{renderer,interactive:false,style:haloStyle});
  t.traffic=L.geoJSON(fc,{renderer,interactive:false,style:trafficStyle});
  t.hit=L.geoJSON(fc,{renderer,style:hitStyle,onEachFeature:(f,l)=>{
    if(useHoverTooltip())l.bindTooltip(()=>popup(f),{sticky:true,opacity:.97});
    l.on('click',e=>{if(isMob()&&zoomProminence(f).visible)openRoadSheet(f,e)});
  }});
  if(t.state!=='hidden')addTier(t);
  return t;
}
function render(){
  for(const t of Object.values(tierLayers))removeTier(t);tierLayers={};
  const fs=selected(),vs=fs.map(selectedValue).filter(Number.isFinite);
  const groups={major:[],II:[],III:[]};for(const f of fs)groups[tierCat(f)].push(f);
  tierLayers.major=makeTier('major',groups.major);
  tierLayers.II=makeTier('II',groups.II);
  tierLayers.III=makeTier('III',groups.III);
  currentBounds=boundsForFeatures(fs);
  document.getElementById('n').textContent=fs.length.toLocaleString();
  document.getElementById('avg').textContent=vs.length?Math.round(vs.reduce((a,b)=>a+b,0)/vs.length).toLocaleString():'—';
  document.getElementById('max').textContent=vs.length?Math.round(Math.max(...vs)).toLocaleString():'—';
  let sm=0,st=0;fs.forEach(f=>{sm+=rawTraffic(f);st+=truckCount(f)});
  document.getElementById('share').textContent=sm?(100*st/sm).toFixed(1)+'%':'—';
  document.getElementById('skProfileWrap').classList.toggle('hidden',document.getElementById('day').value==='AVG'||!document.querySelector('.country[value="SK"]').checked);
}
function updateStatus(msg){document.getElementById('status').innerHTML=msg}
function refreshAll(fit=false){allFeatures=[...HU_FEATURES.map(f=>{f.properties.__country='HU';return f}),...skFeatures,...PL_FEATURES.map(f=>{f.properties=f.properties||{};f.properties.__country='PL';return f}),...CZ_FEATURES.map(f=>{f.properties=f.properties||{};f.properties.__country='CZ';return f})];render();if(fit&&currentBounds&&currentBounds.isValid())map.fitBounds(currentBounds,{padding:[12,12]})}
async function fetchGeoJson(url){const r=await fetch(url,{cache:'default'});if(!r.ok)throw new Error('HTTP '+r.status);return await r.json()}
async function loadTrafficData(){
  updateStatus('<b>Hungary:</b> loading 2024 data…<br><b>Slovakia:</b> loading optimized CSD 2022/2023 data…<br><b>Poland · South:</b> loading GPR 2025 data…<br><b>Czechia · 3 regions:</b> loading CSD 2025 data…');
  refreshAll(false);
  const [huRes,skRes,plRes,czRes]=await Promise.allSettled([fetchGeoJson(HU_DATA_URL),fetchGeoJson(SK_DATA_URL),fetchGeoJson(PL_DATA_URL),fetchGeoJson(CZ_DATA_URL)]);
  let huMsg,skMsg,plMsg,czMsg;
  if(huRes.status==='fulfilled'){
    HU_FEATURES=(huRes.value.features||[]).filter(f=>f.geometry);
    HU_FEATURES.forEach(f=>{f.properties=f.properties||{};f.properties.__country='HU'});
    huMsg=`<b>Hungary:</b> ${HU_FEATURES.length.toLocaleString()} sections loaded.`;
  }else huMsg=`<b>Hungary:</b> data failed to load (${String(huRes.reason?.message||huRes.reason)}).`;
  if(skRes.status==='fulfilled'){
    skFeatures=(skRes.value.features||[]).filter(f=>f.geometry);
    skRaw=skFeatures;
    skMeta={road:'r',section:'u',roadClassField:'c',total:'s',trucks:'t',cars:'o',moto:'m',region:'k',district:'d',direction:null};
    skFeatures.forEach(f=>{f.properties=f.properties||{};f.properties.__country='SK';f.properties.__directionCount=2});
    skMsg=`<b>Slovakia:</b> ${skFeatures.length.toLocaleString()} optimized counting sections loaded.`;
  }else skMsg=`<b>Slovakia:</b> data failed to load (${String(skRes.reason?.message||skRes.reason)}).`;
  if(plRes.status==='fulfilled'){
    PL_FEATURES=(plRes.value.features||[]).filter(f=>f.geometry);
    PL_FEATURES.forEach(f=>{f.properties=f.properties||{};f.properties.__country='PL'});
    plMsg=`<b>Poland · South:</b> ${PL_FEATURES.length.toLocaleString()} sections loaded.`;
  }else plMsg=`<b>Poland · South:</b> data failed to load (${String(plRes.reason?.message||plRes.reason)}).`;
  if(czRes.status==='fulfilled'){
    CZ_FEATURES=(czRes.value.features||[]).filter(f=>f.geometry);
    CZ_FEATURES.forEach(f=>{f.properties=f.properties||{};f.properties.__country='CZ'});
    czMsg=`<b>Czechia · 3 regions:</b> ${CZ_FEATURES.length.toLocaleString()} strict-QA sections loaded.`;
  }else czMsg=`<b>Czechia · 3 regions:</b> data failed to load (${String(czRes.reason?.message||czRes.reason)}).`;
  updateStatus(huMsg+'<br>'+skMsg+'<br>'+plMsg+'<br>'+czMsg);
  refreshAll(true);
  setTimeout(()=>map.invalidateSize(true),100);
}
document.getElementById('searchBtn').addEventListener('click',runMapSearch);
document.getElementById('mapSearch').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();runMapSearch()}});
document.querySelectorAll('.country,.cat,#day,#truckRisk,#maxTraffic,#skProfile').forEach(x=>x.addEventListener('change',render));
map.on('zoomend',applyZoomStyles);
document.getElementById('menu').onclick=()=>{document.getElementById('side').classList.toggle('open');setTimeout(()=>map.invalidateSize(false),220)};
document.getElementById('close').onclick=()=>{const s=document.getElementById('sheet');s.classList.remove('open');s.style.display='';s.style.visibility=''};
map.on('click',()=>{const s=document.getElementById('sheet');s.classList.remove('open');s.style.display='';s.style.visibility='';if(isMob())document.getElementById('side').classList.remove('open')});
let lastMobile=isMob();
window.addEventListener('resize',()=>setTimeout(()=>{const now=isMob();if(now!==lastMobile){lastMobile=now;document.getElementById('sheet').classList.remove('open');render()}map.invalidateSize(false)},120));
window.addEventListener('orientationchange',()=>setTimeout(()=>map.invalidateSize(true),300));
loadTrafficData();


})();
