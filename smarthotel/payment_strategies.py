import hmac
import hashlib
import urllib.parse
from abc import ABC, abstractmethod
from datetime import datetime
import stripe
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import Receipt

class PaymentStrategy(ABC):
    @abstractmethod
    def create_payment(self, receipt: Receipt, request) -> dict:
        """Khởi tạo giao dịch (trả về URL redirect hoặc xác nhận thanh toán tại chỗ)."""
        pass

    @abstractmethod
    def verify_callback(self, request) -> dict:
        """
        Xác thực Webhook/IPN từ cổng thanh toán.
        Trả về dict chuẩn: {'is_valid': bool, 'receipt_id': int | None, 'payment_method': str, 'raw_response': dict}
        """
        pass


class StripePaymentStrategy(PaymentStrategy):
    def create_payment(self, receipt: Receipt, request) -> dict:
        stripe.api_key = settings.STRIPE_SECRET_KEY

        session = stripe.checkout.Session.create(
            mode='payment',
            client_reference_id=str(receipt.id),
            customer_email=receipt.booking.user.email,
            line_items=[{
                'price_data': {
                    'currency': 'vnd',
                    'unit_amount': int(receipt.total_amount),
                    'product_data': {
                        'name': f'Thanh toán đặt phòng - Hóa đơn #{receipt.id}',
                        'description': f'Booking #{receipt.booking.id}',
                    },
                },
                'quantity': 1,
            }],
            success_url=f"{settings.FRONTEND_PAYMENT_SUCCESS_URL}?receipt_id={receipt.id}",
            cancel_url=f"{settings.FRONTEND_PAYMENT_CANCEL_URL}?receipt_id={receipt.id}",
        )

        return {
            "status": "redirect",
            "payment_url": session.url,
            "message": "Init Stripe payment session successfully."
        }

    def verify_callback(self, request) -> dict:
        payload = request._request.body
        sig_header = request.headers.get("Stripe-Signature")
        
        # Debug
        print("Payload length:", len(payload))
        print("Signature exists:", bool(sig_header))
        print("Webhook secret exists:", bool(settings.STRIPE_WEBHOOK_SECRET))

        try:
            event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
        except ValueError as e:
            print("STRIPE WEBHOOK ERROR: Invalid payload")
            print(str(e))

            return {
                "is_valid": False,
                "raw_response": {"detail": "Invalid payload"}
            }

        except stripe.error.SignatureVerificationError as e:
            print("STRIPE WEBHOOK ERROR: Invalid signature")
            print(str(e))

            return {
                "is_valid": False,
                "raw_response": {"detail": "Invalid signature"}
            }

        if event['type'] == 'checkout.session.completed':
            session = event['data']['object']
            receipt_id = session.client_reference_id
            return {
                "is_valid": True,
                "receipt_id": int(receipt_id) if receipt_id else None,
                "payment_method": Receipt.PaymentMethod.CARD,
                "raw_response": {"status": "received"}
            }

        return {
            "is_valid": True, 
            "receipt_id": None, 
            "raw_response": {"status": "ignored"}
        }


class CashPaymentStrategy(PaymentStrategy):
    def create_payment(self, receipt: Receipt, request) -> dict:
        if request.user.role not in ['ACCOUNTANT', 'MANAGER', 'RECEPTIONIST']:
            raise PermissionDenied("Only account/receptionist perform paying by cash method")

        return {
            "status": "completed",
            "payment_method": Receipt.PaymentMethod.CASH,
            "message": "Paying by cash successfully"
        }

    def verify_callback(self, request) -> dict:
        raise ValidationError("Not support webhook on cash payemnt method")


class PaymentStrategyFactory:
    _strategies = {
        'stripe': StripePaymentStrategy,
        'cash': CashPaymentStrategy,
    }

    @classmethod
    def get_strategy(cls, provider: str) -> PaymentStrategy:
        strategy_class = cls._strategies.get(provider.lower())
        if not strategy_class:
            raise ValidationError(f"Payment gate '{provider}' not available")
        return strategy_class()
