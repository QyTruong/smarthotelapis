# SmartHotel API — Global System Architecture

Backend REST API for a hotel management platform. It powers room/service catalog,
booking lifecycle, check-in/check-out, payments (Stripe + cash), invoice PDF/email,
staff role-based administration, and reporting.

- **Frontend reference:** https://github.com/QyTruong/smarthotelfrontend.git
- **API docs (when running):** `/swagger/` and `/redoc/`
- **Backend stack:** Django 5.2 + Django REST Framework, MySQL 8, JWT/OAuth2, Stripe, Cloudinary

---

## 1. System Context

The system is split into a **decoupled SPA frontend** (React/Vite, separate repo) and
this **Django REST backend**. External services provide payments, media storage, and
email delivery. Staff also use the built-in Django admin for back-office data and
statistics.

```mermaid
graph TD
    subgraph Clients
        C[Customer / Staff Browser<br/>React SPA :5173]
        A[Staff Browser<br/>Django Admin /swagger]
    end

    subgraph Backend["Django REST API (this repo)"]
        DRF[REST API<br/>DRF ViewSets + JWT/OAuth2]
        ADMIN[Custom Admin Site<br/>Revenue & Occupancy stats]
        CORE[Domain Services<br/>Booking · Payment Strategy · Receipt]
    end

    subgraph Data
        DB[(MySQL 8)]
        MEDIA[(Cloudinary<br/>room/service images, avatars)]
    end

    subgraph External
        STRIPE[Stripe Checkout<br/>+ Webhooks]
        SMTP[SMTP Email<br/>invoice delivery]
    end

    C -->|HTTPS /api| DRF
    A -->|HTTPS /admin| ADMIN
    DRF --> CORE
    ADMIN --> CORE
    CORE --> DB
    CORE --> MEDIA
    CORE -->|create session| STRIPE
    STRIPE -->|webhook callback| DRF
    CORE -->|PDF invoice| SMTP
```

---

## 2. Technology Stack

| Layer | Technology | Role |
| --- | --- | --- |
| Framework | Django 5.2.7 | Web framework, ORM, admin |
| API | Django REST Framework 3.16 | Serializers, ViewSets, permissions, pagination |
| Auth | SimpleJWT + django-oauth-toolkit | JWT access/refresh tokens, OAuth2 |
| Database | MySQL 8 (`PyMySQL` driver) | Persistent storage |
| Media | Cloudinary | Image upload/storage for rooms, services, avatars |
| Payments | Stripe SDK (`checkout.Session`, webhooks) | Online card payments |
| Documents | ReportLab | Invoice PDF generation |
| Email | Django `EmailMessage` + SMTP | Invoice delivery |
| API docs | drf-yasg | Swagger / ReDoc schema |
| Rich text | django-ckeditor | Admin content editing |
| CORS | django-cors-headers | Allow the SPA origin (`localhost:5173`) |
| Server | Gunicorn (WSGI) | Production app server |
| Container | Docker / Docker Compose | Dev services + production deployment |
| CI/CD | GitHub Actions | Test on push/PR, deploy to EC2 on `main` |

---

## 3. Repository Layout

```
smarthotelapis/
├── manage.py
├── requirements.txt
├── Dockerfile                    # Python 3.11 + Gunicorn entrypoint
├── docker-compose.yml            # Dev: MySQL + Stripe CLI webhook forwarder
├── docker-compose.prod.yml       # Prod: Django web container (port 80)
├── start_docker.sh               # Boot dev services and sync Stripe webhook secret
├── run_django.sh                 # Migrate, seed sample data, run server (container entrypoint)
├── sync_stripe_webhook_secret.sh
├── mysql_table.sh
├── .github/workflows/
│   ├── ci.yml                    # Run tests on every push / PR to main
│   └── cd.yml                    # SSH deploy to EC2 on push to main
├── smarthotelapis/               # Django project (settings, root URLs)
│   ├── settings.py
│   ├── test_settings.py          # In-memory SQLite test config
│   ├── urls.py                   # /api, /admin, /swagger, /o (oauth2)
│   ├── wsgi.py / asgi.py
└── smarthotel/                   # Main application
    ├── models.py                 # Domain model
    ├── serializers.py            # DTOs / validation / write logic
    ├── views.py                  # API endpoints & workflows
    ├── urls.py                   # Router + explicit routes
    ├── perms.py                  # Role-based permission classes
    ├── payment_strategies.py     # Strategy + Factory for payment gateways
    ├── paginators.py             # Page-number pagination (10/page)
    ├── utils.py                  # Invoice PDF + email
    ├── admin.py                  # Custom admin site + stats dashboards
    ├── templates/admin/          # Revenue & occupancy report templates
    ├── migrations/
    └── tests/                    # 101 automated tests + README
```

