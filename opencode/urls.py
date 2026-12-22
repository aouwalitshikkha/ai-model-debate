from django.urls import path

from . import views

app_name = "opencode"
urlpatterns = [
    path("models/", views.model_manager, name="models"),
    path("models/refresh/", views.refresh_model_list, name="refresh"),
    path("models/test/", views.test_model, name="test"),
]
