"""Select the portal before Django's session and CSRF middleware runs.

Use independent cookie names and a server-side realm marker. Never mutate settings
per request (that would race between concurrent requests).
"""
from django.conf import settings
from django.contrib.sessions.middleware import SessionMiddleware

PREFIX = "/api/v1/platform/"
ADMIN_SESSION = "warimara_platform_session"
ADMIN_CSRF = "warimara_platform_csrf"

class PortalCookies:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.platform_portal = request.path_info.startswith(PREFIX)
        names = {settings.SESSION_COOKIE_NAME: ADMIN_SESSION, settings.CSRF_COOKIE_NAME: ADMIN_CSRF}
        if request.platform_portal:
            # Ignore customer cookies entirely for the platform API.
            for canonical, separate in names.items():
                request.COOKIES.pop(canonical, None)
                if separate in request.COOKIES:
                    request.COOKIES[canonical] = request.COOKIES[separate]
        response = self.get_response(request)
        if request.platform_portal:
            # Preserve expiry, SameSite, Secure, HttpOnly and deletion semantics.
            for canonical, separate in names.items():
                if canonical in response.cookies:
                    original = response.cookies.pop(canonical)
                    response.cookies[separate] = original.value
                    for key, value in original.items():
                        response.cookies[separate][key] = value
                    response.cookies[separate]["path"] = PREFIX
        return response

class PortalSessionMiddleware(SessionMiddleware):
    def process_request(self, request):
        super().process_request(request)
        # A copied session identifier must not authenticate on the other portal.
        if request.session.session_key:
            realm = request.session.get("portal_realm")
            if (request.platform_portal and realm != "platform") or (not request.platform_portal and realm == "platform"):
                # Never flush another portal's underlying session.
                request.session = self.SessionStore()