---

## 4. Request / Layered Architecture

```
HTTP request
   │
   ▼
URL router  (smarthotelapis/urls.py → smarthotel/urls.py)
   │
   ▼
Authentication  (SimpleJWT / OAuth2)
   │
   ▼
Permission class  (perms.py — role & object-level checks)
   │
   ▼
View / ViewSet  (views.py — orchestration, transactions)
   │
   ├── Serializer  (serializers.py — validation, DTO shaping, create/update)
   ├── Domain service (payment_strategies.py, utils.py)
   ▼
Model / ORM  (models.py → MySQL)
   │
   ▼
Response (JSON)
```

Design conventions:

- **Thin views, rich serializers** — validation and write logic (e.g. booking creation,
  price snapshotting, receipt total) live in serializers.
- **Strategy pattern for payments** — providers are interchangeable behind a factory.
- **Transactions** — booking creation, service additions, and check-in/out are wrapped
  in `transaction.atomic()`.
- **Soft state, not soft delete** — `BaseModel.active` flag; queries filter `active=True`.

---

## 5. Domain Model (ERD)

```mermaid
erDiagram
    User ||--o{ Booking : places
    User ||--o{ Review : writes
    RoomCategory ||--o{ Room : groups
    Room ||--o{ BookingRoom : "reserved as"
    ServiceCategory ||--o{ Service : groups
    Service ||--o{ BookingService : "ordered as"
    Booking ||--o{ BookingRoom : contains
    Booking ||--o{ BookingService : contains
    Booking ||--|| Receipt : "billed by"
    Booking ||--o| Review : "reviewed by"

    User {
        string username
        string email UK
        string role
        string phone_number
        image avatar
    }
    Room {
        string name UK
        decimal price
        int capacity
        string status
        bool active
    }
    Booking {
        enum status
        text special_requests
    }
    BookingRoom {
        decimal price_per_night
        date start_date
        date end_date
        datetime check_in
        datetime check_out
    }
    BookingService {
        decimal unit_price
        int quantity
        datetime use_time
    }
    Receipt {
        decimal total_amount
        enum payment_status
        enum payment_method
        datetime payment_date
    }
    Review {
        int rating
        text comment
    }
```

### Key entities

| Model | Purpose | Notes |
| --- | --- | --- |
| `User` | Auth + profile | Extends `AbstractUser`; custom `role`; email unique; Cloudinary avatar |
| `RoomCategory` / `Room` | Catalog | Room has price, capacity, status, active flag |
| `ServiceCategory` / `Service` | Add-on services | Ordered per booking with unit price snapshot |
| `Booking` | Reservation header | Status state machine; belongs to a user |
| `BookingRoom` | Room line item | Date range + actual check-in/out timestamps |
| `BookingService` | Service line item | Quantity × unit price |
| `Receipt` | One-to-one invoice | Total amount + payment status/method/date |
| `Review` | Guest feedback | Model present; not yet exposed via API/serializers |

All domain entities inherit `BaseModel` (`active`, `created_at`, `updated_at`).

---

## 6. Roles & Authorization (RBAC)

Five roles: **CUSTOMER, RECEPTIONIST, HOUSEKEEPER, ACCOUNTANT, MANAGER**.

| Capability | Customer | Receptionist | Housekeeper | Accountant | Manager |
| --- | :---: | :---: | :---: | :---: | :---: |
| Browse rooms/services | ✅ | ✅ | ✅ | ✅ | ✅ |
| Create booking | ✅ | ✅ | — | — | ✅ |
| View own bookings | ✅ | — | — | — | — |
| View all bookings | — | ✅ | — | ✅ | ✅ |
| Change booking status | — | ✅ | — | — | ✅ |
| Add service to booking | ✅ (own, PENDING) | ✅ | — | — | ✅ |
| Check-in / check-out | — | ✅ | — | — | ✅ |
| Update room status | — | ✅ | ✅ | — | ✅ |
| Pay by cash | — | ✅ | — | ✅ | ✅ |
| Pay online (own receipt) | ✅ | — | — | — | ✅ |

Implemented in `smarthotel/perms.py` and per-action `get_permissions()`.

**Authentication:** SimpleJWT — access token 30 min, refresh token 7 days, refresh
rotation enabled, blacklist after rotation (logout blacklists the refresh token).
OAuth2 is also enabled as an alternative authentication class.

---

## 7. API Surface

Base path: `/api/`

