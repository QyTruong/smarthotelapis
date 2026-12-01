# SmartHotel API Test Suite

Summary of the automated tests under `smarthotel/tests/`. All tests are Django REST
Framework `APITestCase`/`TestCase` tests and run against an in-memory SQLite database
configured in `smarthotelapis/test_settings.py` (no MySQL, fast password hashing,
in-memory email backend, dummy Stripe keys, payment gateways mocked).

## How to run

```bash
# All tests
.venv/bin/python manage.py test smarthotel.tests --settings=smarthotelapis.test_settings

# A single file
.venv/bin/python manage.py test smarthotel.tests.test_bookings --settings=smarthotelapis.test_settings

# Verbose
.venv/bin/python manage.py test smarthotel.tests --settings=smarthotelapis.test_settings -v 2
```

## Current result

**101 tests, all passing.**

| File | Tests | Status | Purpose |
| --- | --- | --- | --- |
| `test_base.py` | 0 (helper) | n/a | Shared base test case |
| `test_auth.py` | 17 | OK | Registration, login, logout, profile |
| `test_bookings.py` | 31 | OK | Booking creation, queries, services, status, check-in/out |
| `test_catalog.py` | 23 | OK | Rooms, room categories, room status, services, service categories |
| `test_payments.py` | 20 | OK | Receipt payments (cash/Stripe), webhooks, receipt PDF/email |
| `test_serializers_models.py` | 10 | OK | Model and serializer validation |

## `test_base.py` - shared fixture

`BaseAPITestCase` builds the common objects used by every suite: one room category,
one room (`101`), one service category, one service (`Massage`), and users for each
role (customer, other customer, receptionist, housekeeper, manager, accountant).
Helpers:

- `create_user(username, role, password, **extra)` - create a user with defaults.
- `authenticate(user)` / `unauthenticate()` - set/clear the JWT bearer header.
- `make_booking(...)` - create a booking plus its room line and receipt.
- `make_booking_room(...)` - same, returning the `BookingRoom` line.

## `test_auth.py`

- **RegistrationTests**: successful registration creates a customer with a hashed
  password and never returns the password; duplicate username (case-insensitive),
  duplicate email (case-insensitive), and weak passwords are rejected.
- **LoginTests**: login returns access/refresh tokens plus custom claims
  (`username`, `email`, `role`, `avatar`); wrong password returns 401; refresh
  returns a new access token.
- **LogoutTests**: logout blacklists the refresh token (refresh then fails with 401);
  missing/invalid refresh token returns 400; authentication is required.
- **UserProfileTests**: profile requires auth and returns the current user; allowed
  fields update; `role`/`username` cannot be changed; password updates are hashed.

## `test_bookings.py`

- **BookingCreateTests**: auth required; creating a booking creates room lines and a
  receipt with the correct total; price is snapshotted at creation; multiple rooms
  sum into the receipt; equal/reversed dates are rejected; overlapping active
  bookings are rejected while overlaps with canceled bookings are allowed.
- **BookingQueryTests**: customers see only their own bookings; staff see all;
  status filtering works; detail includes receipt and nested lines; customers get
  404 for another customer's booking.
- **AddBookingServiceTests**: owner adds a service and the receipt total updates;
  quantity defaults to 1; non-pending bookings cannot be modified by the owner;
  other customers get 404; staff can add at any status; unknown service is 404;
  auth required.
- **BookingStatusUpdateTests**: manager and receptionist can change status;
  customers get 403; invalid status is 400; unknown booking is 404.
- **CheckInOutTests**: check-in updates the room line, booking status, and room
  (occupied); check-out updates them (cleaning); customers get 403; anonymous get
  401; invalid action is 400; unknown room line is 404.

## `test_catalog.py`

- **RoomListTests**: only active rooms listed; inactive detail is 404; pagination
  caps at 10 per page; filters by capacity, price range, and category; date filters
  exclude rooms with overlapping active bookings, ignore canceled bookings, and keep
  non-overlapping rooms.
- **RoomCategoryTests**: lists categories.
- **RoomStatusUpdateTests**: receptionist and housekeeper can update room status;
  customer and accountant get 403; anonymous gets 401; invalid status is 400; GET is
  405; unknown room is 404.
- **ServiceListTests**: only active services listed; case-insensitive keyword search;
  price-range filter; detail includes service category.
- **ServiceCategoryTests**: lists categories.

## `test_payments.py`

- **ReceiptPayTests**: auth required; missing receipt is 404; other customer gets
  403; already-paid receipt is 400; invalid provider is 400; customer cannot pay
  cash (403, stays unpaid); receptionist/manager/accountant cash payments mark the
  receipt paid and send email; email failure still marks paid; owner Stripe payment
  returns a checkout URL and stays unpaid; a second cash payment is rejected.
- **FinalizePaidReceiptTests**: finalizing an already-paid receipt is idempotent
  (email sent only once).
- **PaymentWebhookTests**: invalid payload/signature is 400; `checkout.session.completed`
  marks the receipt paid by card and sends email; unhandled event types are ignored;
  events for unknown receipts still return 200.
- **ReceiptUtilsTests**: `generate_receipt_pdf` returns PDF bytes; `send_receipt_email`
  sends one email to the customer with the PDF attachment named `hoadon_<id>.pdf`.

## `test_serializers_models.py`

- **ModelTests**: `__str__` representations; booking defaults to pending and active;
  room name and user email uniqueness (IntegrityError).
- **SerializerTests**: registration rejects duplicate username; booking creation
  rejects bad dates and overlaps; check-in/out validates the action; payment
  initiation validates the provider; receipt detail breaks down room and service
  charges.

> Note: no project-level `README` exists in the repository, so this summary was
> produced by inspecting and executing the test suite directly.
