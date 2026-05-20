// SkyPulse Weather App
class WeatherApp {
  constructor() {
    this.lat = null; this.lon = null; this.cityName = '';
    this.weatherData = null; this.aqiData = null;
    this.useCelsius = localStorage.getItem('unit') !== 'F';
    this.debounceTimer = null;
    this.init();
  }

  init() {
    this.bindEvents();
    this.loadFavorites();
    this.loadSearchHistory();
    this.generateBgElements();
    this.loadCity('Mumbai', 19.076, 72.8777);
  }

  bindEvents() {
    const si = document.getElementById('search-input');
    si.addEventListener('input', () => { clearTimeout(this.debounceTimer); this.debounceTimer = setTimeout(() => this.handleSearch(si.value), 300); });
    si.addEventListener('focus', () => { if(si.value.length > 1) document.getElementById('autocomplete-dropdown').classList.add('show'); });
    document.addEventListener('click', e => { if(!e.target.closest('.search-wrapper')) document.getElementById('autocomplete-dropdown').classList.remove('show'); });
    document.getElementById('gps-btn').addEventListener('click', () => this.detectGPS());
    document.getElementById('unit-toggle').addEventListener('click', () => this.toggleUnits());
    document.getElementById('add-fav-btn').addEventListener('click', () => this.addFavorite());
  }

  showToast(msg, type='info') {
    const c = document.getElementById('toast-container');
    const t = document.createElement('div'); t.className = `toast toast-${type}`; t.textContent = msg;
    c.appendChild(t);
    setTimeout(() => { t.classList.add('toast-out'); setTimeout(() => t.remove(), 300); }, 3000);
  }

  async loadCity(name, lat, lon) {
    this.cityName = name; this.lat = lat; this.lon = lon;
    document.getElementById('skeleton-wrapper').style.display = 'grid';
    document.getElementById('dashboard-grid').style.display = 'none';
    try {
      const [w, a] = await Promise.all([
        fetch(`/api/weather/?lat=${lat}&lon=${lon}`).then(r => r.json()),
        fetch(`/api/aqi/?lat=${lat}&lon=${lon}`).then(r => r.json())
      ]);
      this.weatherData = w; this.aqiData = a;
      this.saveSearch(name);
      this.renderAll();
    } catch(e) { this.showToast('Failed to fetch data', 'error'); console.error(e); }
    document.getElementById('skeleton-wrapper').style.display = 'none';
    document.getElementById('dashboard-grid').style.display = 'grid';
    this.animateEntrance();
  }

  renderAll() {
    if(!this.weatherData) return;
    const d = this.weatherData; const c = d.current;
    document.getElementById('city-name').textContent = this.cityName;
    const wDesc = this.getWeatherDesc(c.weather_code);
    document.getElementById('weather-desc').textContent = wDesc;
    document.getElementById('weather-icon').textContent = this.getWeatherEmoji(c.weather_code, c.is_day);
    const temp = this.useCelsius ? c.temperature_2m : c.temperature_2m * 9/5 + 32;
    const feels = this.useCelsius ? c.apparent_temperature : c.apparent_temperature * 9/5 + 32;
    const unit = this.useCelsius ? '°C' : '°F';
    document.getElementById('main-temp').textContent = Math.round(temp);
    document.getElementById('temp-unit').textContent = unit;
    document.getElementById('unit-toggle-label').textContent = this.useCelsius ? '°F' : '°C';
    document.getElementById('feels-like').textContent = Math.round(feels) + unit;
    document.getElementById('humidity').textContent = c.relative_humidity_2m + '%';
    document.getElementById('pressure').textContent = Math.round(c.pressure_msl) + ' hPa';
    document.getElementById('wind-speed').textContent = c.wind_speed_10m + ' km/h';
    document.getElementById('visibility').textContent = '10 km';
    const uvMax = d.daily?.uv_index_max?.[0]; document.getElementById('uv-index').textContent = uvMax != null ? uvMax.toFixed(1) : '--';
    document.getElementById('last-updated').textContent = 'Last updated: ' + new Date().toLocaleTimeString();
    this.updateBackground(c.weather_code, c.is_day, c._sunrise, c._sunset);
    this.renderHourly(d);
    this.renderDaily(d);
    this.renderAQI();
    this.renderSunMoon(d);
    this.renderWind(c);
    this.renderHumidity(c);
  }

