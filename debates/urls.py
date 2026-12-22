from django.urls import path
from . import views
app_name = "debates"
urlpatterns = [path("debates/new/", views.create_debate, name="create"), path("debates/<int:pk>/", views.debate_detail, name="detail"), path("debates/<int:pk>/cancel/", views.cancel, name="cancel")]
