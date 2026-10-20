from django.urls import path, re_path, include
from . import views
from rest_framework.routers import DefaultRouter

r = DefaultRouter()
r.register('users', views.UserView, basename='users')
r.register('rooms', views.RoomView, basename='rooms')
r.register('services', views.ServiceView, basename='services')
r.register('room-categories', views.RoomCategoryView, basename='room-categories')
r.register('service-categories', views.ServiceCategoryView, basename='service-categories')

urlpatterns = [
    path('', include(r.urls)),
]