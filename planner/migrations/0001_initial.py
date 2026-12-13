from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name='FuelStation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('opis_id', models.CharField(db_index=True, max_length=40)),
                ('name', models.CharField(db_index=True, max_length=255)),
                ('address', models.CharField(blank=True, max_length=255)),
                ('city', models.CharField(db_index=True, max_length=120)),
                ('state', models.CharField(db_index=True, max_length=2)),
                ('rack_id', models.CharField(blank=True, max_length=40)),
                ('retail_price', models.DecimalField(decimal_places=4, max_digits=7)),
                ('latitude', models.FloatField(blank=True, db_index=True, null=True)),
                ('longitude', models.FloatField(blank=True, null=True)),
                ('geocode_status', models.CharField(default='pending', max_length=20)),
                ('source_row', models.PositiveIntegerField(blank=True, null=True, unique=True)),
            ],
            options={'ordering': ['retail_price']},
        ),
        migrations.AddIndex(model_name='fuelstation', index=models.Index(fields=['state', 'city'], name='planner_fue_state_8c0a33_idx')),
        migrations.AddIndex(model_name='fuelstation', index=models.Index(fields=['latitude', 'longitude'], name='planner_fue_latitud_8c1c93_idx')),
    ]
