from datetime import date
from decimal import Decimal

from django.urls import reverse
from rest_framework import status

from ..models import Booking, BookingRoom, BookingService, Receipt, Room
from .test_base import BaseAPITestCase


class BookingCreateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("bookings-list")
        self.payload = {
            "room_ids": [self.room.id],
            "start_date": "2030-01-01",
            "end_date": "2030-01-03",
            "special_requests": "High floor",
        }

    def test_create_requires_authentication(self):
        res = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_booking_creates_room_lines_and_receipt(self):
        self.authenticate(self.customer)
        res = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        booking = Booking.objects.get(id=res.data["id"])
        self.assertEqual(booking.user, self.customer)
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.special_requests, "High floor")

        booking_room = booking.booking_rooms.get()
        self.assertEqual(booking_room.room, self.room)
        self.assertEqual(booking_room.price_per_night, self.room.price)
        self.assertEqual(booking_room.start_date, date(2030, 1, 1))
        self.assertEqual(booking_room.end_date, date(2030, 1, 3))

        self.assertEqual(booking.receipt.total_amount, self.room.price * 2)

    def test_create_booking_snapshots_price_at_creation_time(self):
        self.authenticate(self.customer)
        self.client.post(self.url, self.payload, format="json")

        self.room.price = "999999.00"
        self.room.save()

        booking_room = BookingRoom.objects.get()
        self.assertEqual(str(booking_room.price_per_night), "500000.00")

    def test_create_booking_with_multiple_rooms_sums_receipt(self):
        second_room = Room.objects.create(
            name="102",
            price=Decimal("300000.00"),
            room_category=self.room_category,
        )
        payload = {**self.payload, "room_ids": [self.room.id, second_room.id]}

        self.authenticate(self.customer)
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        receipt = Receipt.objects.get(booking_id=res.data["id"])
        self.assertEqual(receipt.total_amount, (self.room.price + second_room.price) * 2)

    def test_create_booking_with_equal_dates_is_rejected(self):
        payload = {**self.payload, "start_date": "2030-01-01", "end_date": "2030-01-01"}

        self.authenticate(self.customer)
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Booking.objects.count(), 0)

    def test_create_booking_with_end_before_start_is_rejected(self):
        payload = {**self.payload, "start_date": "2030-01-05", "end_date": "2030-01-01"}

        self.authenticate(self.customer)
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_booking_overlapping_an_existing_booking_is_rejected(self):
        self.make_booking(start=date(2030, 1, 1), end=date(2030, 1, 5))

        self.authenticate(self.customer)
        res = self.client.post(
            self.url,
            {**self.payload, "start_date": "2030-01-02", "end_date": "2030-01-04"},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_booking_overlapping_a_canceled_booking_is_allowed(self):
        self.make_booking(
            status=Booking.Status.CANCELED,
            start=date(2030, 1, 1),
            end=date(2030, 1, 5),
        )

        self.authenticate(self.customer)
        res = self.client.post(
            self.url,
            {**self.payload, "start_date": "2030-01-02", "end_date": "2030-01-04"},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)


class BookingQueryTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("bookings-list")
        self.own_booking = self.make_booking(user=self.customer)
        self.other_booking = self.make_booking(user=self.other_customer)

    def test_customer_only_sees_own_bookings(self):
        self.authenticate(self.customer)
        res = self.client.get(self.url)

        ids = [item["id"] for item in res.data["results"]]
        self.assertEqual(ids, [self.own_booking.id])

    def test_staff_sees_all_bookings(self):
        self.authenticate(self.manager)
        res = self.client.get(self.url)

        ids = [item["id"] for item in res.data["results"]]
        self.assertIn(self.own_booking.id, ids)
        self.assertIn(self.other_booking.id, ids)

    def test_list_filter_by_status(self):
        self.make_booking(user=self.customer, status=Booking.Status.CONFIRMED)

        self.authenticate(self.customer)
        res = self.client.get(self.url, {"status": Booking.Status.CONFIRMED})

        ids = [item["id"] for item in res.data["results"]]
        self.assertEqual(len(ids), 1)
        self.assertNotEqual(ids[0], self.own_booking.id)

    def test_detail_contains_receipt_and_nested_lines(self):
        BookingService.objects.create(
            booking=self.own_booking,
            service=self.service,
            unit_price=self.service.price,
            quantity=2,
        )

        self.authenticate(self.customer)
        res = self.client.get(reverse("bookings-detail", args=[self.own_booking.id]))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_amount"], "1000000.00")
        self.assertEqual(res.data["receipt_status"], Receipt.PaymentStatus.UNPAID)
        self.assertEqual(len(res.data["booking_rooms"]), 1)
        self.assertEqual(len(res.data["booking_services"]), 1)

    def test_customer_cannot_retrieve_other_customer_booking(self):
        self.authenticate(self.customer)
        res = self.client.get(reverse("bookings-detail", args=[self.other_booking.id]))

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


class AddBookingServiceTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.booking = self.make_booking(user=self.customer)
        self.url = reverse("bookings-services", args=[self.booking.id])

    def test_owner_can_add_service_and_receipt_total_is_updated(self):
        self.authenticate(self.customer)
        res = self.client.post(
            self.url,
            {"service_id": self.service.id, "quantity": 2},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        booking_service = BookingService.objects.get(booking=self.booking)
        self.assertEqual(booking_service.unit_price, self.service.price)
        self.assertEqual(booking_service.quantity, 2)
        self.booking.receipt.refresh_from_db()
        self.assertEqual(
            self.booking.receipt.total_amount,
            self.room.price * 2 + self.service.price * 2,
        )

    def test_quantity_defaults_to_one(self):
        self.authenticate(self.customer)
        self.client.post(
            self.url, {"service_id": self.service.id}, format="json"
        )

        self.assertEqual(BookingService.objects.get().quantity, 1)

    def test_owner_cannot_add_service_when_booking_is_not_pending(self):
        self.booking.status = Booking.Status.CONFIRMED
        self.booking.save()

        self.authenticate(self.customer)
        res = self.client.post(
            self.url,
            {"service_id": self.service.id, "quantity": 1},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_other_customer_cannot_add_service(self):
        self.authenticate(self.other_customer)
        res = self.client.post(
            self.url,
            {"service_id": self.service.id, "quantity": 1},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_staff_can_add_service_to_any_status(self):
        self.booking.status = Booking.Status.CHECKED_OUT
        self.booking.save()

        self.authenticate(self.manager)
        res = self.client.post(
            self.url,
            {"service_id": self.service.id, "quantity": 1},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_nonexistent_service_returns_404(self):
        self.authenticate(self.customer)
        res = self.client.post(
            self.url, {"service_id": 999999, "quantity": 1}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_add_service_requires_authentication(self):
        res = self.client.post(
            self.url,
            {"service_id": self.service.id, "quantity": 1},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class BookingStatusUpdateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.booking = self.make_booking(user=self.customer)
        self.url = reverse("bookings-status", args=[self.booking.id])

    def test_manager_can_update_status(self):
        self.authenticate(self.manager)
        res = self.client.patch(
            self.url, {"status": Booking.Status.CONFIRMED}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)

    def test_receptionist_can_update_status(self):
        self.authenticate(self.receptionist)
        res = self.client.patch(
            self.url, {"status": Booking.Status.CONFIRMED}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_customer_cannot_update_status(self):
        self.authenticate(self.customer)
        res = self.client.patch(
            self.url, {"status": Booking.Status.CONFIRMED}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_status_is_rejected(self):
        self.authenticate(self.manager)
        res = self.client.patch(self.url, {"status": "NOPE"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_booking_returns_404(self):
        self.authenticate(self.manager)
        url = reverse("bookings-status", args=[999999])
        res = self.client.patch(
            url, {"status": Booking.Status.CONFIRMED}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


class CheckInOutTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.booking = self.make_booking(user=self.customer)
        self.booking_room = self.booking.booking_rooms.get()
        self.url = reverse(
            "booking-room-checkin-out", args=[self.booking_room.id]
        )

    def test_check_in_updates_booking_room_and_booking(self):
        self.authenticate(self.receptionist)
        res = self.client.patch(self.url, {"action": "check_in"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.booking_room.refresh_from_db()
        self.booking.refresh_from_db()
        self.room.refresh_from_db()
        self.assertIsNotNone(self.booking_room.check_in)
        self.assertEqual(self.booking.status, Booking.Status.CHECKED_IN)
        self.assertEqual(self.room.status, Room.Status.OCCUPIED)

    def test_check_out_updates_booking_room_and_booking(self):
        self.authenticate(self.manager)
        res = self.client.patch(self.url, {"action": "check_out"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.booking_room.refresh_from_db()
        self.booking.refresh_from_db()
        self.room.refresh_from_db()
        self.assertIsNotNone(self.booking_room.check_out)
        self.assertEqual(self.booking.status, Booking.Status.CHECKED_OUT)
        self.assertEqual(self.room.status, Room.Status.CLEANING)

    def test_customer_cannot_check_in(self):
        self.authenticate(self.customer)
        res = self.client.patch(self.url, {"action": "check_in"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_cannot_check_in(self):
        res = self.client.patch(self.url, {"action": "check_in"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_action_is_rejected(self):
        self.authenticate(self.receptionist)
        res = self.client.patch(self.url, {"action": "teleport"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_booking_room_returns_404(self):
        self.authenticate(self.receptionist)
        url = reverse("booking-room-checkin-out", args=[999999])
        res = self.client.patch(url, {"action": "check_in"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
