from datetime import date, timedelta
from decimal import Decimal

from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from ..models import (
    Booking,
    BookingRoom,
    Receipt,
    Room,
    RoomCategory,
    Service,
    ServiceCategory,
    User,
)


class BaseAPITestCase(APITestCase):
    def setUp(self):
        self.room_category = RoomCategory.objects.create(name="Standard")
        self.service_category = ServiceCategory.objects.create(name="Spa")
        self.room = Room.objects.create(
            name="101",
            price=Decimal("500000.00"),
            capacity=2,
            room_category=self.room_category,
        )
        self.service = Service.objects.create(
            name="Massage",
            price=Decimal("200000.00"),
            service_category=self.service_category,
        )

        self.customer = self.create_user("customer")
        self.other_customer = self.create_user("customer2")
        self.receptionist = self.create_user("receptionist", User.Role.RECEPTIONIST)
        self.housekeeper = self.create_user("housekeeper", User.Role.HOUSEKEEPER)
        self.manager = self.create_user("manager", User.Role.MANAGER)
        self.accountant = self.create_user("accountant", User.Role.ACCOUNTANT)

    @staticmethod
    def create_user(username, role=User.Role.CUSTOMER, password="Str0ngPass!2024", **extra):
        email = extra.pop("email", f"{username}@example.com")
        return User.objects.create_user(
            username=username,
            email=email,
            password=password,
            role=role,
            **extra,
        )

    def authenticate(self, user):
        access = RefreshToken.for_user(user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        return user

    def unauthenticate(self):
        self.client.credentials()

    def make_booking(
        self,
        user=None,
        status=Booking.Status.PENDING,
        room=None,
        start=None,
        end=None,
        create_receipt=True,
        **kwargs,
    ):
        user = user or self.customer
        room = room or self.room
        start = start or date.today()
        end = end or (start + timedelta(days=2))

        booking = Booking.objects.create(user=user, status=status, **kwargs)
        booking_room = BookingRoom.objects.create(
            booking=booking,
            room=room,
            price_per_night=room.price,
            start_date=start,
            end_date=end,
        )
        if create_receipt:
            nights = (end - start).days
            Receipt.objects.create(booking=booking, total_amount=room.price * nights)
        return booking

    def make_booking_room(self, **kwargs):
        booking = self.make_booking(**kwargs)
        return booking.booking_rooms.first()
