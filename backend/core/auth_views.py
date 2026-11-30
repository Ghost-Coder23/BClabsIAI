import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_protect
from django.views.decorators.http import require_GET, require_POST


def _session_user_payload(user):
    from .services.billing import client_portal_entitled
    memberships = user.client_memberships.filter(
        is_active=True, client__status="active"
    ).select_related("client")
    clients = [
        {"id": item.client_id, "name": item.client.name, "slug": item.client.slug,
         "role": item.role, "has_access": client_portal_entitled(item.client)}
        for item in memberships
    ]
    return {
        "username": user.get_username(),
        "is_staff": user.is_staff,
        "is_client": bool(clients),
        "client_accounts": clients,
    }


@require_GET
@ensure_csrf_cookie
def csrf_cookie(request):
    return JsonResponse({"detail": "CSRF cookie set"})


@require_POST
@csrf_protect
def session_login(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid request body."}, status=400)

    username = str(payload.get("username", "")).strip()
    password = payload.get("password", "")
    if not username or not isinstance(password, str) or not password:
        return JsonResponse({"detail": "Username and password are required."}, status=400)

    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_active:
        return JsonResponse({"detail": "Invalid credentials or insufficient access."}, status=401)
    if not user.is_staff and not user.client_memberships.filter(is_active=True, client__status="active").exists():
        return JsonResponse({"detail": "Invalid credentials or insufficient access."}, status=401)

    login(request, user)
    request.session.set_expiry(60 * 60 * 8)
    return JsonResponse({
        "authenticated": True,
        "user": _session_user_payload(user),
    })


@require_POST
@csrf_protect
def session_logout(request):
    logout(request)
    return JsonResponse({"authenticated": False})


@require_GET
def session_me(request):
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False}, status=401)
    if not request.user.is_staff and not request.user.client_memberships.filter(is_active=True, client__status="active").exists():
        return JsonResponse({"authenticated": False}, status=401)
    return JsonResponse({
        "authenticated": True,
        "user": _session_user_payload(request.user),
    })
