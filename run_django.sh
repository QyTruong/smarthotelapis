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
from smarthotel.models import User, RoomCategory, Room, ServiceCategory,Service

# Users

u1, _ = User.objects.get_or_create(username='admin', defaults={
        'first_name': 'System',
        'last_name': 'Administrator',
        'email': 'admin@example.com',
        'is_staff': True,
        'is_superuser': True,
    }
)

u1.is_staff = True
u1.is_superuser = True
u1.save()

u2, _ = User.objects.get_or_create(username='customer01',
    defaults={
        'first_name': 'Nguyen',
        'last_name': 'An',
        'email': 'customer01@example.com',
    }
)
if not u2.has_usable_password():
    u2.set_password('123456')
    u2.save()

u2.set_password('123456')
u2.save()

u3, _ = User.objects.get_or_create(username='customer02',
    defaults={
        'first_name': 'Tran',
        'last_name': 'Binh',
        'email': 'customer02@example.com',
    }
)
u3.set_password('123456')
u3.save()

# RoomCategory

rc1, _ = RoomCategory.objects.get_or_create(name='Standard')
rc2, _ = RoomCategory.objects.get_or_create(name='Deluxe')
rc3, _ = RoomCategory.objects.get_or_create(name='Suite')
rc4, _ = RoomCategory.objects.get_or_create(name='Family')

# Rooms

r1 = Room.objects.update_or_create(name='Room 101', defaults={'price': Decimal('500000.00') , 'description': 'Standard room on the first floor', 'room_category': rc1})[0]
r2 = Room.objects.update_or_create(name='Room 102', defaults={'price': Decimal('700000.00'), 'description': 'Standard room with city view', 'room_category': rc1})[0]
r3 = Room.objects.update_or_create(name='Room 103', defaults={'price': Decimal('600000.00'), 'description': 'Standard room with comfortable bed', 'room_category': rc1})[0]
r4 = Room.objects.update_or_create(name='Room 104', defaults={'price': Decimal('650000.00'), 'description': 'Standard room near the elevator', 'room_category': rc1})[0]
r5 = Room.objects.update_or_create(name='Room 201', defaults={'price': Decimal('1200000.00'), 'description': 'Deluxe room with a beautiful view', 'room_category': rc2})[0]
r6 = Room.objects.update_or_create(name='Room 202', defaults={'price': Decimal('1300000.00'), 'description': 'Deluxe room with king-size bed', 'room_category': rc2})[0]
r7 = Room.objects.update_or_create(name='Room 203', defaults={'price': Decimal('1100000.00'), 'description': 'Deluxe room with modern furniture', 'room_category': rc2})[0]
r8 = Room.objects.update_or_create(name='Room 204', defaults={'price': Decimal('160000.00'), 'description': 'Deluxe room with balcony', 'room_category': rc2})[0]
r9 = Room.objects.update_or_create(name='Room 301', defaults={'price': Decimal('900000.00'), 'description': 'Luxury suite with separate living room', 'room_category': rc3})[0]
r10 = Room.objects.update_or_create(name='Room 302', defaults={'price': Decimal('990000.00'), 'description': 'Premium suite with panoramic view', 'room_category': rc3})[0]
r11 = Room.objects.update_or_create(name='Room 303',defaults={'price': Decimal('800000.00'), 'description': 'Executive suite with elegant interior', 'room_category': rc3})[0]
r12 = Room.objects.update_or_create(name='Room 304',defaults={'price': Decimal('1700000.00'), 'description': 'Luxury suite with spacious bathroom', 'room_category': rc3})[0]
r13 = Room.objects.update_or_create(name='Room 401',defaults={'price': Decimal('1800000.00'), 'description': 'Family room suitable for four guests', 'room_category': rc4})[0]
r14 = Room.objects.update_or_create(name='Room 402', defaults={'price': Decimal('1400000.00'), 'description': 'Family room with two large beds', 'room_category': rc4})[0]
r15 = Room.objects.update_or_create(name='Room 403',defaults={'price': Decimal('1200000.00'), 'description': 'Spacious family room with city view', 'room_category': rc4})[0]

