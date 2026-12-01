from django.urls import path, re_path, include
from . import views
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

r = DefaultRouter()
r.register('rooms', views.PublicRoomViewSet, basename='rooms')
r.register('services', views.PublicServiceViewSet, basename='services')
r.register('room-categories', views.RoomCategoryViewSet, basename='room-categories')
r.register('service-categories', views.ServiceCategoryViewSet, basename='service-categories')
r.register('bookings', views.BookingViewSet, basename='bookings')

urlpatterns = [
    path('', include(r.urls)),

    path('rooms/<int:pk>/status/', views.RoomStatusUpdateView.as_view(), name='room-status-update'),

    path('auth/login/', views.CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('register/', views.UserRegistrationView.as_view(), name='register'),

    path('users/me/', views.UserProfileView.as_view(), name='user_profile'),

    path('auth/logout/', views.LogoutView.as_view(), name='auth_logout'),

    path('booking-rooms/<int:pk>/check-in-out', views.BookingRoomCheckInOutView.as_view(), name='booking-room-checkin-out'),

    path('receipts/booking/<int:booking_id>/pay/', views.ReceiptPayView.as_view(), name='receipt-pay'),
    
    # Dynamic route xử lý webhook/IPN cho mọi cổng thanh toán (stripe, vnpay)
    path('receipts/webhooks/<str:provider>/', views.PaymentWebhookView.as_view(), name='payment-webhook'),
]


