from django.db import models
from django.contrib.auth.models import AbstractUser
from cloudinary.models import CloudinaryField

class BaseModel(models.Model):
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Khách hàng"
        RECEPTIONIST = "RECEPTIONIST", "Lễ tân"
        HOUSEKEEPER = "HOUSEKEEPER", "Dọn phòng"
        ACCOUNTANT = "ACCOUNTANT", "Kế toán"
        MANAGER = "MANAGER", "Quản lý"

    avatar = CloudinaryField(null=True, blank=True)
    email = models.EmailField(unique=True) # Email nên unique để phục vụ đăng nhập/gửi hóa đơn
    phone_number = models.CharField(max_length=15, null=True, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    
    # Các trường mở rộng hồ sơ có thể thêm ở đây (địa chỉ, hạng thành viên...)

class RoomCategory(BaseModel): # Nên kế thừa BaseModel để quản lý ngày tạo
    name = models.CharField(max_length=50)

    def __str__(self):
        return self.name

class Room(BaseModel):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Trống"
        OCCUPIED = "OCCUPIED", "Có khách"
        CLEANING = "CLEANING", "Đang dọn dẹp"
        MAINTENANCE = "MAINTENANCE", "Bảo trì"

    name = models.CharField(max_length=50, unique=True)
    image = CloudinaryField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    price = models.DecimalField(default=0, decimal_places=2, max_digits=12)
    capacity = models.PositiveIntegerField(default=2) # Sức chứa của phòng
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    # Dùng RESTRICT để không xóa mất lịch sử phòng đã được đặt
    room_category = models.ForeignKey(RoomCategory, related_name='rooms', on_delete=models.RESTRICT)

    def __str__(self):
        return self.name

class ServiceCategory(BaseModel):
    name = models.CharField(max_length=50)

    def __str__(self):
        return self.name

class Service(BaseModel):
    name = models.CharField(max_length=50)
    image = CloudinaryField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    price = models.DecimalField(decimal_places=2, max_digits=12)
    service_category = models.ForeignKey(ServiceCategory, related_name='services', on_delete=models.RESTRICT)

    def __str__(self):
        return self.name

class Booking(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Chờ xác nhận"
        CONFIRMED = "CONFIRMED", "Đã xác nhận (Giữ chỗ)"
        CHECKED_IN = "CHECKED_IN", "Đã nhận phòng"
        CHECKED_OUT = "CHECKED_OUT", "Đã trả phòng"
        CANCELED = "CANCELED", "Đã hủy"

    user = models.ForeignKey(User, related_name='bookings', on_delete=models.RESTRICT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    special_requests = models.TextField(null=True, blank=True) # Lưu trữ "nhu cầu đặc biệt"

class BookingRoom(BaseModel):
    room = models.ForeignKey(Room, related_name='booking_rooms', on_delete=models.RESTRICT)
    booking = models.ForeignKey(Booking, related_name='booking_rooms', on_delete=models.CASCADE)

    price_per_night = models.DecimalField(decimal_places=2, max_digits=12)
    start_date = models.DateField(null=False) # Ngày check-in dự kiến
    end_date = models.DateField(null=False)   # Ngày check-out dự kiến
    check_in = models.DateTimeField(null=True, blank=True)  # Giờ check-in thực tế
    check_out = models.DateTimeField(null=True, blank=True) # Giờ check-out thực tế

class BookingService(BaseModel):
    service = models.ForeignKey(Service, related_name='booking_services', on_delete=models.RESTRICT)
    booking = models.ForeignKey(Booking, related_name='booking_services', on_delete=models.CASCADE)

    unit_price = models.DecimalField(decimal_places=2, max_digits=12)
    quantity = models.IntegerField(default=1)
    use_time = models.DateTimeField(null=True, blank=True) # Đổi tên 'check_in' thành 'use_time' cho hợp lý với dịch vụ

class Receipt(BaseModel):
    class PaymentStatus(models.TextChoices):
        UNPAID = "UNPAID", "Chưa thanh toán"
        PAID = "PAID", "Đã thanh toán"
        REFUNDED = "REFUNDED", "Đã hoàn tiền"

    class PaymentMethod(models.TextChoices):
        E_WALLET = "E_WALLET", "Ví điện tử"
        CASH = "CASH", "Tiền mặt"
        CARD = "CARD", "Thẻ ngân hàng"

    booking = models.OneToOneField(Booking, related_name='receipt', on_delete=models.RESTRICT)
    total_amount = models.DecimalField(decimal_places=2, max_digits=12)
    payment_date = models.DateTimeField(null=True, blank=True)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    # Cho phép null/blank khi khách mới đặt chưa chọn cách thanh toán
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, null=True, blank=True)

class Review(BaseModel):
    """Lưu trữ đánh giá dịch vụ của khách hàng để ban quản lý làm báo cáo"""
    booking = models.OneToOneField(Booking, related_name='review', on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name='reviews', on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(default=5) # Điểm từ 1-5 sao
    comment = models.TextField(null=True, blank=True)
