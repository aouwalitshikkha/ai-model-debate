import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("debates", "0005_rebuttal_source_turn")]
    operations = [
        migrations.AddField(model_name="debateclaim", name="verification_status", field=models.CharField(choices=[("unverified", "Unverified"), ("supports", "Supported by reviewed evidence"), ("contradicts", "Contradicted by reviewed evidence"), ("insufficient", "Insufficient evidence")], db_index=True, default="unverified", max_length=20)),
        migrations.CreateModel(name="DebateEvidence", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("title", models.CharField(max_length=300)), ("source_url", models.URLField(blank=True, max_length=1000)),
            ("excerpt", models.TextField(blank=True)), ("provenance", models.CharField(choices=[("user_supplied", "User supplied"), ("manually_checked", "Manually checked by user")], default="user_supplied", max_length=30)),
            ("verification_status", models.CharField(choices=[("unverified", "Unverified"), ("supports", "Supports claim"), ("contradicts", "Contradicts claim"), ("insufficient", "Insufficient / inconclusive")], db_index=True, default="unverified", max_length=20)),
            ("checked_at", models.DateTimeField(blank=True, null=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("claim", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="evidence", to="debates.debateclaim")),
        ], options={"ordering": ["id"]}),
        migrations.CreateModel(name="JudgeEvaluation", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("status", models.CharField(choices=[("queued", "Queued"), ("completed", "Completed"), ("failed", "Failed")], db_index=True, default="queued", max_length=20)),
            ("blind", models.BooleanField(default=True)), ("rubric", models.JSONField(default=dict)),
            ("overall_explanation", models.TextField(blank=True)), ("raw_output", models.TextField(blank=True)),
            ("usage", models.JSONField(blank=True, default=dict)), ("latency_ms", models.PositiveIntegerField(blank=True, null=True)),
            ("error_message", models.CharField(blank=True, max_length=500)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("completed_at", models.DateTimeField(blank=True, null=True)),
            ("debate", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="judge_evaluations", to="debates.debate")),
            ("evaluator_model", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="judge_evaluations", to="opencode.availablemodel")),
        ], options={"ordering": ["-created_at"]}),
        migrations.CreateModel(name="JudgeScore", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("dimension", models.CharField(max_length=60)), ("weight", models.PositiveSmallIntegerField(default=0)),
            ("score", models.DecimalField(decimal_places=2, max_digits=5)), ("explanation", models.TextField()),
            ("transcript_refs", models.JSONField(blank=True, default=list)),
            ("evaluation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="scores", to="debates.judgeevaluation")),
        ], options={"ordering": ["id"]}),
        migrations.AddConstraint(model_name="judgescore", constraint=models.UniqueConstraint(fields=("evaluation", "dimension"), name="unique_judge_dimension")),
        migrations.CreateModel(name="FinalDecision", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("outcome", models.CharField(choices=[("winner", "Winner"), ("qualified_consensus", "Qualified Consensus"), ("split_decision", "Split Decision"), ("inconclusive", "Inconclusive")], max_length=30)),
            ("executive_answer", models.TextField()), ("best_supported_position", models.TextField(blank=True)),
            ("supporting_arguments", models.JSONField(blank=True, default=list)), ("strongest_objections", models.JSONField(blank=True, default=list)),
            ("limitations", models.JSONField(blank=True, default=list)), ("unresolved_questions", models.JSONField(blank=True, default=list)),
            ("uncertainty", models.TextField(blank=True)), ("minority_report", models.TextField(blank=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("debate", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="final_decisions", to="debates.debate")),
            ("evaluation", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="decision", to="debates.judgeevaluation")),
        ], options={"ordering": ["-created_at"]}),
    ]
