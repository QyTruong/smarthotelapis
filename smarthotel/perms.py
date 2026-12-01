from rest_framework.permissions import BasePermission

class IsManagerOrReceptionist(BasePermission): 
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            request.user.role in ['MANAGER', 'RECEPTIONIST']
        )

class IsReceptionistOrHousekeeper(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            request.user.role in ['MANAGER', 'RECEPTIONIST', 'HOUSEKEEPER']
        )

class IsOwnerOrAccountant(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.role in ['ACCOUNTANT', 'MANAGER']:
            return True

        return obj.booking.user == request.user

class IsBookingOwnerOrStaff(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.user.role in ['MANAGER', 'RECEPTIONIST']:
            return True

        return obj.user_id == request.user.id and obj.status == 'PENDING'