| Method | Path | Access | Description |
| --- | --- | --- | --- |
| POST | `auth/login/` | Public | Obtain JWT + custom claims (`role`, `avatar`, …) |
| POST | `auth/refresh/` | Public | Refresh access token |
| POST | `auth/logout/` | Auth | Blacklist refresh token |
| POST | `register/` | Public | Customer registration |
| GET/PATCH | `users/me/` | Auth | Profile read/update (role & username read-only) |
| GET | `room-categories/` | Public | List room categories |
| GET | `rooms/` | Public | Room list/search: `capacity`, `category_id`, `min_price`, `max_price`, `start_date`+`end_date` (availability) |
| GET | `rooms/{id}/` | Public | Room detail |
| PATCH | `rooms/{id}/status/` | Receptionist, Housekeeper | Update room status |
| GET | `service-categories/` | Public | List service categories |
| GET | `services/` | Public | Service list: `kw` (name contains), `min_price`, `max_price` |
| GET | `services/{id}/` | Public | Service detail |
| GET/POST | `bookings/` | Auth | List (customer sees own) / create booking |
| GET | `bookings/{id}/` | Auth | Booking detail with nested lines + receipt summary |
| PATCH | `bookings/{id}/status/` | Manager, Receptionist | Update booking status |
| POST | `bookings/{id}/services/` | Owner or staff | Add service to booking |
| PUT/PATCH | `booking-rooms/{id}/check-in-out` | Manager, Receptionist | `{"action": "check_in"\|"check_out"}` |
| POST | `receipts/booking/{booking_id}/pay/` | Owner or accounting staff | Initiate payment (`provider`: `stripe` \| `cash`) |
| POST | `receipts/webhooks/{provider}/` | Public (signature verified) | Payment gateway callback |

All list endpoints are paginated at **10 items/page**.

---

## 8. Booking Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING: Customer creates booking
    PENDING --> CONFIRMED: Staff confirms
    PENDING --> CANCELED: Cancelled
    CONFIRMED --> CHECKED_IN: Check-in (room → OCCUPIED)
    CONFIRMED --> CANCELED: Cancelled
    CHECKED_IN --> CHECKED_OUT: Check-out (room → CLEANING)
    CHECKED_OUT --> [*]
    CANCELED --> [*]
```

- **Availability** is computed by overlapping date ranges, excluding `CANCELED` bookings:
  `start_date < requested_end AND end_date > requested_start`.
- **Price snapshot**: `BookingRoom.price_per_night` and `BookingService.unit_price` are
  captured at creation time so later catalog changes don't rewrite history.
- **Receipt** is auto-created with the room subtotal when a booking is created; adding a
  service increments `total_amount` atomically.

Room statuses: `AVAILABLE → OCCUPIED → CLEANING → AVAILABLE` (plus `MAINTENANCE`).

---

## 9. Payment Architecture (Strategy Pattern)

Payment gateways implement a common `PaymentStrategy` interface and are resolved by a
`PaymentStrategyFactory` keyed by provider name.

```
PaymentStrategy (ABC)
 ├── StripePaymentStrategy   → creates Stripe Checkout session; verifies webhook signature
 └── CashPaymentStrategy     → staff-only, completes payment immediately

PaymentStrategyFactory.get_strategy("stripe" | "cash") → PaymentStrategy
```

### Online (Stripe) flow

```mermaid
sequenceDiagram
    participant U as Customer (SPA)
    participant API as Django API
    participant S as Stripe
    participant W as Webhook endpoint
    participant DB as MySQL
    participant M as Email/SMTP

    U->>API: POST /receipts/booking/{id}/pay/ {provider: stripe}
    API->>S: Create Checkout Session (client_reference_id = receipt.id)
    S-->>API: session.url
    API-->>U: { payment_url }
    U->>S: Complete payment on hosted page
    S->>W: checkout.session.completed (signed)
    W->>W: Verify signature (Stripe-Signature)
    W->>DB: Mark receipt PAID + payment_method=CARD + payment_date
    W->>M: Send invoice PDF
    W-->>S: 200 OK
```

### Cash flow

Staff (`ACCOUNTANT`, `MANAGER`, `RECEPTIONIST`) submit `provider: cash`; the receipt is
finalized immediately (`PAID`, method `CASH`) and the invoice is emailed.

**Finalization** (`_finalize_paid_receipt`) is **idempotent** — an already-paid receipt
is a no-op, so duplicate webhooks cannot double-send invoices or double-charge state.

---

## 10. Invoice Generation & Email

`smarthotel/utils.py`:

1. `generate_receipt_pdf()` — ReportLab builds an A4 invoice (customer info, room
   charges, service charges, grand total).
2. `send_receipt_email()` — attaches the PDF and sends it to the booking customer.

> Email is sent **synchronously** inside the request/webhook. The code notes that this
> should move to a task queue (Celery) to avoid API latency and webhook timeouts.

---

## 11. Deployment Architecture

### Local development

```mermaid
graph LR
    DEV[Django dev server :8000] --> DB[(MySQL in Docker :3306)]
    STRIPECLI[Stripe CLI container] -->|forward webhooks| DEV
    SPA[React SPA :5173] -->|/api| DEV
