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