  renderHourly(d) {
    const strip = document.getElementById('hourly-strip'); strip.innerHTML = '';
    if(!d.hourly) return;
    const now = new Date(); const nowH = now.getHours();
    for(let i = 0; i < 24; i++) {
      const idx = nowH + i; if(idx >= d.hourly.time.length) break;
      const t = new Date(d.hourly.time[idx]);
      const temp = this.useCelsius ? d.hourly.temperature_2m[idx] : d.hourly.temperature_2m[idx]*9/5+32;
      const s = document.createElement('div'); s.className = 'hourly-slot';
      s.innerHTML = `<div class="hourly-time">${t.getHours().toString().padStart(2,'0')}:00</div><div class="hourly-icon">${this.getWeatherEmoji(d.hourly.weather_code[idx], t.getHours()>6&&t.getHours()<19?1:0)}</div><div class="hourly-temp">${Math.round(temp)}°</div><div class="hourly-rain">💧${d.hourly.precipitation_probability[idx]||0}%</div>`;
      strip.appendChild(s);
    }
  }

  renderDaily(d) {
    const list = document.getElementById('daily-list'); list.innerHTML = '';
    if(!d.daily) return;
    const days = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
    const allMin = Math.min(...d.daily.temperature_2m_min);
    const allMax = Math.max(...d.daily.temperature_2m_max);
    const range = allMax - allMin || 1;
    for(let i = 0; i < d.daily.time.length; i++) {
      const dt = new Date(d.daily.time[i]);
      const hi = this.useCelsius ? d.daily.temperature_2m_max[i] : d.daily.temperature_2m_max[i]*9/5+32;
      const lo = this.useCelsius ? d.daily.temperature_2m_min[i] : d.daily.temperature_2m_min[i]*9/5+32;
      const left = ((d.daily.temperature_2m_min[i]-allMin)/range)*100;
      const width = ((d.daily.temperature_2m_max[i]-d.daily.temperature_2m_min[i])/range)*100;
      const row = document.createElement('div'); row.className = 'daily-row';
      row.innerHTML = `<span class="daily-day">${i===0?'Today':days[dt.getDay()]}</span><span class="daily-icon">${this.getWeatherEmoji(d.daily.weather_code[i],1)}</span><div class="daily-temp-bar"><span>${Math.round(lo)}°</span><div class="temp-bar-track"><div class="temp-bar-fill" style="width:${width}%;margin-left:${left}%"></div></div><span>${Math.round(hi)}°</span></div><span class="daily-rain-chance">💧${d.daily.precipitation_probability_max[i]||0}%</span><div class="daily-detail-expand"><span>🌅 ${d.daily.sunrise[i]?.split('T')[1]||'--'}</span><span>🌇 ${d.daily.sunset[i]?.split('T')[1]||'--'}</span><span>☀️ UV ${d.daily.uv_index_max[i]?.toFixed(1)||'--'}</span></div>`;
      row.addEventListener('click', () => row.classList.toggle('expanded'));
      list.appendChild(row);
    }
  }

  renderAQI() {
    const ad = this.aqiData?.data || this.aqiData;
    const aqi = ad?.aqi ?? '--';
    const aqiNum = typeof aqi === 'number' ? aqi : 0;
    const {color, label, msg} = this.getAQIInfo(aqiNum);
    document.getElementById('aqi-number').textContent = aqi;
    document.getElementById('aqi-number').style.color = color;
    document.getElementById('aqi-label').textContent = label;
    document.getElementById('aqi-health-msg').textContent = msg;
    document.getElementById('aqi-pulse-dot').style.background = color;
    this.drawAQIGauge(aqiNum, color);
    const iaqi = ad?.iaqi || {};
    const polls = {pm25:'pm25',pm10:'pm10',o3:'o3',no2:'no2',co:'co',so2:'so2'};
    Object.entries(polls).forEach(([k,id]) => {
      const v = iaqi[k]?.v ?? 0;
      const bar = document.getElementById(`${id}-bar`);
      const val = document.getElementById(`${id}-val`);
      if(bar) { bar.style.width = Math.min(v/3, 100) + '%'; bar.style.background = this.getAQIInfo(v*2).color; }
      if(val) val.textContent = v;
    });
  }

  drawAQIGauge(aqi, color) {
    const pointer = document.getElementById('aqiPointer');
    if(pointer) {
      const pct = Math.min(100, (aqi/500)*100);
      pointer.style.left = pct + '%';
      pointer.style.color = color;
    }
  }

