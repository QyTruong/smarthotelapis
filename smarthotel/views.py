from rest_framework import viewsets, generics, parsers, permissions, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response

from . import serializers
from .models import RoomCategory, Room, BookingRoom, User, Service, Booking, Receipt
from .paginators import ServicePagination, RoomPagination
from .serializers import UserSerializer, RoomCategorySerializer, RoomSerializer, ServiceCategorySerializer, \
    ServiceSerializer


class UserView(mixins.CreateModelMixin, viewsets.GenericViewSet):
    serializer_class = serializers.UserSerializer
    parser_classes = [parsers.MultiPartParser]

    def get_permissions(self):
        if self.action == 'create':
            return [permissions.AllowAny()]

        return [permissions.IsAuthenticated()]

    @action(methods=['get', 'patch'], url_path='current-user', detail=False)
    def current_user(self, request):
        user = request.user
        if request.method.__eq__('PATCH'):
            serializer = serializers.SimpleUserSerializer(user, data=request.data)
            serializer.is_valid(raise_exception=True)
            user = serializer.save()

        return Response(serializers.UserSerializer(user).data, status=status.HTTP_200_OK)

class RoomCategoryView(viewsets.ViewSet, generics.ListAPIView):
    queryset = RoomCategory.objects.all()
    serializer_class = RoomCategorySerializer

class RoomView(viewsets.ViewSet, generics.ListAPIView):
    queryset = Room.objects.filter(active=True)
    serializer_class = RoomSerializer
    pagination_class = RoomPagination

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

class ServiceCategoryView(viewsets.ViewSet, generics.ListAPIView):
    queryset = Service.objects.filter(active=True)
    serializer_class = ServiceCategorySerializer


class ServiceView(viewsets.ViewSet, generics.ListAPIView):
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


