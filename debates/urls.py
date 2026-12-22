from django.urls import path
from . import views, structured_views, judge_views
app_name = "debates"
urlpatterns = [path("debates/<int:pk>/judge/", judge_views.judge_debate, name="judge"), path("claims/<int:pk>/evidence/", judge_views.add_claim_evidence, name="add_evidence"),path("debates/<int:pk>/structured/start/", structured_views.start_structured, name="structured_start"), path("structured-runs/<int:pk>/cancel/", structured_views.cancel_structured, name="structured_cancel"),path("debates/new/", views.create_debate, name="create"), path("debates/<int:pk>/", views.debate_detail, name="detail"), path("debates/<int:pk>/cancel/", views.cancel, name="cancel")]
