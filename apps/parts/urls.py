from django.urls import path
from . import views

app_name = 'parts'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('parts/', views.part_list, name='list'),
    path('parts/<int:pk>/', views.part_detail, name='detail'),
    path('parts/create/', views.part_create, name='create'),
    path('parts/<int:pk>/edit/', views.part_edit, name='edit'),
    path('parts/<int:pk>/delete/', views.part_delete, name='delete'),
    # Categories
    path('categories/', views.category_list, name='category_list'),
    path('categories/create/', views.category_create, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_edit, name='category_edit'),
]
