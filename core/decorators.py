from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def staff_only(view):
    """Anonymous visitors go to login; logged-in customers get a 403.

    Django's staff_member_required would bounce customers between the login
    page and this view, because our login page forwards people already logged in.
    """

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper
