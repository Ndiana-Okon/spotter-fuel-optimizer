from django.db import models

class FuelStation(models.Model):
    opis_id = models.CharField(max_length=40, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=120, db_index=True)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.CharField(max_length=40, blank=True)
    retail_price = models.DecimalField(max_digits=7, decimal_places=4)
    latitude = models.FloatField(null=True, blank=True, db_index=True)
    longitude = models.FloatField(null=True, blank=True)
    geocode_status = models.CharField(max_length=20, default='pending')
    source_row = models.PositiveIntegerField(null=True, blank=True, unique=True)

    class Meta:
        indexes = [models.Index(fields=['state', 'city']), models.Index(fields=['latitude', 'longitude'])]
        ordering = ['retail_price']

    def __str__(self):
        return f'{self.name} - {self.city}, {self.state}'
