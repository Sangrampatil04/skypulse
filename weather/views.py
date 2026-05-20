import json, io, csv
from datetime import datetime
from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from .models import SearchHistory, FavoriteCity, AlertThreshold
from .services import (get_weather, get_aqi, geocode_city, calculate_health_risk,
    ai_explain_aqi, get_activity_plan, compare_cities_data, geocode_single,
    get_weather_by_city, get_aqi_by_city, get_aqi_label, get_aqi_color,
    get_health_advisory, travel_route_data, get_all_city_data)

def index(request):
    return render(request, 'weather/index.html')

def education_view(request):
    return render(request, 'weather/education.html')

def weather_api(request):
    lat, lon = request.GET.get('lat'), request.GET.get('lon')
    if not lat or not lon: return JsonResponse({"error":"Missing lat/lon"},status=400)
    data = get_weather(lat, lon)
    if not data: return JsonResponse({"error":"Failed to fetch weather"},status=500)
    return JsonResponse(data)

def aqi_api(request):
    lat, lon = request.GET.get('lat'), request.GET.get('lon')
    if not lat or not lon: return JsonResponse({"error":"Missing lat/lon"},status=400)
    data = get_aqi(lat, lon)
    if not data: return JsonResponse({"error":"Failed to fetch AQI"},status=500)
    return JsonResponse(data)

def geocode_api(request):
    q = request.GET.get('q','')
    if not q: return JsonResponse({"results":[]})
    return JsonResponse({"results": geocode_city(q)})

@csrf_exempt
def search_history_api(request):
    if request.method == 'GET':
        h = SearchHistory.objects.order_by('-searched_at')[:5]
        return JsonResponse({"history":[{"id":x.id,"city_name":x.city_name,"searched_at":x.searched_at.isoformat()} for x in h]})
    elif request.method == 'POST':
        try:
            body = json.loads(request.body)
            cn = body.get('city_name')
            if cn:
                SearchHistory.objects.create(city_name=cn, ip_address=request.META.get('REMOTE_ADDR'))
                return JsonResponse({"status":"success"})
            return JsonResponse({"error":"Missing city_name"},status=400)
        except: return JsonResponse({"error":"Invalid JSON"},status=400)

@csrf_exempt
def favorites_api(request):
    if request.method == 'GET':
        favs = FavoriteCity.objects.order_by('-added_at')[:8]
        return JsonResponse({"favorites":[{"id":f.id,"city_name":f.city_name,"lat":f.latitude,"lon":f.longitude} for f in favs]})
    elif request.method == 'POST':
        try:
            body = json.loads(request.body)
            cn, lat, lon = body.get('city_name'), body.get('lat'), body.get('lon')
            if cn and lat is not None and lon is not None:
                if FavoriteCity.objects.count() >= 8:
                    FavoriteCity.objects.order_by('added_at').first().delete()
                fav, _ = FavoriteCity.objects.get_or_create(city_name=cn, defaults={'latitude':lat,'longitude':lon})
                return JsonResponse({"status":"success","id":fav.id})
            return JsonResponse({"error":"Missing params"},status=400)
        except: return JsonResponse({"error":"Invalid JSON"},status=400)
    elif request.method == 'DELETE':
        try:
            body = json.loads(request.body)
            fid = body.get('id')
            if fid: FavoriteCity.objects.filter(id=fid).delete(); return JsonResponse({"status":"deleted"})
            return JsonResponse({"error":"Missing id"},status=400)
        except: return JsonResponse({"error":"Invalid JSON"},status=400)

# Feature 1: Health Risk
@csrf_exempt
def health_risk_api(request):
    if request.method != 'POST': return JsonResponse({"error":"POST only"},status=405)
    try:
        body = json.loads(request.body)
        result = calculate_health_risk(body.get('aqi',0), body.get('age',30), body.get('conditions',[]))
        return JsonResponse(result)
    except: return JsonResponse({"error":"Invalid request"},status=400)

