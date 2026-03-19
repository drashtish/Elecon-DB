from django.urls import path
from . import views

app_name = 'machines'

urlpatterns = [
    path('', views.machine_list, name='list'),
    path('<int:pk>/', views.machine_detail, name='detail'),
    path('create/', views.machine_create, name='create'),
    path('<int:pk>/edit/', views.machine_edit, name='edit'),
    path('<int:pk>/delete/', views.machine_delete, name='delete'),
]
