import requests
from decouple import config
from concurrent.futures import ThreadPoolExecutor

OWM_KEY = config('OPENWEATHER_API_KEY', default='')
ANTHROPIC_KEY = config('ANTHROPIC_API_KEY', default='')
BASE = "https://api.openweathermap.org"


# ── OWM weather ID → WMO code (for JS emoji/desc lookup) ──────────────────
def owm_to_wmo(owm_id):
    if owm_id == 800: return 0
    if owm_id in (801,): return 1
    if owm_id == 802: return 2
    if owm_id in (803, 804): return 3
    if owm_id in (741,): return 45
    if owm_id in (300,301,302): return 51
    if owm_id in (310,311,312,313,314,321): return 53
    if owm_id in (500,501): return 61
    if owm_id in (502,503,504): return 65
    if owm_id in (520,521): return 80
    if owm_id in (522,531): return 82
    if owm_id in (600,601): return 71
    if owm_id in (602,): return 75
    if owm_id in (611,612,613,615,616,620,621,622): return 77
    if owm_id in (200,201,202,210,211,212,221,230,231,232): return 95
    if owm_id in (701,711,721,731,751,761,762,771,781): return 45
    return 3


# ── PM2.5 → US AQI numeric (so gauge shows 0-500 scale) ───────────────────
def pm25_to_aqi(pm):
    breakpoints = [
        (0.0,  12.0,   0,  50),
        (12.1, 35.4,  51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 150.4,151, 200),
        (150.5,250.4,201, 300),
        (250.5,350.4,301, 400),
        (350.5,500.4,401, 500),
    ]
    for lo_c, hi_c, lo_a, hi_a in breakpoints:
        if lo_c <= pm <= hi_c:
            return round(lo_a + (pm - lo_c) / (hi_c - lo_c) * (hi_a - lo_a))
    return 500 if pm > 500 else 0


# ── 1. Geocode ─────────────────────────────────────────────────────────────
def geocode_city(query):
    """Returns list of {name, latitude, longitude, admin1, country}"""
    url = f"{BASE}/geo/1.0/direct"
    try:
        r = requests.get(url, params={'q': query, 'limit': 5, 'appid': OWM_KEY}, timeout=6)
        r.raise_for_status()
        results = []
        for item in r.json():
            results.append({
                'name':      item.get('local_names', {}).get('en') or item['name'],
                'latitude':  item['lat'],
                'longitude': item['lon'],
                'admin1':    item.get('state', ''),
                'country':   item.get('country', ''),
            })
        print(f"[GEOCODE] {query} -> {[x['name'] for x in results]}")
        return results
    except Exception as e:
        print(f"[GEOCODE ERROR] {e}")
        return []


def geocode_single(city_name):
    results = geocode_city(city_name)
    if results:
        return results[0]['latitude'], results[0]['longitude']
    return None, None


# ── 2. Current weather → Open-Meteo-shaped current block ──────────────────
def get_current_owm(lat, lon):
    url = f"{BASE}/data/2.5/weather"
    try:
        r = requests.get(url, params={
            'lat': lat, 'lon': lon, 'appid': OWM_KEY,
            'units': 'metric', 'lang': 'en'
        }, timeout=8)
        r.raise_for_status()
        d = r.json()
        print(f"[OWM WEATHER] temp={d['main']['temp']} hum={d['main']['humidity']} wind={d['wind']['speed']}")
        return {
            'temperature_2m':        round(d['main']['temp'], 1),
            'apparent_temperature':  round(d['main']['feels_like'], 1),
            'relative_humidity_2m':  d['main']['humidity'],
            'pressure_msl':          d['main']['pressure'],
            'surface_pressure':      d['main']['pressure'],
            'wind_speed_10m':        round(d['wind']['speed'] * 3.6, 1),
            'wind_gusts_10m':        round(d['wind'].get('gust', 0) * 3.6, 1),
            'wind_direction_10m':    d['wind'].get('deg', 0),
            'weather_code':          owm_to_wmo(d['weather'][0]['id']),
            'cloud_cover':           d['clouds']['all'],
            'is_day':                1 if d.get('dt', 0) < d['sys']['sunset'] and d.get('dt', 0) > d['sys']['sunrise'] else 0,
            'precipitation':         d.get('rain', {}).get('1h', 0),
            'visibility':            round(d.get('visibility', 10000) / 1000, 1),
            '_sunrise':              d['sys']['sunrise'],
            '_sunset':               d['sys']['sunset'],
            '_owm_id':               d['weather'][0]['id'],
        }
    except Exception as e:
        print(f"[OWM WEATHER ERROR] {e}")
        return None


