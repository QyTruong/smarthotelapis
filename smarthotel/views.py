from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework import viewsets, generics, parsers, permissions, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.views import APIView


from . import serializers
from .models import RoomCategory, Room, BookingRoom, BookingService, User, Service, ServiceCategory, Booking, Receipt
from .paginators import ServicePagination, RoomPagination, BookingPagination
from .serializers import UserRegistrationSerializer, UserProfileSerializer, RoomCategorySerializer, RoomSerializer, ServiceCategorySerializer, \
    ServiceSerializer, RoomStatusUpdateSerializer,CustomTokenObtainPairSerializer, AddBookingServiceSerializer, CheckInOutSerializer, \
    BookingListDetailSerializer, BookingCreateSerializer, BookingStatusUpdateSerializer, PaymentInitiateSerializer
from .perms import IsReceptionistOrHousekeeper, IsManagerOrReceptionist, IsBookingOwnerOrStaff
from .payment_strategies import PaymentStrategyFactory
from .utils import send_receipt_email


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


# /api/room-categories/
class RoomCategoryViewSet(viewsets.ViewSet, generics.ListAPIView):
    queryset = RoomCategory.objects.all()
    serializer_class = RoomCategorySerializer


#/api/rooms/ (list and search) and /api/rooms/{id}/ (detail)
class PublicRoomViewSet(viewsets.ReadOnlyModelViewSet): 
    serializer_class = RoomSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = RoomPagination
    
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


# /api/rooms/{id}/status/ (Only staff)
class RoomStatusUpdateView(generics.UpdateAPIView): 
    queryset = Room.objects.all()
    serializer_class = RoomStatusUpdateSerializer
    permission_classes = [IsReceptionistOrHousekeeper]
    http_method_names= ['patch']
    

# /api/service-categories/
class ServiceCategoryViewSet(viewsets.ViewSet, generics.ListAPIView):
    queryset = ServiceCategory.objects.all()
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


