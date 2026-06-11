from django.contrib import admin
from django.urls import include, path
from fund_api.views import index_view, login_view, register_view

# --- URL PATTERNS ---

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/", include("fund_api.urls")),
    path("api/login/", login_view, name="login"),
    path("api/register/", register_view, name="register"),
    path("", index_view, name="home"),
]