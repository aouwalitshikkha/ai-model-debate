from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("debates", "0007_position_judge_scores")]
    operations = [
        migrations.AddField(model_name="judgeevaluation", name="position_totals", field=models.JSONField(blank=True, default=dict)),
    ]
