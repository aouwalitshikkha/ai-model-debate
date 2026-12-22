import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("debates", "0003_claims_critiques_revisions")]
    operations = [migrations.CreateModel(name="DebateExtraction", fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("status",models.CharField(default="pending",max_length=20)),("raw_output",models.TextField(blank=True)),("error_message",models.CharField(blank=True,max_length=500)),("schema_version",models.CharField(default="1.0",max_length=20)),("created_at",models.DateTimeField(auto_now_add=True)),("completed_at",models.DateTimeField(blank=True,null=True)),("response",models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name="structured_extraction",to="debates.modelresponse"))])]
