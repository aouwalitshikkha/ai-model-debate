import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [("opencode", "0001_initial")]
    operations = [
        migrations.CreateModel(name="Debate", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("question", models.TextField()),
            ("status", models.CharField(choices=[("draft","Draft"),("queued","Queued"),("running","Running"),("completed","Completed"),("partial","Partial"),("failed","Failed"),("cancelled","Cancelled")], db_index=True, default="draft", max_length=20)),
            ("max_concurrency", models.PositiveSmallIntegerField(default=3)),
            ("created_at", models.DateTimeField(auto_now_add=True)), ("started_at", models.DateTimeField(blank=True,null=True)),
            ("completed_at", models.DateTimeField(blank=True,null=True)), ("error_message", models.CharField(blank=True,max_length=500)),
        ], options={"ordering":["-created_at"]}),
        migrations.CreateModel(name="DebateParticipant", fields=[
            ("id", models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("status", models.CharField(choices=[("queued","Queued"),("running","Running"),("completed","Completed"),("failed","Failed"),("cancelled","Cancelled")],db_index=True,default="queued",max_length=20)),
            ("latency_ms",models.PositiveIntegerField(blank=True,null=True)), ("usage",models.JSONField(blank=True,default=dict)),
            ("error_message",models.CharField(blank=True,max_length=500)), ("created_at",models.DateTimeField(auto_now_add=True)),
            ("completed_at",models.DateTimeField(blank=True,null=True)),
            ("debate",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="participants",to="debates.debate")),
            ("model",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="debate_participations",to="opencode.availablemodel")),
        ], options={"ordering":["id"]}),
        migrations.CreateModel(name="ModelResponse", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("content",models.TextField()), ("raw_usage",models.JSONField(blank=True,default=dict)), ("created_at",models.DateTimeField(auto_now_add=True)),
            ("participant",models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name="response",to="debates.debateparticipant")),
        ]),
        migrations.AddConstraint(model_name="debateparticipant",constraint=models.UniqueConstraint(fields=("debate","model"),name="unique_model_per_debate")),
    ]
