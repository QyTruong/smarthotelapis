from rest_framework import viewsets, generics, parsers, permissions, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.views import APIView


from . import serializers
from .models import RoomCategory, Room, BookingRoom, User, Service, Booking, Receipt
from .paginators import ServicePagination, RoomPagination
from .serializers import UserRegistrationSerializer, UserProfileSerializer, RoomCategorySerializer, RoomSerializer, ServiceCategorySerializer, \
    ServiceSerializer, RoomStatusUpdateSerializer,CustomTokenObtainPairSerializer
from .perms import IsReceptionistOrHousekeeper


# /api/auth/login/
class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


# /api/register/
class UserRegistrationView(generics.CreateAPIView):
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

# /api/users/me/ 
class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

# /api/auth/logout/
class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            
            if not refresh_token:
                return Response({"message": "Refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)

            # Push refresh_token to blacklist
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response({"message": "Logout successfully."}, status=status.HTTP_205_RESET_CONTENT)
        except Exception as e:
            return Response({"message": "Invalid token "}, status=status.HTTP_400_BAD_REQUEST)


class RoomCategoryViewSet(viewsets.ViewSet, generics.ListAPIView):
    queryset = RoomCategory.objects.all()
    serializer_class = RoomCategorySerializer

class PublicRoomViewSet(viewsets.ReadOnlyModelViewSet):
    # /api/rooms/ (list and search)
    # /api/rooms/{id}/ (detail)
    serializer_class = RoomSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        queryset = Room.objects.filter(active=True)
         
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        capacity = self.request.query_params.get('capacity')
        category_id = self.request.query_params.get('category_id')
        min_price = self.request.query_params.get('min_price')
        max_price = self.request.query_params.get('max_price')

        if capacity:
            queryset = queryset.filter(capacity__gte=capacity)
                
        if min_price:
            queryset = queryset.filter(price__gte=min_price)

        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        
        if category_id:
            queryset = queryset.filter(room_category_id=category_id)

        if start_date and end_date:
            overlapping_rooms = BookingRoom.objects.filter(
                ~Q(booking__status='CANCELED'),
                start_date__lt=end_date,
                end_date__gt=start_date
            ).values_list('room_id', flat=True)
            
            queryset = queryset.exclude(id__in=overlapping_rooms)

        return queryset


class RoomStatusUpdateView(generics.UpdateAPIView):
    # /api/rooms/{id}/status/ (Only staff)
    queryset = Room.objects.all()
    serializer_class = RoomStatusUpdateSerializer
    permission_classes = [IsReceptionistOrHousekeeper]
    http_method_names= ['patch']
    

# /api/service-categories/
class ServiceCategoryViewSet(viewsets.ViewSet, generics.ListAPIView):
    queryset = Service.objects.all()
    serializer_class = ServiceCategorySerializer


# /api/services/
class PublicServiceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Service.objects.filter(active=True)
    serializer_class = ServiceSerializer
    pagination_class = ServicePagination

    def get_queryset(self):
        queryset = self.queryset

        kw = self.request.query_params.get('kw')

        min_price = self.request.query_params.get('min_price')
        max_price = self.request.query_params.get('max_price')

        if kw:
            queryset = queryset.filter(name__icontains=kw)

        if min_price:
            queryset = queryset.filter(price__gte=min_price)

        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        return queryset



# class BookingView(viewsets.ViewSet, generics.CreateAPIView):
#     queryset = Booking.objects.all()
#     serializer_class = BookingSerializer
#     permission_classes = [permissions.IsAuthenticated]
#
#     @action(methods=['get'], url_path='my-bookings', detail=False)
#     def get_bookings(self, request):
#         queryset = Booking.objects.filter(user=self.request.user)
#         return Response({
#             'count': queryset.count(),
#             'bookings': BookingSerializer(queryset, many=True).data
#         })
#
#
#     @action(methods=['delete'], url_path='cancel', detail=True)
#     def cancel(self, request, pk):
#         booking = Booking.objects.filter(user=request.user, pk=pk).first()
#
#         if not booking:
#             return Response({'error': 'Đăng ký không tồn tại'}, status=status.HTTP_404_NOT_FOUND)
#
#         if booking.status == Booking.Status.CANCELED:
#             return Response({'error': 'Đăng ký đã được hủy trước đó'}, status=status.HTTP_400_BAD_REQUEST)
#
#         if booking.status == Booking.Status.CONFIRMED:
#             return Response({'error': 'Không thể hủy đăng ký đã được thanh toán'}, status=status.HTTP_400_BAD_REQUEST)
#
#
#         booking.status = Booking.Status.CANCELED
#         booking.save()
#
#         return Response({'message': 'Hủy đăng ký thành công'}, status=status.HTTP_204_NO_CONTENT)
#
#
#     @action(methods=['post'], detail=True, url_path='pay')
#     def pay(self, request, pk):
#         booking = Booking.objects.filter(user=request.user, pk=pk).first()
#
#         if not booking:
#             return Response({'error': 'Đăng ký không tồn tại'}, status=status.HTTP_404_NOT_FOUND)
#
#         if booking.status == Booking.Status.CONFIRMED:
#             return Response({'error': 'Đăng ký này đã được thanh toán, không thể thanh toán nữa'}, status=status.HTTP_400_BAD_REQUEST)
#
#         if booking.status == Booking.Status.CANCELED:
#             return Response({'error': 'Đăng ký này đã bị hủy, không thể thanh toán'}, status=status.HTTP_400_BAD_REQUEST)
#
#
#         receipt = booking.receipt
#         payment_method = request.data.get('payment_method')
#
#         receipt.payment_method = payment_method
#         receipt.payment_status = Receipt.PaymentStatus.PAID
#         receipt.payment_date = timezone.now()
#         receipt.save()
#
#         booking.status = Booking.Status.CONFIRMED
#         booking.save()
#
#         return Response({
#             'message': 'Thanh toán thành công',
#             'total_amount': receipt.total_amount,
#             'payment_amount': receipt.payment_method
#         }, status=status.HTTP_200_OK)


