
window.__leafletReady=new Promise((resolve,reject)=>{
  if(window.L){resolve();return;}
  const urls=['https://unpkg.com/leaflet@1.9.4/dist/leaflet.js','https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js','https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.js'];
  let i=0;
  const next=()=>{
    if(i>=urls.length){reject(new Error('Leaflet could not be loaded'));return;}
    const sc=document.createElement('script');sc.src=urls[i++];sc.async=false;
    sc.onload=()=>window.L?resolve():next();sc.onerror=next;document.head.appendChild(sc);
  };
  next();
});
