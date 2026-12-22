from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from security.views import admin_login

admin.site.site_header = "Garnell administration"
admin.site.site_title = "Garnell admin"

urlpatterns = [
    path("admin/login/", admin_login),
    path("admin/", admin.site.urls),
    # The menu used to live under /posts/.
    path("posts/", RedirectView.as_view(pattern_name="menu:list", permanent=True)),
    path("posts/<slug:slug>", RedirectView.as_view(pattern_name="menu:detail", permanent=True)),
]

# English has no prefix; other languages live under /ar/, /fr/ and /es/.
urlpatterns += i18n_patterns(
    path("", include("core.urls")),
    path("menu/", include("menu.urls")),
    path("order/", include("orders.urls")),
    path("book_table/", include("book_table.urls")),
    path("users/", include("users.urls")),
    path("users/security/", include("security.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("assistant/", include("assistant.urls")),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