  renderSunMoon(d) {
    if(!d.daily) return;
    const sr = d.daily.sunrise?.[0]?.split('T')[1] || '--';
    const ss = d.daily.sunset?.[0]?.split('T')[1] || '--';
    document.getElementById('sunrise-time').textContent = sr;
    document.getElementById('sunset-time').textContent = ss;
    const dayOfYear = Math.floor((new Date()-new Date(new Date().getFullYear(),0,0))/(86400000));
    const phases = ['🌑 New','🌒 Waxing Crescent','🌓 First Quarter','🌔 Waxing Gibbous','🌕 Full','🌖 Waning Gibbous','🌗 Last Quarter','🌘 Waning Crescent'];
    document.getElementById('moon-phase').textContent = phases[Math.floor((dayOfYear%29.5)/3.69)];
    this.drawSunArc(sr, ss);
  }

  drawSunArc(sr, ss) {
    const canvas = document.getElementById('sun-arc-canvas');
    if(!canvas) return;
    const ctx = canvas.getContext('2d'); const w=canvas.width, h=canvas.height;
    ctx.clearRect(0,0,w,h);
    ctx.beginPath(); ctx.ellipse(w/2,h-10,w/2-30,h-30,0,Math.PI,0); ctx.lineWidth=2; ctx.strokeStyle='rgba(255,200,50,0.3)'; ctx.setLineDash([5,5]); ctx.stroke(); ctx.setLineDash([]);
    const now = new Date();
    const srM = this.timeToMin(sr), ssM = this.timeToMin(ss), nowM = now.getHours()*60+now.getMinutes();
    const pct = Math.max(0, Math.min(1, (nowM-srM)/(ssM-srM)));
    const angle = Math.PI - pct * Math.PI;
    const sx = w/2 + (w/2-30)*Math.cos(angle), sy = (h-10) - (h-30)*Math.sin(angle);
    ctx.beginPath(); ctx.arc(sx, sy, 10, 0, 2*Math.PI); ctx.fillStyle = nowM>=srM&&nowM<=ssM ? '#FFD700' : '#8899aa'; ctx.fill();
    ctx.shadowBlur=20; ctx.shadowColor='#FFD700'; ctx.beginPath(); ctx.arc(sx,sy,10,0,2*Math.PI); ctx.fill(); ctx.shadowBlur=0;
    ctx.fillStyle='rgba(255,255,255,0.5)'; ctx.font='12px Plus Jakarta Sans';
    ctx.fillText(sr, 10, h-5); ctx.fillText(ss, w-50, h-5);
  }

  timeToMin(t) { if(!t||t==='--') return 720; const p=t.split(':'); return parseInt(p[0])*60+parseInt(p[1]); }

  renderWind(c) {
    document.getElementById('wind-speed-val').textContent = c.wind_speed_10m + ' km/h';
    document.getElementById('wind-gust-val').textContent = (c.wind_gusts_10m||'--') + ' km/h';
    document.getElementById('wind-dir-val').textContent = this.degToCompass(c.wind_direction_10m);
    document.getElementById('wind-beaufort').textContent = this.getBeaufort(c.wind_speed_10m);
    this.drawWindCompass(c.wind_direction_10m);
  }

  drawWindCompass(deg) {
    const canvas = document.getElementById('wind-compass');
    if(!canvas) return;
    const ctx = canvas.getContext('2d'); const w=canvas.width, h=canvas.height, cx=w/2, cy=h/2, r=70;
    ctx.clearRect(0,0,w,h);
    ctx.beginPath(); ctx.arc(cx,cy,r,0,2*Math.PI); ctx.lineWidth=2; ctx.strokeStyle='rgba(255,255,255,0.15)'; ctx.stroke();
    ['N','E','S','W'].forEach((d,i) => {
      const a = i*Math.PI/2 - Math.PI/2;
      ctx.fillStyle='rgba(255,255,255,0.5)'; ctx.font='bold 12px Plus Jakarta Sans'; ctx.textAlign='center'; ctx.textBaseline='middle';
      ctx.fillText(d, cx+Math.cos(a)*(r+14), cy+Math.sin(a)*(r+14));
    });
    const rad = (deg-90)*Math.PI/180;
    ctx.beginPath(); ctx.moveTo(cx+Math.cos(rad)*55, cy+Math.sin(rad)*55); ctx.lineTo(cx+Math.cos(rad+2.8)*12, cy+Math.sin(rad+2.8)*12); ctx.lineTo(cx+Math.cos(rad-2.8)*12, cy+Math.sin(rad-2.8)*12); ctx.closePath();
    ctx.fillStyle='rgba(108,99,255,0.8)'; ctx.fill();
  }

