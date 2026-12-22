import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("debates", "0004_debate_extraction")]
    operations = [migrations.AddField(model_name="debaterebuttal", name="source_turn", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="rebuttals_submitted", to="debates.debateturn"))]
