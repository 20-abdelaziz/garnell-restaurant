from django.utils.http import url_has_allowed_host_and_scheme


def wants_json(request):
    return "application/json" in request.headers.get("Accept", "")


def safe_next(request, default):
    """The posted ``next`` URL, but only if it stays on this site."""
    url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return url
    return default
