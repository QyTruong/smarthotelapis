#!/bin/bash

echo "=== Cài đặt thư viện từ requirements.txt ==="
pip install -r requirements.txt

echo "=== Thực thi migrate cơ sở dữ liệu ==="
python manage.py migrate

echo "=== Tạo superuser ==="
export DJANGO_SUPERUSER_USERNAME=admin
export DJANGO_SUPERUSER_EMAIL=admin@example.com
export DJANGO_SUPERUSER_PASSWORD=Admin@123

python manage.py createsuperuser --no-input || echo "SuperUser đã tồn tại!"

echo "=== Chèn dữ liệu mẫu ==="
python manage.py shell <<EOF
from decimal import Decimal
from smarthotel.models import User, RoomCategory, Room, ServiceCategory, Service

# =========================
# 1. KHỞI TẠO USER (10 Users với đầy đủ Role)
# =========================

users_data = [
    {'username': 'admin', 'first_name': 'Hệ thống', 'last_name': 'Admin', 'email': 'admin@example.com', 'role': User.Role.MANAGER, 'is_staff': True, 'is_superuser': True},
    {'username': 'manager1', 'first_name': 'Trần', 'last_name': 'Quản Lý', 'email': 'manager1@example.com', 'role': User.Role.MANAGER, 'is_staff': True, 'is_superuser': False},
    {'username': 'accountant1', 'first_name': 'Lê', 'last_name': 'Kế Toán', 'email': 'accountant1@example.com', 'role': User.Role.ACCOUNTANT, 'is_staff': True, 'is_superuser': False},
    {'username': 'reception1', 'first_name': 'Phạm', 'last_name': 'Lễ Tân 1', 'email': 'reception1@example.com', 'role': User.Role.RECEPTIONIST, 'is_staff': True, 'is_superuser': False},
    {'username': 'reception2', 'first_name': 'Vũ', 'last_name': 'Lễ Tân 2', 'email': 'reception2@example.com', 'role': User.Role.RECEPTIONIST, 'is_staff': True, 'is_superuser': False},
    {'username': 'housekeeper1', 'first_name': 'Ngô', 'last_name': 'Dọn Phòng 1', 'email': 'housekeeper1@example.com', 'role': User.Role.HOUSEKEEPER, 'is_staff': False, 'is_superuser': False},
    {'username': 'housekeeper2', 'first_name': 'Bùi', 'last_name': 'Dọn Phòng 2', 'email': 'housekeeper2@example.com', 'role': User.Role.HOUSEKEEPER, 'is_staff': False, 'is_superuser': False},
    {'username': 'customer1', 'first_name': 'Nguyễn', 'last_name': 'An', 'email': 'customer1@example.com', 'role': User.Role.CUSTOMER, 'is_staff': False, 'is_superuser': False},
    {'username': 'customer2', 'first_name': 'Trần', 'last_name': 'Bình', 'email': 'customer2@example.com', 'role': User.Role.CUSTOMER, 'is_staff': False, 'is_superuser': False},
    {'username': 'customer3', 'first_name': 'Lý', 'last_name': 'Cường', 'email': 'customer3@example.com', 'role': User.Role.CUSTOMER, 'is_staff': False, 'is_superuser': False},
]

for u_data in users_data:
    user, created = User.objects.get_or_create(
        username=u_data['username'],
        defaults={
            'first_name': u_data['first_name'],
            'last_name': u_data['last_name'],
            'email': u_data['email'],
            'role': u_data['role'],
            'is_staff': u_data['is_staff'],
            'is_superuser': u_data['is_superuser']
        }
    )
    user.set_password('123456')
    user.save()

# =========================
# 2. KHỞI TẠO ROOM CATEGORY (4 loại)
# =========================

rc_standard, _ = RoomCategory.objects.get_or_create(name='Standard')
rc_deluxe, _ = RoomCategory.objects.get_or_create(name='Deluxe')
rc_suite, _ = RoomCategory.objects.get_or_create(name='Suite')
rc_family, _ = RoomCategory.objects.get_or_create(name='Family')

# =========================
# 3. KHỞI TẠO ROOM (20 phòng)
# =========================