# Feature 2: AI Explain
@csrf_exempt
def ai_explain_api(request):
    if request.method != 'POST': return JsonResponse({"error":"POST only"},status=405)
    try:
        d = json.loads(request.body)
        text = ai_explain_aqi(d.get('city',''), d.get('aqi',0), d.get('pm25',0), d.get('pm10',0),
            d.get('humidity',0), d.get('wind_speed',0), d.get('weather_desc',''), d.get('dominant_pollutant',''))
        return JsonResponse({"explanation": text})
    except Exception as e: return JsonResponse({"error":str(e)},status=500)

# Feature 3: Activity Planner
def activity_planner_api(request):
    lat, lon = request.GET.get('lat'), request.GET.get('lon')
    if not lat or not lon: return JsonResponse({"error":"Missing lat/lon"},status=400)
    slots = get_activity_plan(lat, lon)
    return JsonResponse({"slots": slots})

# Feature 4: Compare Cities
@csrf_exempt
def compare_api(request):
    if request.method != 'POST': return JsonResponse({"error":"POST only"},status=405)
    try:
        cities = json.loads(request.body).get('cities', [])
        if len(cities) < 2: return JsonResponse({"error":"Need at least 2 cities"},status=400)
        results = compare_cities_data(cities[:3])
        return JsonResponse({"comparison": results})
    except: return JsonResponse({"error":"Invalid request"},status=400)

# Feature 5: Alerts
@csrf_exempt
def alerts_set_api(request):
    if request.method != 'POST': return JsonResponse({"error":"POST only"},status=405)
    try:
        if not request.session.session_key: request.session.save()
        body = json.loads(request.body)
        alert = AlertThreshold.objects.create(
            session_key=request.session.session_key, city=body.get('city',''),
            threshold_aqi=body.get('threshold_aqi',100), health_conditions=body.get('conditions',[]))
        return JsonResponse({"status":"saved","id":alert.id})
    except: return JsonResponse({"error":"Invalid request"},status=400)

def alerts_check_api(request):
    lat, lon = request.GET.get('lat'), request.GET.get('lon')
    city = request.GET.get('city','')
    if not request.session.session_key: return JsonResponse({"alerts":[],"current_aqi":0})
    alerts = AlertThreshold.objects.filter(session_key=request.session.session_key, city__iexact=city, is_active=True)
    if not alerts.exists(): return JsonResponse({"alerts":[],"current_aqi":0})
    a = get_aqi(lat, lon) if lat and lon else None
    ad = a.get('data', a) if a else {}
    current_aqi = ad.get('aqi', 0) if isinstance(ad, dict) else 0
    triggered = []
    for al in alerts:
        if current_aqi >= al.threshold_aqi:
            triggered.append({'threshold':al.threshold_aqi,'current_aqi':current_aqi,'triggered':True,
                'advice':f'AQI {current_aqi} exceeds your threshold of {al.threshold_aqi}. Take precautions.'})
            al.last_triggered = datetime.now(); al.save()
    return JsonResponse({"alerts":triggered,"current_aqi":current_aqi})

