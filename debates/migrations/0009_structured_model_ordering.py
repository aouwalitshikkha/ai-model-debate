from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("debates", "0008_judge_position_totals"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="debateargument",
            options={"ordering": ["id"]},
        ),
        migrations.AlterModelOptions(
            name="debateclaim",
            options={"ordering": ["id"]},
        ),
        migrations.AlterModelOptions(
            name="debaterevision",
            options={"ordering": ["version"]},
        ),
    ]