rooms_data = [
    # Standard (5 phòng, sức chứa 2)
    ('Room 101', rc_standard, '500000.00', 2, 'Phòng Standard tầng 1'),
    ('Room 102', rc_standard, '500000.00', 2, 'Phòng Standard cạnh thang máy'),
    ('Room 103', rc_standard, '550000.00', 2, 'Phòng Standard view góc phố'),
    ('Room 104', rc_standard, '550000.00', 2, 'Phòng Standard yên tĩnh'),
    ('Room 105', rc_standard, '500000.00', 2, 'Phòng Standard cơ bản'),
    
    # Deluxe (5 phòng, sức chứa 2)
    ('Room 201', rc_deluxe, '900000.00', 2, 'Phòng Deluxe view đẹp'),
    ('Room 202', rc_deluxe, '950000.00', 2, 'Phòng Deluxe giường King'),
    ('Room 203', rc_deluxe, '950000.00', 2, 'Phòng Deluxe nội thất hiện đại'),
    ('Room 204', rc_deluxe, '1000000.00', 2, 'Phòng Deluxe có ban công lớn'),
    ('Room 205', rc_deluxe, '900000.00', 2, 'Phòng Deluxe gần khu dịch vụ'),

    # Suite (5 phòng, sức chứa 2-3)
    ('Room 301', rc_suite, '1800000.00', 2, 'Suite sang trọng với phòng khách riêng'),
    ('Room 302', rc_suite, '1900000.00', 3, 'Suite view toàn cảnh thành phố'),
    ('Room 303', rc_suite, '1850000.00', 2, 'Suite cao cấp nội thất gỗ'),
    ('Room 304', rc_suite, '2000000.00', 2, 'Suite có bồn tắm massage'),
    ('Room 305', rc_suite, '1800000.00', 3, 'Suite hoàng gia'),

    # Family (5 phòng, sức chứa 4-5)
    ('Room 401', rc_family, '1500000.00', 4, 'Phòng gia đình 2 giường đôi lớn'),
    ('Room 402', rc_family, '1600000.00', 4, 'Phòng gia đình có khu vui chơi nhỏ'),
    ('Room 403', rc_family, '1700000.00', 5, 'Phòng gia đình không gian mở rộng'),
    ('Room 404', rc_family, '1500000.00', 4, 'Phòng gia đình thông nhau'),
    ('Room 405', rc_family, '1650000.00', 4, 'Phòng gia đình view sân vườn'),
]

for r_name, r_category, r_price, r_capacity, r_desc in rooms_data:
    Room.objects.update_or_create(
        name=r_name, 
        defaults={
            'price': Decimal(r_price), 
            'capacity': r_capacity,
            'description': r_desc, 
            'room_category': r_category,
            'status': Room.Status.AVAILABLE
        }
    )

# =========================
# 4. KHỞI TẠO SERVICE CATEGORY (4 danh mục)
# =========================

sc_flight, _ = ServiceCategory.objects.get_or_create(name='Đặt vé máy bay & Hỗ trợ sân bay')
sc_transport, _ = ServiceCategory.objects.get_or_create(name='Xe đưa đón & Di chuyển')
sc_food, _ = ServiceCategory.objects.get_or_create(name='Ăn uống (F&B)')
sc_spa, _ = ServiceCategory.objects.get_or_create(name='Massage & Spa')

# =========================
# 5. KHỞI TẠO SERVICE (8 dịch vụ mỗi loại)
# =========================

