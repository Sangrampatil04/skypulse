from django.urls import path
from . import views
from .views import verify_data

urlpatterns = [
    path('', views.index, name='index'),
    path('education/', views.education_view, name='education'),
    path('api/weather/', views.weather_api, name='weather_api'),
    path('api/aqi/', views.aqi_api, name='aqi_api'),
    path('api/geocode/', views.geocode_api, name='geocode_api'),
    path('api/search-history/', views.search_history_api, name='search_history_api'),
    path('api/favorites/', views.favorites_api, name='favorites_api'),
    path('api/health-risk/', views.health_risk_api, name='health_risk_api'),
    path('api/ai-explain/', views.ai_explain_api, name='ai_explain_api'),
    path('api/activity-planner/', views.activity_planner_api, name='activity_planner_api'),
    path('api/compare/', views.compare_api, name='compare_api'),
    path('api/alerts/set/', views.alerts_set_api, name='alerts_set'),
    path('api/alerts/check/', views.alerts_check_api, name='alerts_check'),
    path('api/report/pdf/', views.report_pdf_api, name='report_pdf'),
    path('api/report/csv/', views.report_csv_api, name='report_csv'),
    path('api/travel-route/', views.travel_route_api, name='travel_route'),
    path('api/verify/', verify_data, name='verify_data'),
]
