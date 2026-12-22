from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("", include("opencode.urls")),
    path("", include("debates.urls")),
    path("", include("demos.urls")),
]
