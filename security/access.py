from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def check_owner(request, record):
    """Guard a page reached by a secret link.

    A guest's order or booking opens for whoever holds the link. One that belongs to an
    account also needs that account (or staff). Returns a login redirect, or None if fine.
    """
    if record.user_id is None or record.user_id == request.user.pk or request.user.is_staff:
        return None
    if not request.user.is_authenticated:
        return redirect_to_login(record.get_absolute_url())
    raise PermissionDenied
