from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path

from fund_api.views import index_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("fund_api.urls")),
    path("", index_view, name="home"),
]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