# ── 3. Forecast → Open-Meteo-shaped hourly + daily blocks ─────────────────
def get_forecast_owm(lat, lon):
    url = f"{BASE}/data/2.5/forecast"
    try:
        r = requests.get(url, params={
            'lat': lat, 'lon': lon, 'appid': OWM_KEY,
            'units': 'metric', 'lang': 'en'
        }, timeout=8)
        r.raise_for_status()
        d = r.json()

        hourly_time, hourly_temp, hourly_code, hourly_precip, hourly_aqi = [], [], [], [], []
        daily_map = {}

        for item in d['list']:
            from datetime import datetime, timezone
            dt_str = item['dt_txt']  # "2024-01-01 12:00:00"
            dt_obj = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
            iso = dt_obj.strftime('%Y-%m-%dT%H:%M')

            hourly_time.append(iso)
            hourly_temp.append(round(item['main']['temp'], 1))
            hourly_code.append(owm_to_wmo(item['weather'][0]['id']))
            hourly_precip.append(round(item.get('pop', 0) * 100))
            hourly_aqi.append(50)  # placeholder; OWM forecast AQI needs separate call

            date_key = dt_str[:10]
            if date_key not in daily_map:
                daily_map[date_key] = {
                    'temps_max': [], 'temps_min': [],
                    'codes': [], 'precip_probs': [],
                    'winds': [],
                    'dt_str': date_key,
                }
            daily_map[date_key]['temps_max'].append(item['main']['temp_max'])
            daily_map[date_key]['temps_min'].append(item['main']['temp_min'])
            daily_map[date_key]['codes'].append(owm_to_wmo(item['weather'][0]['id']))
            daily_map[date_key]['precip_probs'].append(item.get('pop', 0) * 100)
            daily_map[date_key]['winds'].append(item['wind']['speed'] * 3.6)

        daily_time, daily_code, daily_tmax, daily_tmin = [], [], [], []
        daily_precip, daily_wind, daily_uv, daily_sr, daily_ss = [], [], [], [], []

        for date_key, day in list(daily_map.items())[:7]:
            daily_time.append(date_key)
            daily_tmax.append(round(max(day['temps_max']), 1))
            daily_tmin.append(round(min(day['temps_min']), 1))
            from collections import Counter
            daily_code.append(Counter(day['codes']).most_common(1)[0][0])
            daily_precip.append(round(max(day['precip_probs'])))
            daily_wind.append(round(sum(day['winds']) / len(day['winds']), 1))
            daily_uv.append(None)
            daily_sr.append(f"{date_key}T06:00")
            daily_ss.append(f"{date_key}T18:30")

        return {
            'hourly': {
                'time': hourly_time,
                'temperature_2m': hourly_temp,
                'weather_code': hourly_code,
                'precipitation_probability': hourly_precip,
                'european_aqi': hourly_aqi,
            },
            'daily': {
                'time': daily_time,
                'weather_code': daily_code,
                'temperature_2m_max': daily_tmax,
                'temperature_2m_min': daily_tmin,
                'precipitation_probability_max': daily_precip,
                'wind_speed_10m_max': daily_wind,
                'uv_index_max': daily_uv,
                'sunrise': daily_sr,
                'sunset': daily_ss,
            }
        }
    except Exception as e:
        print(f"[OWM FORECAST ERROR] {e}")
        return {'hourly': {}, 'daily': {}}


# ── 4. get_weather(lat, lon) — same name, now uses OWM ────────────────────
def get_weather(lat, lon):
    cur = get_current_owm(lat, lon)
    fcast = get_forecast_owm(lat, lon)
    if not cur:
        return None
    # patch sunrise/sunset into daily if available
    if fcast.get('daily') and cur.get('_sunrise'):
        from datetime import datetime, timezone
        sr = datetime.fromtimestamp(cur['_sunrise'], tz=timezone.utc).strftime('%Y-%m-%dT%H:%M')
        ss = datetime.fromtimestamp(cur['_sunset'],  tz=timezone.utc).strftime('%Y-%m-%dT%H:%M')
        if fcast['daily'].get('sunrise'):
            fcast['daily']['sunrise'][0] = sr
            fcast['daily']['sunset'][0] = ss
    return {'current': cur, **fcast}


