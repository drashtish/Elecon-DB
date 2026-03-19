from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from . import views

# ── Health Check Endpoint ────────────────────────────────────────────────
def health_check(request):
    """Lightweight health check for load balancers and orchestration."""
    from django.db import connection
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return JsonResponse({'status': 'healthy', 'database': 'ok'})
    except Exception:
        return JsonResponse({'status': 'unhealthy', 'database': 'error'}, status=503)


urlpatterns = [
    path('elecon-admin/', admin.site.urls),  # Non-default admin path
    path('healthz/', health_check, name='health_check'),
    path('search/', views.global_search, name='global_search'),
    path('', include('apps.parts.urls')),
    path('accounts/', include('apps.accounts.urls')),
    path('suppliers/', include('apps.suppliers.urls')),
    path('machines/', include('apps.machines.urls')),
    path('reports/', include('apps.reports.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = 'Elecon Hydraulic Data Management'
admin.site.site_title = 'Elecon Admin'
admin.site.index_title = 'Administration'

# ── Custom Error Handlers ────────────────────────────────────────────────
handler400 = 'elecon.views.bad_request'
handler403 = 'elecon.views.permission_denied'
handler404 = 'elecon.views.page_not_found'
handler500 = 'elecon.views.server_error'
