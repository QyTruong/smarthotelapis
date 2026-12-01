from unittest.mock import patch

import stripe
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from ..models import Receipt
from .test_base import BaseAPITestCase
from ..utils import generate_receipt_pdf, send_receipt_email


class ReceiptPayTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.booking = self.make_booking(user=self.customer)
        self.receipt = self.booking.receipt
        self.url = reverse("receipt-pay", args=[self.booking.id])

    def test_pay_requires_authentication(self):
        res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_missing_receipt_returns_404(self):
        booking = self.make_booking(user=self.customer, create_receipt=False)

        self.authenticate(self.customer)
        res = self.client.post(
            reverse("receipt-pay", args=[booking.id]), {"provider": "cash"}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_other_customer_cannot_pay(self):
        self.authenticate(self.other_customer)
        res = self.client.post(self.url, {"provider": "stripe"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_already_paid_receipt_returns_400(self):
        self.receipt.payment_status = Receipt.PaymentStatus.PAID
        self.receipt.save()

        self.authenticate(self.receptionist)
        res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_provider_returns_400(self):
        self.authenticate(self.customer)
        res = self.client.post(self.url, {"provider": "paypal"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_customer_cannot_pay_with_cash(self):
        # Owner is allowed to reach the strategy, which only lets staff use cash.
        self.authenticate(self.customer)
        res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.receipt.refresh_from_db()
        self.assertEqual(self.receipt.payment_status, Receipt.PaymentStatus.UNPAID)

    def test_receptionist_cash_payment_marks_paid_and_sends_email(self):
        self.authenticate(self.receptionist)
        with patch("smarthotel.views.send_receipt_email") as send_mail:
            res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.receipt.refresh_from_db()
        self.assertEqual(self.receipt.payment_status, Receipt.PaymentStatus.PAID)
        self.assertEqual(self.receipt.payment_method, Receipt.PaymentMethod.CASH)
        self.assertIsNotNone(self.receipt.payment_date)
        send_mail.assert_called_once()

    def test_manager_cash_payment_is_allowed(self):
        self.authenticate(self.manager)
        with patch("smarthotel.views.send_receipt_email"):
            res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_accountant_cash_payment_is_allowed(self):
        self.authenticate(self.accountant)
        with patch("smarthotel.views.send_receipt_email"):
            res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_email_failure_still_marks_receipt_paid(self):
        self.authenticate(self.receptionist)
        with patch(
            "smarthotel.views.send_receipt_email", side_effect=Exception("smtp down")
        ):
            res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.receipt.refresh_from_db()
        self.assertEqual(self.receipt.payment_status, Receipt.PaymentStatus.PAID)

    def test_owner_stripe_payment_returns_url_and_keeps_receipt_unpaid(self):
        self.authenticate(self.customer)
        with patch("stripe.checkout.Session.create") as create_session:
            create_session.return_value.url = "https://checkout.stripe.com/test"
            res = self.client.post(self.url, {"provider": "stripe"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["payment_url"], "https://checkout.stripe.com/test")
        self.receipt.refresh_from_db()
        self.assertEqual(self.receipt.payment_status, Receipt.PaymentStatus.UNPAID)

    def test_second_cash_payment_is_rejected_as_already_paid(self):
        self.authenticate(self.receptionist)
        with patch("smarthotel.views.send_receipt_email") as send_mail:
            self.client.post(self.url, {"provider": "cash"}, format="json")
            res = self.client.post(self.url, {"provider": "cash"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        send_mail.assert_called_once()


class FinalizePaidReceiptTests(BaseAPITestCase):
    def test_finalize_is_idempotent(self):
        from ..views import _finalize_paid_receipt

        receipt = self.make_booking(user=self.customer).receipt
        with patch("smarthotel.views.send_receipt_email") as send_mail:
            _finalize_paid_receipt(receipt, Receipt.PaymentMethod.CASH)
            _finalize_paid_receipt(receipt, Receipt.PaymentMethod.CASH)

        self.assertEqual(send_mail.call_count, 1)
        self.receipt = receipt
        receipt.refresh_from_db()
        self.assertEqual(receipt.payment_status, Receipt.PaymentStatus.PAID)


class PaymentWebhookTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.booking = self.make_booking(user=self.customer)
        self.receipt = self.booking.receipt
        self.url = reverse("payment-webhook", args=["stripe"])

    def _completed_event(self, receipt_id):
        return stripe.Event.construct_from(
            {
                "type": "checkout.session.completed",
                "data": {"object": {"client_reference_id": str(receipt_id)}},
            },
            "sk_test",
        )

    def test_invalid_payload_returns_400(self):
        with patch("stripe.Webhook.construct_event", side_effect=ValueError("bad")):
            res = self.client.post(
                self.url, data=b"{}", content_type="application/json"
            )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_signature_returns_400(self):
        with patch(
            "stripe.Webhook.construct_event",
            side_effect=stripe.SignatureVerificationError("bad", "sig"),        ):
            res = self.client.post(
                self.url, data=b"{}", content_type="application/json"
            )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_completed_event_marks_receipt_paid(self):
        with patch(
            "stripe.Webhook.construct_event",
            return_value=self._completed_event(self.receipt.id),
        ), patch("smarthotel.views.send_receipt_email") as send_mail:
            res = self.client.post(
                self.url, data=b"{}", content_type="application/json"
            )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.receipt.refresh_from_db()
        self.assertEqual(self.receipt.payment_status, Receipt.PaymentStatus.PAID)
        self.assertEqual(self.receipt.payment_method, Receipt.PaymentMethod.CARD)
        send_mail.assert_called_once()

    def test_unhandled_event_type_is_ignored(self):
        with patch(
            "stripe.Webhook.construct_event",
            return_value=stripe.Event.construct_from(
                {"type": "payment_intent.created", "data": {"object": {}}},
                "sk_test",
            ),
        ):
            res = self.client.post(
                self.url, data=b"{}", content_type="application/json"
            )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.receipt.refresh_from_db()
        self.assertEqual(self.receipt.payment_status, Receipt.PaymentStatus.UNPAID)

    def test_event_for_unknown_receipt_still_returns_200(self):
        with patch(
            "stripe.Webhook.construct_event",
            return_value=self._completed_event(999999),
        ):
            res = self.client.post(
                self.url, data=b"{}", content_type="application/json"
            )

        self.assertEqual(res.status_code, status.HTTP_200_OK)


class ReceiptUtilsTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.receipt = self.make_booking(user=self.customer).receipt
        self.receipt.payment_status = Receipt.PaymentStatus.PAID
        self.receipt.payment_method = Receipt.PaymentMethod.CASH
        self.receipt.payment_date = timezone.now()
        self.receipt.save()

    def test_generate_receipt_pdf_returns_pdf_bytes(self):
        content = generate_receipt_pdf(self.receipt)

        self.assertTrue(content.startswith(b"%PDF"))

    def test_send_receipt_email_attaches_pdf(self):
        send_receipt_email(self.receipt)

        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.customer.email])
        self.assertEqual(len(message.attachments), 1)
        filename, content, mimetype = message.attachments[0]
        self.assertEqual(filename, f"hoadon_{self.receipt.id}.pdf")
        self.assertEqual(mimetype, "application/pdf")
        self.assertTrue(content.startswith(b"%PDF"))