  renderHumidity(c) {
    document.getElementById('humidity-val-detail').textContent = c.relative_humidity_2m + '%';
    const fl = this.useCelsius ? c.apparent_temperature : c.apparent_temperature*9/5+32;
    document.getElementById('feels-like-detail').textContent = Math.round(fl) + (this.useCelsius?'°C':'°F');
    const h = c.relative_humidity_2m;
    document.getElementById('comfort-level').textContent = h<30?'Dry':h<60?'Comfortable':'Humid';
    this.drawHumidityGauge(h);
  }

  drawHumidityGauge(pct) {
    const fill = document.getElementById('humidity-bar-fill');
    if(fill) {
      fill.style.width = pct + '%';
    }
  }

  getAQIInfo(aqi) {
    if(aqi<=50) return {color:'#00e400',label:'Good',msg:'Air quality is satisfactory'};
    if(aqi<=100) return {color:'#ffff00',label:'Moderate',msg:'Acceptable quality, sensitive groups take care'};
    if(aqi<=150) return {color:'#ff7e00',label:'Unhealthy (SG)',msg:'Unhealthy for sensitive groups'};
    if(aqi<=200) return {color:'#ff0000',label:'Unhealthy',msg:'Everyone may experience effects'};
    if(aqi<=300) return {color:'#8f3f97',label:'Very Unhealthy',msg:'Health alert'};
    return {color:'#7e0023',label:'Hazardous',msg:'Emergency conditions'};
  }

  getWeatherDesc(code) {
    const map = {0:'Clear sky',1:'Mainly clear',2:'Partly cloudy',3:'Overcast',45:'Foggy',48:'Rime fog',51:'Light drizzle',53:'Drizzle',55:'Dense drizzle',61:'Slight rain',63:'Moderate rain',65:'Heavy rain',71:'Slight snow',73:'Moderate snow',75:'Heavy snow',77:'Snow grains',80:'Rain showers',81:'Moderate showers',82:'Violent showers',85:'Snow showers',86:'Heavy snow showers',95:'Thunderstorm',96:'Thunderstorm with hail',99:'Severe thunderstorm'};
    return map[code]||'Unknown';
  }

  getWeatherEmoji(code, isDay) {
    if(code===0) return isDay?'☀️':'🌙';
    if(code<=2) return isDay?'⛅':'🌤️';
    if(code===3) return '☁️';
    if(code<=48) return '🌫️';
    if(code<=55) return '🌦️';
    if(code<=65) return '🌧️';
    if(code<=77) return '❄️';
    if(code<=82) return '🌧️';
    if(code>=95) return '⛈️';
    return '🌡️';
  }

  degToCompass(d) {
    const dirs = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
    return dirs[Math.round(d/22.5)%16];
  }

  getBeaufort(s) {
    if(s<1) return '0 - Calm'; if(s<6) return '1 - Light air'; if(s<12) return '2 - Light breeze';
    if(s<20) return '3 - Gentle'; if(s<29) return '4 - Moderate'; if(s<39) return '5 - Fresh';
    if(s<50) return '6 - Strong'; if(s<62) return '7 - Near gale'; return '8+ - Gale';
  }

  updateBackground(weatherCode, isDay, sunrise, sunset) {
    const sky = document.getElementById('skyBg');
    if(!sky) return;

    const gradients = {
      night:   'linear-gradient(180deg,#0D1B2A 0%,#1B2838 50%,#0A1628 100%)',
      sunny:   'linear-gradient(180deg,#FFB74D 0%,#FF9800 30%,#29B6F6 100%)',
      cloudy:  'linear-gradient(180deg,#90A4AE 0%,#607D8B 50%,#78909C 100%)',
      rainy:   'linear-gradient(180deg,#546E7A 0%,#37474F 50%,#263238 100%)',
      clear:   'linear-gradient(180deg,#4FC3F7 0%,#0288D1 40%,#01579B 100%)',
      morning: 'linear-gradient(180deg,#FFCCBC 0%,#FF8A65 30%,#4FC3F7 100%)',
    };

    let gradient = gradients.clear;
    if (!isDay) gradient = gradients.night;
    else if ([61,63,65,80,81,82,95,96,99].includes(weatherCode)) gradient = gradients.rainy;
    else if ([1,2,3,45,48].includes(weatherCode)) gradient = gradients.cloudy;
    else if (weatherCode === 0) gradient = gradients.sunny;

    sky.style.background = gradient;
  }