services_data = [
    # Đặt vé & Hỗ trợ sân bay (8)
    ('Vé Vietnam Airlines - Phổ thông', 'Hỗ trợ đặt vé VNA hạng phổ thông', '1500000.00', sc_flight),
    ('Vé Vietnam Airlines - Thương gia', 'Hỗ trợ đặt vé VNA hạng thương gia', '4500000.00', sc_flight),
    ('Vé Vietjet Air', 'Hỗ trợ đặt vé Vietjet Air', '900000.00', sc_flight),
    ('Vé Bamboo Airways', 'Hỗ trợ đặt vé Bamboo Airways', '1200000.00', sc_flight),
    ('Phòng chờ thương gia sân bay', 'Voucher sử dụng phòng chờ VIP sân bay', '500000.00', sc_flight),
    ('Check-in ưu tiên (Fast Track)', 'Dịch vụ lối đi ưu tiên tại sân bay', '350000.00', sc_flight),
    ('Hỗ trợ hành lý hộ lý', 'Người hỗ trợ xách hành lý tại sảnh sân bay', '200000.00', sc_flight),
    ('Đổi/Hoàn vé khẩn cấp', 'Dịch vụ hỗ trợ thay đổi chuyến bay 24/7', '250000.00', sc_flight),

    # Xe đưa đón (8)
    ('Đón sân bay (Xe 4 chỗ)', 'Đón khách từ sân bay về khách sạn', '350000.00', sc_transport),
    ('Đón sân bay (Xe 7 chỗ)', 'Đón khách từ sân bay (nhóm gia đình)', '450000.00', sc_transport),
    ('Tiễn sân bay (Xe 4 chỗ)', 'Chở khách ra sân bay', '300000.00', sc_transport),
    ('Tiễn sân bay (Xe 7 chỗ)', 'Chở khách ra sân bay bằng xe lớn', '400000.00', sc_transport),
    ('Thuê xe máy tay ga (1 ngày)', 'Giao xe máy tay ga tại khách sạn', '150000.00', sc_transport),
    ('Thuê xe hơi tự lái (1 ngày)', 'Thuê xe sedan 4 chỗ tự lái', '900000.00', sc_transport),
    ('City Tour nửa ngày (Có tài xế)', 'Xe chở đi tham quan các điểm trong thành phố', '800000.00', sc_transport),
    ('Thuê xe đạp thể thao', 'Khám phá khu vực lân cận bằng xe đạp', '80000.00', sc_transport),

    # Ăn uống (8)
    ('Buffet Sáng', 'Vé buffet sáng tại nhà hàng khách sạn', '150000.00', sc_food),
    ('Bữa trưa Set Menu', 'Cơm trưa văn phòng/đặc sản địa phương', '250000.00', sc_food),
    ('Bữa tối Lãng mạn', 'Bữa tối có nến và rượu vang', '800000.00', sc_food),
    ('Room Service - Giao đồ ăn', 'Giao đồ ăn trực tiếp lên phòng', '50000.00', sc_food), # Phí dịch vụ
    ('Set BBQ ngoài trời', 'Chuẩn bị lò nướng và thịt BBQ tại sân thượng', '1200000.00', sc_food),
    ('Set Trà chiều (High Tea)', 'Bánh ngọt và trà nhập khẩu cho 2 người', '350000.00', sc_food),
    ('Phục vụ Rượu vang', 'Một chai vang đỏ kèm ly tại phòng', '750000.00', sc_food),
    ('Đĩa Trái cây chào mừng', 'Trái cây theo mùa cắt sẵn', '100000.00', sc_food),

    # Massage & Spa (8)
    ('Massage toàn thân (60 phút)', 'Thư giãn cơ bắp toàn thân', '450000.00', sc_spa),
    ('Massage Thái (90 phút)', 'Trị liệu chuyên sâu bằng phương pháp Thái', '650000.00', sc_spa),
    ('Massage Chân (45 phút)', 'Bấm huyệt bàn chân', '300000.00', sc_spa),
    ('Tắm xông hơi Thảo dược', 'Sử dụng phòng xông hơi và ngâm bồn thảo dược', '250000.00', sc_spa),
    ('Chăm sóc da mặt Cơ bản', 'Tẩy tế bào chết và đắp mặt nạ thiên nhiên', '400000.00', sc_spa),
    ('Chăm sóc da Chuyên sâu', 'Dưỡng da bằng tinh chất Collagen', '700000.00', sc_spa),
    ('Tẩy tế bào chết toàn thân', 'Sử dụng cà phê và dầu dừa', '350000.00', sc_spa),
    ('Trị liệu Cổ vai gáy', 'Phù hợp cho khách đi xe/máy bay đường dài', '380000.00', sc_spa),
]

for s_name, s_desc, s_price, s_category in services_data:
    Service.objects.update_or_create(
        name=s_name,
        defaults={
            'description': s_desc,
            'price': Decimal(s_price),
            'service_category': s_category
        }
    )

# =========================
# 6. HIỂN THỊ KẾT QUẢ
# =========================

print('=== KẾT QUẢ KHỞI TẠO DỮ LIỆU ===')
print('Users:', User.objects.count())
print('Room categories:', RoomCategory.objects.count())
print('Rooms:', Room.objects.count())
print('Service categories:', ServiceCategory.objects.count())
print('Services:', Service.objects.count())
print('================================')

EOF

echo "=== Gom file tĩnh (Static) ==="
python manage.py collectstatic --no-input

echo "=== Khởi động máy chủ Web ==="
exec "$@"
