from rest_framework import viewsets, generics, parsers, permissions, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.views import APIView


from . import serializers
from .models import RoomCategory, Room, BookingRoom, User, Service, Booking, Receipt
from .paginators import ServicePagination, RoomPagination
from .serializers import UserRegistrationSerializer, UserProfileSerializer, RoomCategorySerializer, RoomSerializer, ServiceCategorySerializer, \
    ServiceSerializer, RoomStatusUpdateSerializer,CustomTokenObtainPairSerializer, AddBookingServiceSerializer, CheckInOutSerializer, \
    BookingListDetailSerializer, BookingCreateSerializer
from .perms import IsReceptionistOrHousekeeper, IsManagerOrReceptionist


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


# /api/bookings/
class BookingViewSet(viewsets.ModelViewSet):
    queryset = Booking.objects.all().order_by('-created_at')

    def get_permissions(self):
        if self.action in ['create', 'list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        
        return [IsManagerOrReceptionist()]

    def get_serializer_class(self):
        if self.action == 'create':
            return BookingCreateSerializer
        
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
    queryset = BookingRoom.objects.all()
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

