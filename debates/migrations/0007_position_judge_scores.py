from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("debates", "0006_verification_and_judge")]
    operations = [
        migrations.RemoveConstraint(model_name="judgescore", name="unique_judge_dimension"),
        migrations.AddField(model_name="judgescore", name="position_label", field=models.CharField(default="Overall", max_length=120), preserve_default=False),
        migrations.AddConstraint(model_name="judgescore", constraint=models.UniqueConstraint(fields=("evaluation", "position_label", "dimension"), name="unique_judge_position_dimension")),
    ]
