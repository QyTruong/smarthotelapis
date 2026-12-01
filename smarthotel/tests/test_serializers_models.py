from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from ..models import Booking, BookingService, Room, Service, User
from ..serializers import (
    BookingCreateSerializer,
    CheckInOutSerializer,
    PaymentInitiateSerializer,
    ReceiptDetailSerializer,
    UserRegistrationSerializer,
)
from .test_base import BaseAPITestCase


class ModelTests(BaseAPITestCase):
    def test_string_representations(self):
        self.assertEqual(str(self.room_category), "Standard")
        self.assertEqual(str(self.room), "101")
        self.assertEqual(str(self.service_category), "Spa")
        self.assertEqual(str(self.service), "Massage")

    def test_booking_defaults_to_pending_and_active(self):
        booking = Booking.objects.create(user=self.customer)

        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertTrue(booking.active)

    def test_room_name_is_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Room.objects.create(
                    name=self.room.name,
                    price="100000.00",
                    room_category=self.room_category,
                )

    def test_user_email_is_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="another",
                    email=self.customer.email,
                    password="Str0ngPass!2024",
                )


class SerializerTests(BaseAPITestCase):
    def test_registration_serializer_rejects_duplicate_username(self):
        serializer = UserRegistrationSerializer(
            data={
                "username": self.customer.username,
                "email": "brand-new@example.com",
                "password": "Str0ngPass!2024",
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("username", serializer.errors)

    def test_booking_create_serializer_rejects_bad_dates(self):
        serializer = BookingCreateSerializer(
            data={
                "room_ids": [self.room.id],
                "start_date": "2030-01-05",
                "end_date": "2030-01-01",
            }
        )

        self.assertFalse(serializer.is_valid())

    def test_booking_create_serializer_rejects_overlap(self):
        self.make_booking(start=date(2030, 1, 1), end=date(2030, 1, 5))
        serializer = BookingCreateSerializer(
            data={
                "room_ids": [self.room.id],
                "start_date": "2030-01-02",
                "end_date": "2030-01-03",
            }
        )

        self.assertFalse(serializer.is_valid())

    def test_check_in_out_serializer_validates_action(self):
        self.assertFalse(CheckInOutSerializer(data={"action": "nope"}).is_valid())
        self.assertTrue(CheckInOutSerializer(data={"action": "check_in"}).is_valid())

    def test_payment_initiate_serializer_validates_provider(self):
        self.assertFalse(PaymentInitiateSerializer(data={"provider": "paypal"}).is_valid())
        self.assertTrue(PaymentInitiateSerializer(data={"provider": "cash"}).is_valid())

    def test_receipt_detail_serializer_breaks_down_charges(self):
        booking = self.make_booking(user=self.customer)
        BookingService.objects.create(
            booking=booking,
            service=self.service,
            unit_price=self.service.price,
            quantity=2,
        )

        data = ReceiptDetailSerializer(booking.receipt).data

        self.assertEqual(data["customer_name"], self.customer.username)
        self.assertEqual(data["room_charges"][0]["nights"], 2)
        self.assertEqual(str(data["room_charges"][0]["price_per_night"]), "500000.00")
        self.assertEqual(str(data["room_charges"][0]["total"]), "1000000.00")
        self.assertEqual(data["service_charges"][0]["quantity"], 2)
        self.assertEqual(str(data["service_charges"][0]["total"]), "400000.00")
