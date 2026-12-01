from datetime import date

from django.urls import reverse
from rest_framework import status

from ..models import Booking, Room, Service
from .test_base import BaseAPITestCase


class RoomListTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("rooms-list")

    def _room_ids(self, response):
        return [item["id"] for item in response.data["results"]]

    def test_list_only_returns_active_rooms(self):
        inactive = Room.objects.create(
            name="inactive",
            price="100000.00",
            room_category=self.room_category,
            active=False,
        )

        res = self.client.get(self.url)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = self._room_ids(res)
        self.assertIn(self.room.id, ids)
        self.assertNotIn(inactive.id, ids)

    def test_detail_of_inactive_room_returns_404(self):
        inactive = Room.objects.create(
            name="inactive",
            price="100000.00",
            room_category=self.room_category,
            active=False,
        )

        res = self.client.get(reverse("rooms-detail", args=[inactive.id]))

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_pagination_limits_page_size(self):
        for i in range(11):
            Room.objects.create(
                name=f"room-{i}",
                price="100000.00",
                room_category=self.room_category,
            )

        res = self.client.get(self.url)

        self.assertEqual(res.data["count"], 12)
        self.assertEqual(len(res.data["results"]), 10)

    def test_filter_by_capacity(self):
        Room.objects.create(
            name="big",
            capacity=6,
            price="100000.00",
            room_category=self.room_category,
        )

        res = self.client.get(self.url, {"capacity": 4})

        ids = self._room_ids(res)
        self.assertNotIn(self.room.id, ids)
        self.assertEqual(len(ids), 1)

    def test_filter_by_price_range(self):
        Room.objects.create(
            name="cheap",
            price="100000.00",
            room_category=self.room_category,
        )

        res = self.client.get(self.url, {"min_price": 200000, "max_price": 600000})

        ids = self._room_ids(res)
        self.assertEqual(ids, [self.room.id])

    def test_filter_by_category(self):
        other_category = self.room_category.__class__.objects.create(name="VIP")
        vip_room = Room.objects.create(
            name="vip",
            price="900000.00",
            room_category=other_category,
        )

        res = self.client.get(self.url, {"category_id": other_category.id})

        self.assertEqual(self._room_ids(res), [vip_room.id])

    def test_date_filter_excludes_overlapping_booking(self):
        self.make_booking(start=date(2030, 1, 1), end=date(2030, 1, 5))

        res = self.client.get(
            self.url, {"start_date": "2030-01-02", "end_date": "2030-01-03"}
        )

        self.assertNotIn(self.room.id, self._room_ids(res))

    def test_date_filter_ignores_canceled_booking(self):
        self.make_booking(
            status=Booking.Status.CANCELED,
            start=date(2030, 1, 1),
            end=date(2030, 1, 5),
        )

        res = self.client.get(
            self.url, {"start_date": "2030-01-02", "end_date": "2030-01-03"}
        )

        self.assertIn(self.room.id, self._room_ids(res))

    def test_date_filter_keeps_non_overlapping_booking(self):
        self.make_booking(start=date(2030, 1, 1), end=date(2030, 1, 5))

        res = self.client.get(
            self.url, {"start_date": "2030-02-01", "end_date": "2030-02-03"}
        )

        self.assertIn(self.room.id, self._room_ids(res))


class RoomCategoryTests(BaseAPITestCase):
    def test_list_categories(self):
        res = self.client.get(reverse("room-categories-list"))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(self.room_category.name, [item["name"] for item in res.data])


class RoomStatusUpdateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("room-status-update", args=[self.room.id])

    def test_receptionist_can_update_status(self):
        self.authenticate(self.receptionist)
        res = self.client.patch(
            self.url, {"status": Room.Status.MAINTENANCE}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.room.refresh_from_db()
        self.assertEqual(self.room.status, Room.Status.MAINTENANCE)

    def test_housekeeper_can_update_status(self):
        self.authenticate(self.housekeeper)
        res = self.client.patch(
            self.url, {"status": Room.Status.AVAILABLE}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_customer_cannot_update_status(self):
        self.authenticate(self.customer)
        res = self.client.patch(
            self.url, {"status": Room.Status.MAINTENANCE}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_accountant_cannot_update_status(self):
        self.authenticate(self.accountant)
        res = self.client.patch(
            self.url, {"status": Room.Status.MAINTENANCE}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_cannot_update_status(self):
        res = self.client.patch(
            self.url, {"status": Room.Status.MAINTENANCE}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_status_is_rejected(self):
        self.authenticate(self.receptionist)
        res = self.client.patch(self.url, {"status": "NOPE"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_method_is_not_allowed(self):
        self.authenticate(self.receptionist)
        res = self.client.get(self.url)

        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_unknown_room_returns_404(self):
        self.authenticate(self.receptionist)
        url = reverse("room-status-update", args=[999999])
        res = self.client.patch(url, {"status": Room.Status.MAINTENANCE}, format="json")

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


class ServiceListTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("services-list")

    def _service_ids(self, response):
        return [item["id"] for item in response.data["results"]]

    def test_list_only_returns_active_services(self):
        inactive = Service.objects.create(
            name="inactive",
            price="10000.00",
            service_category=self.service_category,
            active=False,
        )

        res = self.client.get(self.url)

        ids = self._service_ids(res)
        self.assertIn(self.service.id, ids)
        self.assertNotIn(inactive.id, ids)

    def test_search_by_keyword_is_case_insensitive(self):
        Service.objects.create(
            name="Laundry",
            price="50000.00",
            service_category=self.service_category,
        )

        res = self.client.get(self.url, {"kw": "mass"})

        self.assertEqual(self._service_ids(res), [self.service.id])

    def test_filter_by_price_range(self):
        Service.objects.create(
            name="Cheap",
            price="10000.00",
            service_category=self.service_category,
        )

        res = self.client.get(self.url, {"min_price": 50000, "max_price": 250000})

        self.assertEqual(self._service_ids(res), [self.service.id])

    def test_detail_returns_service_category(self):
        res = self.client.get(reverse("services-detail", args=[self.service.id]))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["service_category"]["name"], self.service_category.name)


class ServiceCategoryTests(BaseAPITestCase):
    def test_list_categories(self):
        res = self.client.get(reverse("service-categories-list"))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(self.service_category.name, [item["name"] for item in res.data])