# /api/bookings/
class BookingViewSet(viewsets.ModelViewSet):
    queryset = Booking.objects.all().order_by('-created_at')
    pagination_class = BookingPagination

    def get_permissions(self):
        if self.action in ['create', 'list', 'retrieve']:
            return [permissions.IsAuthenticated()]

        if self.action == 'services':
            return [IsBookingOwnerOrStaff()]
        
        return [IsManagerOrReceptionist()]

    def get_serializer_class(self):
        if self.action == 'create':
            return BookingCreateSerializer

        if self.action == 'services':
            return AddBookingServiceSerializer
        
        return BookingListDetailSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        
        if user.role == 'CUSTOMER':
            queryset = queryset.filter(user=user)
            
        status_param = self.request.query_params.get('status')
        
        if status_param:
            queryset = queryset.filter(status=status_param)
            
        return queryset

    # /api/bookings/{id}/services/
    @action(detail=True, methods=['post'], serializer_class=AddBookingServiceSerializer)
    def services(self, request, pk=None):
        booking = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        service_id = serializer.validated_data['service_id']
        quantity = serializer.validated_data['quantity']
        
        try:
            service = Service.objects.get(id=service_id)
        except Service.DoesNotExist:
            return Response({"message": "Service does not exist"}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            BookingService.objects.create(booking=booking, service=service, unit_price=service.price, quantity=quantity, use_time=serializer.validated_data.get('use_time'))
            
            receipt = booking.receipt
            receipt.total_amount += (service.price * quantity)
            receipt.save()

        return Response({"message": "Add service successfully"}, status=status.HTTP_201_CREATED)

    # /api/bookings/{id}/status/
    @action(detail=True, methods=['patch'], permission_classes=[IsManagerOrReceptionist])
    def status(self, request, pk=None):
        booking = self.get_object()
        serializer = BookingStatusUpdateSerializer(booking, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)



# /api/booking-rooms/{id}/check-in-out/
class BookingRoomCheckInOutView(generics.UpdateAPIView):
    queryset = BookingRoom.objects.all().order_by('-created_at')
    serializer_class = CheckInOutSerializer
    permission_classes = [IsManagerOrReceptionist]

    def update(self, request, *args, **kwargs):
        booking_room = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        action_type = serializer.validated_data['action']
        room = booking_room.room
        booking = booking_room.booking

        with transaction.atomic():
            if action_type == 'check_in':
                booking_room.check_in = timezone.now()
                room.status = Room.Status.OCCUPIED
                booking.status = Booking.Status.CHECKED_IN
            
            elif action_type == 'check_out':
                booking_room.check_out = timezone.now()
                room.status = Room.Status.CLEANING
                booking.status = Booking.Status.CHECKED_OUT

            booking_room.save()
            room.save()
            booking.save()

        return Response({"message": f"Perform {action_type} successfully"})


def _finalize_paid_receipt(receipt: Receipt, payment_method: str):
    """Hàm dùng chung: cập nhật trạng thái PAID và gửi email hóa đơn PDF (Idempotent)."""
    if receipt.payment_status == Receipt.PaymentStatus.PAID:
        return

    receipt.payment_status = Receipt.PaymentStatus.PAID
    receipt.payment_method = payment_method
    receipt.payment_date = timezone.now()
    receipt.save()

    try:
        send_receipt_email(receipt)
    except Exception as e:
        print(f"Lỗi gửi email hóa đơn #{receipt.id}: {str(e)}")



class ReceiptPayView(APIView):
    """
    POST /api/receipts/booking/{booking_id}/pay/
    Khởi tạo thanh toán thông qua Strategy Pattern.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, booking_id):
        try:
            receipt = Receipt.objects.select_related('booking__user').get(booking_id=booking_id)
        except Receipt.DoesNotExist:
            return Response({"detail": "Hóa đơn không tồn tại."}, status=status.HTTP_404_NOT_FOUND)

        # Kiểm tra quyền sở hữu hoặc nhân viên kế toán/quản lý
        if request.user.role not in ['ACCOUNTANT', 'MANAGER', 'RECEPTIONIST'] and receipt.booking.user != request.user:
            return Response({"detail": "Bạn không có quyền thanh toán hóa đơn này."}, status=status.HTTP_403_FORBIDDEN)

        if receipt.payment_status == Receipt.PaymentStatus.PAID:
            return Response({"detail": "Hóa đơn này đã được thanh toán."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        provider = serializer.validated_data['provider']
        strategy = PaymentStrategyFactory.get_strategy(provider)
        result = strategy.create_payment(receipt, request)

        # Nếu là thanh toán tại chỗ (Cash) -> chốt hóa đơn và gửi mail ngay
        if result["status"] == "completed":
            _finalize_paid_receipt(receipt, result["payment_method"])
            return Response({"detail": result["message"]}, status=status.HTTP_200_OK)

        # Nếu là thanh toán Online (Stripe / VNPay) -> trả về payment_url cho Frontend redirect
        return Response({
            "detail": result["message"],
            "payment_url": result["payment_url"]
        }, status=status.HTTP_200_OK)


@method_decorator(csrf_exempt, name='dispatch')
class PaymentWebhookView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    parser_classes = []

    def post(self, request, provider):
        print("========== WEBHOOK RECEIVED ==========")
        print("Provider:", provider)
        print("Path:", request.path)

        try:
            return self._handle_callback(request, provider)

        except Exception:
            import traceback
            traceback.print_exc()

            return Response(
                {"detail": "Webhook processing failed"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _handle_callback(self, request, provider):
        strategy = PaymentStrategyFactory.get_strategy(provider)

        verification = strategy.verify_callback(request)

        if not verification["is_valid"]:
            return Response(
                verification["raw_response"],
                status=status.HTTP_400_BAD_REQUEST
            )

        print("Webhook verified successfully!")

        receipt_id = verification.get("receipt_id")

        if receipt_id:
            try:
                receipt = Receipt.objects.get(id=receipt_id)
                _finalize_paid_receipt(
                    receipt,
                    verification["payment_method"]
                )
            except Receipt.DoesNotExist:
                pass

        return Response(
            verification["raw_response"],
            status=status.HTTP_200_OK
        )
