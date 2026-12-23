from django.urls import path

from . import mcp_views, views

app_name = "opencode"
urlpatterns = [
    path("models/", views.model_manager, name="models"),
    path("models/refresh/", views.refresh_model_list, name="refresh"),
    path("models/test/", views.test_model, name="test"),
    path("mcp/", mcp_views.mcp_settings, name="mcp"),
]
