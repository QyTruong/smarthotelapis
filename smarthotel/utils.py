import io
from django.core.mail import EmailMessage
from django.conf import settings
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from django.utils.timezone import localtime

def generate_receipt_pdf(receipt):
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    booking = receipt.booking
    
    p.setFont("Helvetica-Bold", 16)
    p.drawString(200, 800, f"HOA DON THANH TOAN - #{receipt.id}")
    
    p.setFont("Helvetica", 12)
    p.drawString(50, 760, f"Khach hang: {booking.user.username}")
    p.drawString(50, 740, f"Email: {booking.user.email}")
    if receipt.payment_date:
        p.drawString(50, 720, f"Ngay thanh toan: {localtime(receipt.payment_date).strftime('%Y-%m-%d %H:%M:%S')}")
    p.drawString(50, 700, f"Phuong thuc: {receipt.payment_method}")

    y = 660
    p.drawString(50, y, "--- CHI TIET PHONG ---")
    y -= 20
    for br in booking.booking_rooms.all():
        nights = (br.end_date - br.start_date).days
        cost = br.price_per_night * nights
        p.drawString(50, y, f"- Phong {br.room.name}: {nights} dem x {br.price_per_night} = {cost}")
        y -= 20

    p.drawString(50, y-10, "--- CHI TIET DICH VU ---")
    y -= 30
    for bs in booking.booking_services.all():
        cost = bs.unit_price * bs.quantity
        p.drawString(50, y, f"- {bs.service.name}: {bs.quantity} x {bs.unit_price} = {cost}")
        y -= 20

    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, y-30, f"TONG TIEN: {receipt.total_amount} VND")
    
    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer.getvalue()

def send_receipt_email(receipt):
    pdf_content = generate_receipt_pdf(receipt)
    booking = receipt.booking
    
    subject = f"Xác nhận thanh toán Hóa đơn #{receipt.id} - Hệ thống Khách sạn"
    message = f"Cảm ơn {booking.user.username} đã sử dụng dịch vụ. Vui lòng xem hóa đơn đính kèm."
    
    email = EmailMessage(subject=subject, body=message, from_email=settings.EMAIL_HOST_USER,to=[booking.user.email])

    email.attach(f'hoadon_{receipt.id}.pdf', pdf_content, 'application/pdf')
    
    # Should`use Celery for sending to avoid apis to wait sending `
    email.send(fail_silently=False)



