from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.report_dashboard, name='dashboard'),
    path('export/parts/', views.export_parts_csv, name='export_parts'),
    path('export/parts/pdf/', views.export_parts_pdf, name='export_parts_pdf'),
    path('export/parts/xlsx/', views.export_parts_xlsx, name='export_parts_xlsx'),
]