# ── 5. AQI — OWM air_pollution → WAQI-shaped response ────────────────────
def get_aqi(lat, lon):
    url = f"{BASE}/data/2.5/air_pollution"
    try:
        r = requests.get(url, params={'lat': lat, 'lon': lon, 'appid': OWM_KEY}, timeout=8)
        r.raise_for_status()
        d = r.json()
        item = d['list'][0]
        comp = item['components']
        pm25 = round(comp.get('pm2_5', 0), 1)
        pm10 = round(comp.get('pm10',  0), 1)
        aqi_numeric = pm25_to_aqi(pm25)

        print(f"[OWM AQI] OWM index={item['main']['aqi']} PM2.5={pm25} PM10={pm10} -> numeric AQI={aqi_numeric}")

        # Dominant pollutant
        cands = {'pm25': pm25, 'pm10': pm10,
                 'o3': comp.get('o3', 0), 'no2': comp.get('no2', 0),
                 'so2': comp.get('so2', 0)}
        dominant = max(cands, key=cands.get)

        # Return WAQI-shaped dict so JS reads data.aqi, data.iaqi.pm25.v etc.
        return {
            'status': 'ok',
            'data': {
                'aqi': aqi_numeric,
                'dominentpol': dominant,
                'city': {'name': ''},
                'time': {'s': ''},
                'iaqi': {
                    'pm25': {'v': pm25},
                    'pm10': {'v': pm10},
                    'o3':   {'v': round(comp.get('o3',  0), 1)},
                    'no2':  {'v': round(comp.get('no2', 0), 1)},
                    'so2':  {'v': round(comp.get('so2', 0), 1)},
                    'co':   {'v': round(comp.get('co',  0) / 1000, 2)},
                },
            }
        }
    except Exception as e:
        print(f"[OWM AQI ERROR] {e}")
        return None


# ── 6. Master function for verify endpoint ────────────────────────────────
def get_all_city_data(city_name):
    results = geocode_city(city_name)
    if not results:
        return {'error': f'City "{city_name}" not found'}
    geo = results[0]
    lat, lon = geo['latitude'], geo['longitude']
    cur = get_current_owm(lat, lon)
    aqi = get_aqi(lat, lon)
    if not cur:
        return {'error': 'Weather data unavailable'}
    aqi_data = aqi['data'] if aqi else {}
    iaqi = aqi_data.get('iaqi', {})
    return {
        'city':        geo['name'],
        'country':     geo['country'],
        'lat': lat, 'lon': lon,
        'temperature':    cur['temperature_2m'],
        'feels_like':     cur['apparent_temperature'],
        'humidity':       cur['relative_humidity_2m'],
        'pressure':       cur['pressure_msl'],
        'wind_speed':     cur['wind_speed_10m'],
        'wind_direction': cur['wind_direction_10m'],
        'visibility':     cur['visibility'],
        'aqi_numeric':    aqi_data.get('aqi'),
        'aqi_label':      get_aqi_label(aqi_data.get('aqi', 0)),
        'pm25':           iaqi.get('pm25', {}).get('v'),
        'pm10':           iaqi.get('pm10', {}).get('v'),
        'o3':             iaqi.get('o3',   {}).get('v'),
        'no2':            iaqi.get('no2',  {}).get('v'),
        'dominant_pollutant': aqi_data.get('dominentpol'),
    }


# ── 7. Helpers used by views ───────────────────────────────────────────────
def get_weather_by_city(city):
    lat, lon = geocode_single(city)
    if not lat: return {}
    w = get_weather(lat, lon)
    if not w: return {}
    c = w.get('current', {})
    return {
        'temperature': c.get('temperature_2m', 0),
        'humidity':    c.get('relative_humidity_2m', 0),
        'wind_speed':  c.get('wind_speed_10m', 0),
        'pressure':    c.get('pressure_msl', 0),
    }


def get_aqi_by_city(city):
    lat, lon = geocode_single(city)
    if not lat: return {'aqi': 0, 'pm25': 0, 'pm10': 0}
    a = get_aqi(lat, lon)
    if not a: return {'aqi': 0, 'pm25': 0, 'pm10': 0}
    ad = a.get('data', {})
    iaqi = ad.get('iaqi', {})
    return {
        'aqi':  ad.get('aqi', 0),
        'pm25': iaqi.get('pm25', {}).get('v', 0),
        'pm10': iaqi.get('pm10', {}).get('v', 0),
    }


def get_aqi_label(aqi):
    if aqi is None: return 'Unknown'
    if aqi <= 50:   return 'Good'
    if aqi <= 100:  return 'Moderate'
    if aqi <= 150:  return 'Unhealthy (SG)'
    if aqi <= 200:  return 'Unhealthy'
    if aqi <= 300:  return 'Very Unhealthy'
    return 'Hazardous'


def get_aqi_color(aqi):
    if aqi is None: return '#888888'
    if aqi <= 50:   return '#00e400'
    if aqi <= 100:  return '#ffff00'
    if aqi <= 150:  return '#ff7e00'
    if aqi <= 200:  return '#ff0000'
    if aqi <= 300:  return '#8f3f97'
    return '#7e0023'