```

- `docker-compose.yml` starts **MySQL** and a **Stripe CLI** container that forwards
  Stripe events to `http://host.docker.internal:8000/api/receipts/webhooks/stripe/`.
- `start_docker.sh` boots the services, extracts the generated `whsec_...` secret from
  the Stripe CLI logs, and writes it into the environment file.
- Django itself typically runs on the host (`run_django.sh` migrates + seeds data).

### Production

```mermaid
graph LR
    GH[GitHub main] -->|Actions| EC2[EC2 host]
    EC2 -->|docker-compose.prod.yml| WEB[Gunicorn container :80→8000]
    WEB --> DB[(MySQL)]
    WEB --> STRIPE[Stripe]
    WEB --> CLOUD[Cloudinary]
    WEB --> SMTP[SMTP]
```

- `Dockerfile`: `python:3.11-slim`, installs requirements + Gunicorn, entrypoint
  `run_django.sh` (migrate, ensure superuser, seed demo data).
- `docker-compose.prod.yml`: single `web` service, 3 Gunicorn workers, port 80.
- **CD** (`cd.yml`): on push to `main`, SSH into EC2, `git pull`, rebuild and restart
  containers, prune old images.
- **CI** (`ci.yml`): install deps, `manage.py check`, run full test suite with
  `test_settings` on every push and PR to `main`.

---

## 12. Testing

- Test suite: `smarthotel/tests/` — **101 tests**, all passing.
- Runs against **in-memory SQLite** (`smarthotelapis/test_settings.py`) with fast
  password hashing, in-memory email, and mocked payment gateways — no MySQL needed.

```bash
# All tests
.venv/bin/python manage.py test smarthotel.tests --settings=smarthotelapis.test_settings

# Single module
.venv/bin/python manage.py test smarthotel.tests.test_payments --settings=smarthotelapis.test_settings
```

Coverage areas: auth (registration/login/logout/profile), bookings (create/query/
services/status/check-in-out), catalog (rooms/services/filters/availability), payments
(cash/Stripe/webhooks/idempotency/invoice), and model/serializer validation.
See `smarthotel/tests/README.md` for the detailed breakdown.

---

## 13. Configuration

Settings are loaded from an environment file via `django-environ`. Required variables:

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Django secret key |
| `DEBUG` | Debug flag |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hosts |
| `MYSQL_DATABASE_NAME` / `_USER` / `_PASSWORD` / `_HOST` / `_PORT` | Database connection |
| `API_CLOUDINARY_NAME` / `_KEY` / `_SECRET` | Cloudinary media storage |
| `STRIPE_SECRET_KEY` / `STRIPE_PUBLISHABLE_KEY` / `STRIPE_WEBHOOK_SECRET` | Stripe integration |
| `FRONTEND_PAYMENT_SUCCESS_URL` / `FRONTEND_PAYMENT_CANCEL_URL` | Stripe redirect targets |
| `CLIENT_ID` / `CLIENT_SECRET` | OAuth2 application credentials |

> Sensitive values live only in untracked environment files — never commit them.

---

## 14. Design Decisions & Known Limitations

**Deliberate choices**

- Decoupled SPA + stateless JWT API for horizontal scalability.
- Strategy/Factory for payments so new gateways (e.g. VNPay) can be added without
  touching payment views.
- One-to-one `Receipt` per booking keeps billing and reservation concerns separate.
- Price snapshotting on line items preserves historical invoices.

**Known limitations / roadmap**

- Invoice email is synchronous → move to **Celery + broker** for reliability.
- `Review` model exists but is not yet exposed through serializers/endpoints.
- No API throttling/rate limiting configured.
- Availability/overlap checks are not protected by DB-level constraints under high
  concurrency (transaction + locking could be added).
- Webhook endpoint disables DRF parsers/auth and relies on gateway signature
  verification; consider explicit raw-body handling and replay protection.
- Tests use SQLite rather than MySQL; consider a MySQL service in CI for parity.

## 15. Frontend reference
Link: https://github.com/QyTruong/smarthotelfrontend.git
