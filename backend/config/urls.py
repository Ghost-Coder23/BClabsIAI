from django.contrib import admin
from django.urls import include, path
from core.auth_views import csrf_cookie, session_login, session_logout, session_me

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/csrf/", csrf_cookie, name="auth-csrf"),
    path("api/auth/login/", session_login, name="auth-login"),
    path("api/auth/logout/", session_logout, name="auth-logout"),
    path("api/auth/me/", session_me, name="auth-me"),
    path("api/", include("core.urls")),
]