def get_health_advisory(aqi):
    if aqi <= 50:   return 'Air quality is Good. Enjoy outdoor activities freely.'
    if aqi <= 100:  return 'Acceptable quality. Sensitive individuals should limit prolonged outdoor exertion.'
    if aqi <= 150:  return 'Members of sensitive groups may experience health effects.'
    if aqi <= 200:  return 'Everyone may begin to experience health effects.'
    if aqi <= 300:  return 'Health alert: everyone may experience more serious health effects.'
    return 'Emergency conditions. The entire population is likely to be affected.'


# ── 8. Feature helpers ─────────────────────────────────────────────────────
def calculate_health_risk(aqi, age, conditions):
    if aqi <= 50:   base = 5
    elif aqi <= 100: base = 20
    elif aqi <= 200: base = 40
    elif aqi <= 300: base = 60
    elif aqi <= 400: base = 80
    else:            base = 95
    age_bonus = 15 if (age < 12 or age > 65) else (8 if age > 50 else 0)
    condition_bonus = 0; condition_details = []
    cond_map = {
        'asthma':        ('Asthma',        'High',      20, 'Keep inhaler ready. Avoid outdoor activity above AQI 100.'),
        'diabetes':      ('Diabetes',      'Moderate',  10, 'Air pollution increases blood sugar. Monitor levels closely.'),
        'heart_disease': ('Heart Disease', 'Very High', 25, 'Avoid all outdoor exertion. Keep emergency medication handy.'),
        'pregnancy':     ('Pregnancy',     'High',      18, 'Stay indoors with air purifier running.'),
        'copd':          ('COPD',          'Very High', 22, 'Oxygen saturation may drop. Use supplemental oxygen if prescribed.'),
    }
    for c in conditions:
        if c in cond_map:
            name, impact, bonus, advice = cond_map[c]
            condition_bonus += bonus
            condition_details.append({'condition': name, 'impact': impact, 'advice': advice})
    score = min(100, base + age_bonus + condition_bonus)
    if score <= 20:   label, color = 'Low Risk',       '#00e400'
    elif score <= 45: label, color = 'Moderate Risk',  '#ffde33'
    elif score <= 65: label, color = 'High Risk',      '#ff9933'
    elif score <= 85: label, color = 'Very High Risk', '#cc0033'
    else:             label, color = 'Dangerous',      '#7e0023'
    return {'score': score, 'label': label, 'color': color, 'age_factor': age_bonus,
            'condition_details': condition_details,
            'general_advice': f'Your personal risk score is {score}/100 based on current AQI of {aqi}.'}


def ai_explain_aqi(city, aqi, pm25, pm10, humidity, wind_speed, weather_desc, dominant_pollutant):
    if not ANTHROPIC_KEY or ANTHROPIC_KEY == 'your_anthropic_api_key_here':
        quality = 'good' if aqi <= 50 else 'moderate' if aqi <= 100 else 'unhealthy'
        return (f"EXPLANATION: The air quality in {city} is currently at AQI {aqi}, which is {quality}. "
                f"Wind speeds of {wind_speed} km/h are {'helping disperse' if wind_speed and float(str(wind_speed).replace('None','0')) > 15 else 'not strong enough to clear'} pollutants. "
                f"The {weather_desc.lower()} conditions and {humidity}% humidity {'trap pollutants near the ground' if humidity and int(str(humidity).replace('None','0')) > 70 else 'allow some natural air cleaning'}.\n"
                f"TIP 1: {'Enjoy outdoor activities freely today!' if aqi <= 50 else 'Limit prolonged outdoor exercise.'}\n"
                f"TIP 2: {'Keep windows open for fresh air.' if aqi <= 50 else 'Run an air purifier indoors.'}")
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_KEY)
        msg = client.messages.create(model="claude-sonnet-4-20250514", max_tokens=300, messages=[{"role": "user", "content":
            f"City: {city}\nAQI: {aqi}\nPM2.5: {pm25}\nPM10: {pm10}\nHumidity: {humidity}%\nWind: {wind_speed} km/h\nWeather: {weather_desc}\nDominant: {dominant_pollutant}\n\n"
            "Write 3-sentence plain English explanation of WHY the air quality is like this. Then 2 actionable tips.\nFormat:\nEXPLANATION: [3 sentences]\nTIP 1: [tip]\nTIP 2: [tip]"}])
        return msg.content[0].text
    except Exception as e:
        return f"EXPLANATION: Unable to generate AI explanation. Error: {str(e)}\nTIP 1: Check AQI and plan accordingly.\nTIP 2: Stay informed about air quality changes."


