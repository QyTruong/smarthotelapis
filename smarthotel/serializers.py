from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Room, RoomCategory, Service, User, BookingRoom, ServiceCategory, BookingService, Booking, \
    Receipt


class ImageSerializer(serializers.ModelSerializer):
    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.image:
            data['image'] = instance.image.url

        return data


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        
        data.update({
            'username': self.user.username,
            'email': self.user.email,
            'role': self.user.role,
            'avatar': self.user.avatar.url if self.user.avatar else None,
        })
        return data


class UserRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'phone_number', 'avatar']
        extra_kwargs = {
            'password': {
                'write_only': True
            }
        }

    def validate_password(self, data):
        validate_password(data)

        return data

    def validate_username(self, data):
        queryset = User.objects.filter(username__iexact=data)

        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)

        if data and queryset.exists():
            raise serializers.ValidationError('This username is already in use.')

        return data

    def validate_email(self, data):
        queryset = User.objects.filter(email__iexact=data)

        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)

        if data and queryset.exists():
            raise serializers.ValidationError('This email is already in use')

        return data

    def create(self, validated_data):
        user = User(**validated_data)
        user.set_password(user.password)
        user.save()
 
        return user

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['avatar'] = instance.avatar.url if instance.avatar else ''

        return data


class BookingHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ['id', 'status', 'created_at']


class UserProfileSerializer(serializers.ModelSerializer):
    bookings = BookingHistorySerializer(many=True, read_only=True)
    password = serializers.CharField(write_only=True, required=False, min_length=6)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'phone_number', 'avatar', 'role', 'password', 'bookings']
        # Fields user can not modify
        read_only_fields = ['id', 'role', 'username']

    def update(self, instance, validated_data):
        # Hash after user change password
        if 'password' in validated_data:
            password = validated_data.pop('password')
            instance.set_password(password)
        return super().update(instance, validated_data)


class RoomCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomCategory
        fields = '__all__'


class RoomSerializer(ImageSerializer):
    # Use for GET
    room_category = RoomCategorySerializer(read_only=True)
    
    # Use for POST/PUT
    room_category_id = serializers.PrimaryKeyRelatedField(queryset=RoomCategory.objects.all(), source='room_category', write_only=True)

    class Meta:
        model = Room
        ordering = ['name'] 
        fields = ['id', 'name', 'capacity','description', 'price', 'image', 'room_category', 'room_category_id', 'status', 'active']

class RoomStatusUpdateSerializer(serializers.ModelSerializer):
    # Use only for update room's status
    class Meta:
        model = Room
        fields = ['status']


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCategory
        fields = '__all__'

class ServiceSerializer(ImageSerializer):
    service_category = ServiceCategorySerializer(read_only=True)

    class Meta:
        model = Service
        ordering = ['name']
        fields = ['id', 'name', 'description', 'price', 'image', 'service_category']


class BookingServiceSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source='service.name', read_only=True)
    class Meta:
        model = BookingService
        fields = ['id', 'service', 'service_name', 'unit_price', 'quantity', 'use_time']

class BookingRoomSerializer(serializers.ModelSerializer):
    room_name = serializers.CharField(source='room.name', read_only=True)
    class Meta:
        model = BookingRoom
        fields = ['id', 'room', 'room_name', 'price_per_night', 'start_date', 'end_date', 'check_in', 'check_out']


class BookingCreateSerializer(serializers.ModelSerializer):
    room_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True)
    start_date = serializers.DateField(write_only=True)
    end_date = serializers.DateField(write_only=True)

    class Meta:
        model = Booking
        fields = ['id', 'room_ids', 'start_date', 'end_date', 'special_requests']

    def validate(self, data):
        if data['start_date'] >= data['end_date']:
            raise serializers.ValidationError("Boooking date muse be after checking-out")
        
        overlapping_bookings = BookingRoom.objects.filter(
            room_id__in=data['room_ids'],
            start_date__lt=data['end_date'],
            end_date__gt=data['start_date']
        ).exclude(booking__status='CANCELED')

        if overlapping_bookings.exists():
            raise serializers.ValidationError("Sorry, bookings you chose is overlapping date")
        
        return data

    def create(self, validated_data):
        room_ids = validated_data.pop('room_ids')
        start_date = validated_data.pop('start_date')
        end_date = validated_data.pop('end_date')
        user = self.context['request'].user
        nights = (end_date - start_date).days

        with transaction.atomic():
            booking = Booking.objects.create(user=user, status=Booking.Status.PENDING, special_requests=validated_data.get('special_requests', ''))
            
            rooms = Room.objects.filter(id__in=room_ids)
            total_room_price = 0
            booking_rooms = []
            
            for room in rooms:
                booking_rooms.append(
                    BookingRoom(booking=booking,room=room, price_per_night=room.price,start_date=start_date, end_date=end_date)
                )

                total_room_price += room.price * nights
            
            BookingRoom.objects.bulk_create(booking_rooms)

            Receipt.objects.create(booking=booking, total_amount=total_room_price)

        return booking


class BookingListDetailSerializer(serializers.ModelSerializer):
    booking_rooms = BookingRoomSerializer(many=True, read_only=True)
    booking_services = BookingServiceSerializer(many=True, read_only=True)
    total_amount = serializers.DecimalField(source='receipt.total_amount', max_digits=12, decimal_places=2, read_only=True)
    receipt_status = serializers.CharField(source='receipt.payment_status', read_only=True)


    class Meta:
        model = Booking
        fields = ['id', 'user', 'status', 'receipt_status', 'special_requests', 'total_amount', 'booking_rooms', 'booking_services', 'created_at']


class AddBookingServiceSerializer(serializers.Serializer):
    service_id = serializers.IntegerField()
    quantity = serializers.IntegerField(default=1)
    use_time = serializers.DateTimeField(required=False)


class BookingStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ['status']


class CheckInOutSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['check_in', 'check_out'])
    


class ReceiptDetailSerializer(serializers.ModelSerializer):
    room_charges = serializers.SerializerMethodField()
    service_charges = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source='booking.user.username', read_only=True)

    class Meta:
        model = Receipt
        fields = [
            'id', 'booking', 'customer_name', 'total_amount', 
            'payment_status', 'payment_method', 'payment_date', 
            'room_charges', 'service_charges', 'created_at'
        ]

    def get_room_charges(self, obj):
        rooms = obj.booking.booking_rooms.all()
        return [
            {
                "room_name": br.room.name,
                "nights": (br.end_date - br.start_date).days,
                "price_per_night": br.price_per_night,
                "total": (br.end_date - br.start_date).days * br.price_per_night
            } for br in rooms
        ]

    def get_service_charges(self, obj):
        services = obj.booking.booking_services.all()
        return [
            {
                "service_name": bs.service.name,
                "quantity": bs.quantity,
                "unit_price": bs.unit_price,
                "total": bs.quantity * bs.unit_price
            } for bs in services
        ]


class PaymentInitiateSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(
        choices=['stripe', 'cash'],
        help_text="Chọn cổng thanh toán: stripe hoặc cash"
    )





