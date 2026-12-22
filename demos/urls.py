from django.urls import path
from . import views

app_name = "demos"
urlpatterns = [path("demo/", views.demo_home, name="home")]