def get_activity_safety(aqi_value):
    if aqi_value <= 50:   return {'level': 'Excellent', 'color': '#00e400', 'icon': '✅', 'activities': ['Jogging', 'Cycling', 'Outdoor Yoga', 'Kids Play']}
    elif aqi_value <= 100: return {'level': 'Good',     'color': '#ffde33', 'icon': '🟡', 'activities': ['Walking', 'Light Exercise', 'Outdoor Work']}
    elif aqi_value <= 200: return {'level': 'Moderate', 'color': '#ff9933', 'icon': '⚠️', 'activities': ['Short walks only', 'Limit outdoor time']}
    else:                  return {'level': 'Avoid',    'color': '#cc0033', 'icon': '🚫', 'activities': ['Stay indoors', 'Use air purifier']}


def get_activity_plan(lat, lon):
    weather = get_weather(lat, lon)
    if not weather or 'hourly' not in weather: return []
    hourly = weather['hourly']
    from datetime import datetime
    now_h = datetime.now().hour
    slots = []
    for i in range(24):
        idx = now_h + i
        if idx >= len(hourly.get('time', [])): break
        aqi_val = hourly.get('european_aqi', [0]*200)[idx] or 30
        safety = get_activity_safety(aqi_val)
        slots.append({'hour': hourly['time'][idx], 'aqi': aqi_val, **safety})
    return slots


def compare_cities_data(cities):
    def fetch_one(city):
        lat, lon = geocode_single(city)
        if lat is None: return {'city': city, 'error': 'City not found'}
        w = get_weather(lat, lon); a = get_aqi(lat, lon)
        ad = a.get('data', {}) if a else {}
        aqi = ad.get('aqi', 0)
        cur = w.get('current', {}) if w else {}
        return {'city': city, 'aqi': aqi, 'aqi_label': get_aqi_label(aqi), 'aqi_color': get_aqi_color(aqi),
                'temperature': cur.get('temperature_2m', 0), 'humidity': cur.get('relative_humidity_2m', 0),
                'wind_speed': cur.get('wind_speed_10m', 0), 'pm25': ad.get('iaqi', {}).get('pm25', {}).get('v', 0)}
    with ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(fetch_one, cities))
    results = [r for r in results if 'error' not in r]
    results.sort(key=lambda x: x['aqi'])
    labels = ['🥇 Cleanest', '🥈 Middle', '🥉 Most Polluted']
    for i, r in enumerate(results):
        r['rank'] = i + 1; r['rank_label'] = labels[min(i, len(labels)-1)]
    return results


def travel_route_data(cities):
    def fetch_one(city):
        lat, lon = geocode_single(city)
        if lat is None: return {'city': city, 'error': 'Not found'}
        w = get_weather(lat, lon); a = get_aqi(lat, lon)
        ad = a.get('data', {}) if a else {}
        aqi = ad.get('aqi', 0); cur = w.get('current', {}) if w else {}
        return {'city': city, 'aqi': aqi, 'aqi_label': get_aqi_label(aqi), 'aqi_color': get_aqi_color(aqi),
                'temperature': cur.get('temperature_2m', 0), 'humidity': cur.get('relative_humidity_2m', 0),
                'pm25': ad.get('iaqi', {}).get('pm25', {}).get('v', 0),
                'safety_score': max(0, 100-aqi), 'mask_needed': aqi > 100,
                'recommendation': get_travel_rec(aqi),
                'best_time': 'Early morning (5am-8am)' if aqi > 100 else 'Any time today'}
    with ThreadPoolExecutor(max_workers=5) as ex:
        results = list(ex.map(fetch_one, cities))
    results = [r for r in results if 'error' not in r]
    results.sort(key=lambda x: x['aqi'])
    for i, r in enumerate(results): r['route_rank'] = i + 1
    safest = results[0]['city'] if results else 'N/A'
    worst  = results[-1]['city'] if results else 'N/A'
    return {'route': results, 'safest_city': safest, 'avoid_city': worst,
            'summary': f"On your route, {safest} has the cleanest air. Avoid prolonged outdoor time in {worst}."}


def get_travel_rec(aqi):
    if aqi <= 50:  return "Great day to visit! Enjoy outdoor activities freely."
    if aqi <= 100: return "Good to visit. Sensitive groups may want to limit outdoor time."
    if aqi <= 200: return "Visit with caution. Carry a mask. Limit outdoor exposure."
    if aqi <= 300: return "Try to reschedule. Wear N95 mask if visiting."
    return "Strongly avoid visiting today. Very hazardous air quality."