# Feature 6: PDF/CSV Reports
def report_pdf_api(request):
    city = request.GET.get('city','Unknown')
    weather = get_weather_by_city(city)
    aqi_data = get_aqi_by_city(city)
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        styles = getSampleStyleSheet()
        elems = []
        elems.append(Paragraph(f"SkyPulse Air Quality Report - {city}", styles['Title']))
        elems.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
        elems.append(Spacer(1,20))
        data = [['Metric','Value','Status'],
            ['AQI', str(aqi_data.get('aqi',0)), get_aqi_label(aqi_data.get('aqi',0))],
            ['PM2.5', f"{aqi_data.get('pm25',0)} ug/m3", 'Live'],
            ['PM10', f"{aqi_data.get('pm10',0)} ug/m3", 'Live'],
            ['Temperature', f"{weather.get('temperature',0)} C", 'Live'],
            ['Humidity', f"{weather.get('humidity',0)}%", 'Live'],
            ['Wind Speed', f"{weather.get('wind_speed',0)} km/h", 'Live'],
            ['Pressure', f"{weather.get('pressure',0)} hPa", 'Live']]
        t = Table(data, colWidths=[180,150,150])
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#1a1a2e')),('TEXTCOLOR',(0,0),(-1,0),colors.white),
            ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('GRID',(0,0),(-1,-1),0.5,colors.grey),('FONTSIZE',(0,0),(-1,-1),11),('PADDING',(0,0),(-1,-1),8)]))
        elems.append(t); elems.append(Spacer(1,20))
        elems.append(Paragraph("Health Advisory", styles['Heading2']))
        elems.append(Paragraph(get_health_advisory(aqi_data.get('aqi',0)), styles['Normal']))
        doc.build(elems); buf.seek(0)
        resp = HttpResponse(buf, content_type='application/pdf')
        resp['Content-Disposition'] = f'attachment; filename="SkyPulse_{city}_{datetime.now().strftime("%Y%m%d")}.pdf"'
        return resp
    except Exception as e:
        return JsonResponse({"error":str(e)},status=500)

def report_csv_api(request):
    city = request.GET.get('city','Unknown')
    weather = get_weather_by_city(city)
    aqi_data = get_aqi_by_city(city)
    resp = HttpResponse(content_type='text/csv')
    resp['Content-Disposition'] = f'attachment; filename="SkyPulse_{city}.csv"'
    w = csv.writer(resp)
    w.writerow(['SkyPulse Report', city, datetime.now().strftime('%Y-%m-%d %H:%M')])
    w.writerow([]); w.writerow(['Metric','Value'])
    w.writerow(['AQI', aqi_data.get('aqi',0)]); w.writerow(['AQI Status', get_aqi_label(aqi_data.get('aqi',0))])
    w.writerow(['PM2.5', aqi_data.get('pm25',0)]); w.writerow(['PM10', aqi_data.get('pm10',0)])
    w.writerow(['Temperature', weather.get('temperature',0)]); w.writerow(['Humidity', weather.get('humidity',0)])
    w.writerow(['Wind Speed', weather.get('wind_speed',0)]); w.writerow(['Pressure', weather.get('pressure',0)])
    return resp

# Feature 7: Travel Route
@csrf_exempt
def travel_route_api(request):
    if request.method != 'POST': return JsonResponse({"error":"POST only"},status=405)
    try:
        cities = json.loads(request.body).get('cities',[])
        if len(cities) < 2: return JsonResponse({"error":"Need at least 2 cities"},status=400)
        result = travel_route_data(cities[:7])
        return JsonResponse(result)
    except: return JsonResponse({"error":"Invalid request"},status=400)

# Verification endpoint — lets teacher compare values with openweathermap.org
def verify_data(request):
    city = request.GET.get('city', 'Mumbai')
    data = get_all_city_data(city)
    if 'error' in data:
        return JsonResponse({'error': data['error']}, status=404)
    return JsonResponse({
        'city':        city,
        'data_source': 'OpenWeatherMap API',
        'api_docs':    'https://openweathermap.org/api',
        'live_values': {
            'temperature':       data.get('temperature'),
            'feels_like':        data.get('feels_like'),
            'humidity':          data.get('humidity'),
            'pressure':          data.get('pressure'),
            'wind_speed':        data.get('wind_speed'),
            'visibility':        data.get('visibility'),
            'aqi_numeric':       data.get('aqi_numeric'),
            'aqi_label':         data.get('aqi_label'),
            'pm25':              data.get('pm25'),
            'pm10':              data.get('pm10'),
            'o3':                data.get('o3'),
            'no2':               data.get('no2'),
            'dominant_pollutant': data.get('dominant_pollutant'),
        },
        'note': 'All values from OpenWeatherMap API. AQI is computed from PM2.5 using US EPA breakpoints.',
    })

# Trigger reload
