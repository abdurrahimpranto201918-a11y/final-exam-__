from django.urls import path

from . import views


urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('add-product/', views.add_product, name='add_product'),
    path('edit-product/<int:pk>/', views.edit_product, name='edit_product'),
    path('product/<int:pk>/', views.product_detail, name='product_detail'),
    path('movement/', views.stock_movement, name='stock_movement'),
    path('ledger/', views.movement_ledger, name='ledger'),
]