  generateBgElements() {
    // Removed old background elements for the clean Apple look
  }

  async handleSearch(q) {
    const dd = document.getElementById('autocomplete-dropdown');
    if(q.length < 2) { dd.classList.remove('show'); return; }
    try {
      const r = await fetch(`/api/geocode/?q=${encodeURIComponent(q)}`);
      const d = await r.json();
      dd.innerHTML = '';
      if(d.results && d.results.length) {
        d.results.forEach(c => {
          const item = document.createElement('div'); item.className='autocomplete-item';
          item.innerHTML = `<span class="ac-city">${c.name}</span><span class="ac-country">${c.admin1||''}, ${c.country||''}</span>`;
          item.addEventListener('click', () => { dd.classList.remove('show'); document.getElementById('search-input').value = c.name; this.loadCity(c.name, c.latitude, c.longitude); });
          dd.appendChild(item);
        });
        dd.classList.add('show');
      } else dd.classList.remove('show');
    } catch(e) { console.error(e); }
  }

  detectGPS() {
    if(!navigator.geolocation) { this.showToast('Geolocation not supported','error'); return; }
    this.showToast('Detecting location...','info');
    navigator.geolocation.getCurrentPosition(
      pos => { this.loadCity('My Location', pos.coords.latitude, pos.coords.longitude); },
      () => this.showToast('Location access denied','error')
    );
  }

  toggleUnits() {
    this.useCelsius = !this.useCelsius;
    localStorage.setItem('unit', this.useCelsius ? 'C' : 'F');
    this.renderAll();
    this.showToast(`Switched to ${this.useCelsius?'Celsius':'Fahrenheit'}`, 'success');
  }

