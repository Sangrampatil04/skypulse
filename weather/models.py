from django.db import models

class SearchHistory(models.Model):
    city_name = models.CharField(max_length=255)
    searched_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    def __str__(self):
        return f"{self.city_name} at {self.searched_at}"

class FavoriteCity(models.Model):
    city_name = models.CharField(max_length=255)
    latitude = models.FloatField()
    longitude = models.FloatField()
    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.city_name

class AlertThreshold(models.Model):
    session_key = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    threshold_aqi = models.IntegerField()
    health_conditions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    last_triggered = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Alert for {self.city} at AQI {self.threshold_aqi}"
