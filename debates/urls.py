from django.urls import path
from . import views, structured_views, judge_views, phase5_views, chat_views

app_name = "debates"
urlpatterns = [
    path("debates/chat/new/", chat_views.create_chat, name="chat_create"),
    path("debates/chat/<int:pk>/progress/", chat_views.chat_progress, name="chat_progress"),
    path("debates/chat/<int:pk>/cancel/", chat_views.cancel_chat, name="chat_cancel"),
    path("debates/chat/<int:pk>/evidence/", chat_views.add_chat_evidence, name="chat_evidence"),
    path("debates/chat/<int:pk>/judge/", chat_views.rerun_chat_judge, name="chat_rerun_judge"),
    path("debates/chat/<int:pk>/", chat_views.chat_detail, name="chat_detail"),
    path("debates/history/", phase5_views.debate_history, name="history"),
    path("debates/evidence/", phase5_views.evidence_explorer, name="evidence"),
    path("debates/judge-room/", phase5_views.judge_room, name="judge_room"),
    path("debates/analytics/", phase5_views.debate_analytics, name="analytics"),
    path("debates/<int:pk>/progress/", phase5_views.debate_progress, name="progress"),
    path("debates/<int:pk>/export.json", phase5_views.export_debate_json, name="export_json"),
    path("debates/<int:pk>/export.md", phase5_views.export_debate_markdown, name="export_markdown"),
    path("debates/<int:pk>/judge/", judge_views.judge_debate, name="judge"),
    path("claims/<int:pk>/evidence/", judge_views.add_claim_evidence, name="add_evidence"),
    path("debates/<int:pk>/structured/start/", structured_views.start_structured, name="structured_start"),
    path("structured-runs/<int:pk>/cancel/", structured_views.cancel_structured, name="structured_cancel"),
    path("debates/new/", views.create_debate, name="create"),
    path("debates/<int:pk>/", views.debate_detail, name="detail"),
    path("debates/<int:pk>/cancel/", views.cancel, name="cancel"),
]