# ServiceCategory

sc1, _ = ServiceCategory.objects.get_or_create(name='Food & Beverage')
sc2, _ = ServiceCategory.objects.get_or_create(name='Spa & Wellness')
sc3, _ = ServiceCategory.objects.get_or_create(name='Transportation')
sc4, _ = ServiceCategory.objects.get_or_create(name='Laundry')

#Service

s1 = Service.objects.get_or_create(name='Breakfast', defaults={'description': 'Daily breakfast for hotel guests', 'price': Decimal('150000.00'), 'service_category': sc1})[0]
s2 = Service.objects.get_or_create(name='Lunch', defaults={'description': 'Lunch served at the hotel restaurant', 'price': Decimal('250000.00'), 'service_category': sc1})[0]
s3 = Service.objects.get_or_create(name='Dinner', defaults={'description': 'Dinner with a selection of local dishes', 'price': Decimal('350000.00'), 'service_category': sc1})[0]
s4 = Service.objects.get_or_create(name='Room Service', defaults={'description': 'Food and drinks delivered to the room', 'price': Decimal('100000.00'), 'service_category': sc1})[0]
s5 = Service.objects.get_or_create(name='Coffee', defaults={'description': 'Freshly brewed coffee', 'price': Decimal('50000.00'), 'service_category': sc1})[0]
s6 = Service.objects.get_or_create(name='Full Body Massage', defaults={'description': 'Relaxing full body massage', 'price': Decimal('500000.00'), 'service_category': sc2})[0]
s7 = Service.objects.get_or_create(name='Facial Treatment', defaults={'description': 'Professional facial skin treatment', 'price': Decimal('350000.00'), 'service_category': sc2})[0]
s8 = Service.objects.get_or_create(name='Sauna', defaults={'description': 'Sauna and relaxation session', 'price': Decimal('200000.00'), 'service_category': sc2})[0]
s9 = Service.objects.get_or_create(name='Gym Access', defaults={'description': 'Access to the hotel fitness center', 'price': Decimal('100000.00'), 'service_category': sc2})[0]
s10 = Service.objects.get_or_create(name='Airport Pickup', defaults={'description': 'Pick-up service from the airport', 'price': Decimal('400000.00'), 'service_category': sc3})[0]
s11 = Service.objects.get_or_create(name='Airport Drop-off', defaults={'description': 'Transfer service to the airport', 'price': Decimal('400000.00'), 'service_category': sc3})[0]
s12 = Service.objects.get_or_create(name='City Tour', defaults={'description': 'Guided tour around the city', 'price': Decimal('800000.00'), 'service_category': sc3})[0]
s13 = Service.objects.get_or_create(name='Regular Laundry', defaults={'description': 'Regular clothes washing service', 'price': Decimal('80000.00'), 'service_category': sc4})[0]
s14 = Service.objects.get_or_create(name='Dry Cleaning', defaults={'description': 'Professional dry cleaning service', 'price': Decimal('150000.00'), 'service_category': sc4})[0]
s15 = Service.objects.get_or_create(name='Express Laundry', defaults={'description': 'Express laundry service', 'price': Decimal('200000.00'), 'service_category': sc4})[0]

# =========================
# 6. HIỂN THỊ KẾT QUẢ
# =========================

print('=== KẾT QUẢ KHỞI TẠO DỮ LIỆU ===')
print('Users:', User.objects.count())
print('Room categories:', RoomCategory.objects.count())
print('Rooms:', Room.objects.count())
print('Service categories:', ServiceCategory.objects.count())
print('Services:', Service.objects.count())

EOF

echo "=== Gom file tĩnh (Static) ==="
python manage.py collectstatic --no-input

echo "=== Khởi động máy chủ Web ==="
exec "$@"