  async saveSearch(name) {
    try { await fetch('/api/search-history/', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({city_name:name}) }); this.loadSearchHistory(); } catch(e) {}
  }

  async loadSearchHistory() {
    try {
      const r = await fetch('/api/search-history/'); const d = await r.json();
      const c = document.getElementById('recent-searches'); c.innerHTML = '';
      (d.history||[]).forEach(h => {
        const t = document.createElement('span'); t.className='recent-tag'; t.textContent=h.city_name;
        t.addEventListener('click', () => { document.getElementById('search-input').value=h.city_name; this.handleSearch(h.city_name); });
        c.appendChild(t);
      });
    } catch(e) {}
  }

  async loadFavorites() {
    try {
      const r = await fetch('/api/favorites/'); const d = await r.json();
      const c = document.getElementById('favorites-list'); c.innerHTML = '';
      (d.favorites||[]).forEach(f => {
        const chip = document.createElement('div'); chip.className='fav-chip';
        chip.innerHTML = `<span>${f.city_name}</span><span class="fav-remove" data-id="${f.id}">✕</span>`;
        chip.querySelector('span:first-child').addEventListener('click', () => this.loadCity(f.city_name, f.lat, f.lon));
        chip.querySelector('.fav-remove').addEventListener('click', e => { e.stopPropagation(); this.removeFavorite(f.id); });
        c.appendChild(chip);
      });
    } catch(e) {}
  }

  async addFavorite() {
    if(!this.cityName||!this.lat) { this.showToast('No city loaded','error'); return; }
    try {
      await fetch('/api/favorites/', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({city_name:this.cityName,lat:this.lat,lon:this.lon}) });
      this.showToast(`${this.cityName} added to favorites`,'success');
      this.loadFavorites();
    } catch(e) { this.showToast('Failed to save','error'); }
  }

  async removeFavorite(id) {
    try {
      await fetch('/api/favorites/', { method:'DELETE', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id}) });
      this.loadFavorites();
    } catch(e) {}
  }

  animateEntrance() {
    if(typeof gsap === 'undefined') return;
    gsap.from('.glass-card', { y: 40, opacity: 0, duration: 0.6, stagger: 0.1, ease: 'power3.out' });
  }

  // ===== NEW FEATURES =====
  bindNewFeatures() {
    // Nav toggles
    document.querySelectorAll('.nav-btn[data-section]').forEach(b => {
      b.addEventListener('click', () => {
        const s = document.getElementById(b.dataset.section);
        if(s) {
          const isHidden = s.style.display === 'none';
          s.style.display = isHidden ? 'block' : 'none';
          if(isHidden) {
            setTimeout(() => {
              s.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }, 100);
          }
        }
      });
    });
    // F1: Health Risk
    const hs = document.getElementById('health-submit');
    if(hs) hs.addEventListener('click', () => this.calcHealthRisk());
    const hu = document.getElementById('health-update-btn');
    if(hu) hu.addEventListener('click', () => { document.getElementById('health-form-wrap').style.display='block'; document.getElementById('health-result').style.display='none'; });
    this.loadHealthProfile();
    // F2: AI
    const ab = document.getElementById('ai-explain-btn');
    if(ab) ab.addEventListener('click', () => this.fetchAIExplain());
    const ar = document.getElementById('ai-refresh-btn');
    if(ar) ar.addEventListener('click', () => this.fetchAIExplain());
    // F3: Activity tabs
    document.querySelectorAll('.activity-tab').forEach(t => {
      t.addEventListener('click', () => { document.querySelectorAll('.activity-tab').forEach(x=>x.classList.remove('active')); t.classList.add('active'); this.filterActivities(t.dataset.filter); });
    });
    // F4: Compare
    const cb = document.getElementById('compare-btn');
    if(cb) cb.addEventListener('click', () => this.compareCities());
    // F5: Alert slider
    const sl = document.getElementById('alert-slider');
    if(sl) sl.addEventListener('input', () => { document.getElementById('alert-threshold-display').textContent=sl.value; const c=this.getSliderColor(sl.value); document.getElementById('alert-color-preview').style.background=c; });
    const sa = document.getElementById('save-alert-btn');
    if(sa) sa.addEventListener('click', () => this.saveAlert());
    // F6: Reports
    const dp = document.getElementById('download-pdf-btn');
    if(dp) dp.addEventListener('click', () => { this.showToast('Generating PDF...','info'); window.open(`/api/report/pdf/?city=${encodeURIComponent(this.cityName)}`); });
    const dc = document.getElementById('download-csv-btn');
    if(dc) dc.addEventListener('click', () => { this.showToast('Generating CSV...','info'); window.open(`/api/report/csv/?city=${encodeURIComponent(this.cityName)}`); });
    // F7: Travel
    const atc = document.getElementById('add-travel-city');
    if(atc) atc.addEventListener('click', () => { const ti=document.getElementById('travel-inputs'); if(ti.children.length<7){ const inp=document.createElement('input'); inp.className='glass-input travel-input'; inp.placeholder=`City ${ti.children.length+1}`; ti.appendChild(inp); }});
    const tc = document.getElementById('travel-check-btn');
    if(tc) tc.addEventListener('click', () => this.checkTravelRoute());
    // Alert check interval
    setInterval(() => this.checkAlerts(), 600000);
  }

  // F1: Health Risk
  loadHealthProfile() {
    const saved = localStorage.getItem('healthProfile');
    if(saved) { const p=JSON.parse(saved); const ae=document.getElementById('health-age'); if(ae) ae.value=p.age||30; document.querySelectorAll('.cond-check input').forEach(cb=>{ if(p.conditions?.includes(cb.value)) cb.checked=true; }); }
  }
  async calcHealthRisk() {
    const age = parseInt(document.getElementById('health-age')?.value)||30;
    const conds = []; document.querySelectorAll('.cond-check input:checked').forEach(c=>conds.push(c.value));
    localStorage.setItem('healthProfile', JSON.stringify({age,conditions:conds}));
    const ad = this.aqiData?.data||this.aqiData; const aqi = ad?.aqi||0;
    try {
      const r = await fetch('/api/health-risk/', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({aqi,age,conditions:conds})});
      const d = await r.json();
      document.getElementById('health-form-wrap').style.display='none';
      document.getElementById('health-result').style.display='block';
      document.getElementById('health-score').textContent=d.score;
      document.getElementById('health-score').style.color=d.color;
      document.getElementById('health-label').textContent=d.label;
      document.getElementById('health-advice').textContent=d.general_advice;
      this.drawHealthGauge(d.score, d.color);
      const cl = document.getElementById('health-conditions-list'); cl.innerHTML='';
      (d.condition_details||[]).forEach(c => { cl.innerHTML+=`<div class="health-cond-item"><h4>${c.condition}<span class="impact-badge" style="background:rgba(255,255,255,0.1)">${c.impact}</span></h4><p>${c.advice}</p></div>`; });
    } catch(e) { this.showToast('Failed to calculate','error'); }
  }
  drawHealthGauge(score, color) {
    const cv=document.getElementById('health-gauge'); if(!cv) return;
    const ctx=cv.getContext('2d'),w=cv.width,h=cv.height,cx=w/2,cy=h/2,r=70;
    ctx.clearRect(0,0,w,h);
    ctx.beginPath(); ctx.arc(cx,cy,r,0.75*Math.PI,0.25*Math.PI); ctx.lineWidth=10; ctx.strokeStyle='rgba(255,255,255,0.08)'; ctx.lineCap='round'; ctx.stroke();
    const end=0.75*Math.PI+(score/100)*1.5*Math.PI;
    ctx.beginPath(); ctx.arc(cx,cy,r,0.75*Math.PI,end); ctx.lineWidth=10; ctx.strokeStyle=color; ctx.lineCap='round'; ctx.stroke();
  }

  // F2: AI Explain
  async fetchAIExplain() {
    document.getElementById('ai-explain-btn').style.display='none';
    document.getElementById('ai-loading').style.display='flex';
    document.getElementById('ai-result').style.display='none';
    const ad=this.aqiData?.data||this.aqiData; const c=this.weatherData?.current||{};
    try {
      const r = await fetch('/api/ai-explain/', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({city:this.cityName,aqi:ad?.aqi||0,pm25:ad?.iaqi?.pm25?.v||0,pm10:ad?.iaqi?.pm10?.v||0,humidity:c.relative_humidity_2m||0,wind_speed:c.wind_speed_10m||0,weather_desc:this.getWeatherDesc(c.weather_code||0),dominant_pollutant:'PM2.5'})});
      const d = await r.json(); const text=d.explanation||'';
      document.getElementById('ai-loading').style.display='none';
      document.getElementById('ai-result').style.display='block';
      const parts=text.split('\n').filter(l=>l.trim());
      let expl='',tips=[];
      parts.forEach(p=>{if(p.startsWith('TIP')) tips.push(p.replace(/^TIP \d+:\s*/,'')); else if(p.startsWith('EXPLANATION:')) expl=p.replace('EXPLANATION:','').trim(); else expl+=p+' ';});
      document.getElementById('ai-explanation').textContent=expl;
      const tc=document.getElementById('ai-tips'); tc.innerHTML='';
      tips.forEach(t=>{tc.innerHTML+=`<div class="ai-tip"><span class="ai-tip-icon">💡</span><span>${t}</span></div>`;});
    } catch(e) { this.showToast('AI explanation failed','error'); document.getElementById('ai-loading').style.display='none'; document.getElementById('ai-explain-btn').style.display='block'; }
  }

  // F3: Activity Planner
  async loadActivityPlan() {
    if(!this.lat) return;
    try {
      const r = await fetch(`/api/activity-planner/?lat=${this.lat}&lon=${this.lon}`);
      const d = await r.json(); this._activitySlots=d.slots||[];
      this.renderActivitySlots(this._activitySlots, 'all');
    } catch(e) { console.error(e); }
  }
  renderActivitySlots(slots, filter) {
    const tl=document.getElementById('activity-timeline'); if(!tl) return; tl.innerHTML='';
    const sorted=[...slots].sort((a,b)=>a.aqi-b.aqi); const best3=sorted.slice(0,3).map(s=>s.hour);
    const worst=sorted.length?sorted[sorted.length-1]:null;
    slots.forEach(s => {
      const isBest=best3.includes(s.hour);
      const dimmed=filter!=='all'&&!s.activities.some(a=>a.toLowerCase().includes(filter.toLowerCase()));
      const el=document.createElement('div'); el.className=`activity-slot${dimmed?' dimmed':''}`;
      const h=s.hour?.split('T')[1]?.substring(0,5)||'';
      el.innerHTML=`<div class="act-time">${h}</div><div class="act-bar" style="background:${s.color};height:${Math.max(10,Math.min(60,s.aqi))}px"></div><div class="act-aqi">${s.aqi}</div><div class="act-icon">${s.icon}</div>${isBest?'<span class="best-time-badge">Best</span>':''}`;
      tl.appendChild(el);
    });
    const ab=document.getElementById('activity-best');
    if(ab&&worst) ab.innerHTML=`🟢 Best hours for outdoor activity are highlighted. <span class="worst-time-badge">⚠️ Worst: ${worst.hour?.split('T')[1]?.substring(0,5)||''} (AQI ${worst.aqi})</span>`;
  }
  filterActivities(f) { if(this._activitySlots) this.renderActivitySlots(this._activitySlots, f); }

  // F4: Compare Cities
  async compareCities() {
    const cities=[1,2,3].map(i=>document.getElementById(`compare-city-${i}`)?.value?.trim()).filter(Boolean);
    if(cities.length<2){this.showToast('Enter at least 2 cities','error');return;}
    this.showToast('Comparing cities...','info');
    try {
      const r=await fetch('/api/compare/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cities})});
      const d=await r.json(); const cr=document.getElementById('compare-results'); cr.innerHTML='';
      if(d.comparison?.length) {
        cr.innerHTML=`<div class="compare-winner-banner">🏆 ${d.comparison[0].city} is the cleanest city right now!</div>`;
        d.comparison.forEach((c,i)=>{cr.innerHTML+=`<div class="compare-card${i===0?' winner':''}"><div class="compare-rank">${c.rank_label}</div><h3>${c.city}</h3><div class="compare-aqi" style="color:${c.aqi_color}">${c.aqi}</div><div style="font-size:0.8rem;color:${c.aqi_color}">${c.aqi_label}</div><div class="compare-stats"><div>🌡️ ${c.temperature}°C</div><div>💧 ${c.humidity}%</div><div>🌬️ ${c.wind_speed} km/h</div></div></div>`;});
      }
    } catch(e) { this.showToast('Comparison failed','error'); }
  }

  // F5: Alerts
  getSliderColor(v) { if(v<=50) return '#00e400'; if(v<=100) return '#ffff00'; if(v<=150) return '#ff7e00'; if(v<=200) return '#ff0000'; if(v<=300) return '#8f3f97'; return '#7e0023'; }
  async saveAlert() {
    const val=document.getElementById('alert-slider')?.value||100;
    try {
      await fetch('/api/alerts/set/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({city:this.cityName,threshold_aqi:parseInt(val),conditions:[]})});
      this.showToast(`Alert set for AQI ≥ ${val}`,'success');
      if('Notification' in window) Notification.requestPermission();
    } catch(e) { this.showToast('Failed to save alert','error'); }
  }
  async checkAlerts() {
    if(!this.cityName||!this.lat) return;
    try {
      const r=await fetch(`/api/alerts/check/?city=${encodeURIComponent(this.cityName)}&lat=${this.lat}&lon=${this.lon}`);
      const d=await r.json();
      if(d.alerts?.length) {
        d.alerts.forEach(a=>{ this.showToast(`⚠️ AQI Alert: ${a.advice}`,'error'); if('Notification' in window&&Notification.permission==='granted') new Notification('SkyPulse AQI Alert',{body:a.advice}); });
        const log=document.getElementById('alert-log');
        if(log) d.alerts.forEach(a=>{log.innerHTML+=`<div class="alert-log-item">⚠️ ${new Date().toLocaleTimeString()}: AQI ${a.current_aqi} exceeded ${a.threshold}</div>`;});
      }
    } catch(e) {}
  }

  // F7: Travel Route
  async checkTravelRoute() {
    const inputs=document.querySelectorAll('.travel-input');
    const cities=[...inputs].map(i=>i.value.trim()).filter(Boolean);
    if(cities.length<2){this.showToast('Enter at least 2 cities','error');return;}
    this.showToast('Checking route...','info');
    try {
      const r=await fetch('/api/travel-route/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cities})});
      const d=await r.json(); const tr=document.getElementById('travel-results'); tr.innerHTML='';
      if(d.route?.length) {
        let html='<div class="travel-route-list"><div class="travel-route-line"></div>';
        d.route.forEach((s,i)=>{
          const cls=i===0?'safest':i===d.route.length-1?'worst':'';
          html+=`<div class="travel-stop ${cls}"><div class="travel-stop-dot" style="border-color:${s.aqi_color}"></div><h4>${s.route_rank}. ${s.city} ${s.mask_needed?'😷':''}</h4><div class="travel-meta">AQI: <span style="color:${s.aqi_color};font-weight:700">${s.aqi}</span> · ${s.temperature}°C · 💧${s.humidity}%</div><div class="travel-rec">${s.recommendation}</div><div class="travel-meta">Best time: ${s.best_time}</div></div>`;
        });
        html+=`</div><div class="travel-summary">${d.summary}</div>`;
        tr.innerHTML=html;
      }
    } catch(e) { this.showToast('Route check failed','error'); }
  }
}

document.addEventListener('DOMContentLoaded', () => {
  const app = new WeatherApp();
  app.bindNewFeatures();
  // Load activity plan after initial city loads
  setTimeout(() => app.loadActivityPlan(), 3000);
});

