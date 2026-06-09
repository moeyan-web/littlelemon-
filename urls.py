from django.urls import path
from . import views

urlpatterns = [
    path('categories/', views.CategoriesView.as_view(), name='categories'),
    path('menu-items/', views.MenuItemsView.as_view(), name='menu-items'),
    path('menu-items/<int:pk>/', views.SingleMenuItemView.as_view(), name='single-menu-item'),
    path('groups/manager/users/', views.managers, name='managers'),
    path('groups/manager/users/<int:userId>/', views.remove_manager, name='remove-manager'),
    path('groups/delivery-crew/users/', views.delivery_crew, name='delivery-crew'),
    path('groups/delivery-crew/users/<int:userId>/', views.remove_delivery_crew, name='remove-delivery-crew'),
    path('cart/menu-items/', views.cart, name='cart'),
    path('orders/', views.orders, name='orders'),
    path('orders/<int:orderId>/', views.single_order, name='single-order'),
]
