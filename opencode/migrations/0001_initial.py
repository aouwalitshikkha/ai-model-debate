from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="AvailableModel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("model_id", models.CharField(max_length=255, unique=True)),
                ("display_name", models.CharField(max_length=255)),
                ("model_type", models.CharField(blank=True, default="chat", max_length=40)),
                ("provider", models.CharField(blank=True, max_length=120)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("enabled", models.BooleanField(default=True)),
                ("discovered_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["display_name", "model_id"]},
        ),
        migrations.CreateModel(
            name="ModelTestRun",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("prompt", models.TextField()),
                ("response", models.TextField(blank=True)),
                ("usage", models.JSONField(blank=True, default=dict)),
                ("latency_ms", models.PositiveIntegerField(blank=True, null=True)),
                ("status", models.CharField(default="completed", max_length=20)),
                ("error_message", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("model", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="test_runs", to="opencode.availablemodel")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
