from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    InstallmentViewSet,
    LoanViewSet,
    MemberFundViewSet,
    TransactionViewSet,
    check_membership_status,
    pay_membership,
    login_view,
)

# --- ROUTER CONFIGURATION ---
# The DefaultRouter automatically creates URLs for our ViewSets (CRUD operations)
router = DefaultRouter()
router.register(r"funds", MemberFundViewSet, basename="fund")
router.register(r"transactions", TransactionViewSet, basename="transaction")
router.register(r"loans", LoanViewSet, basename="loan")
router.register(r"installments", InstallmentViewSet, basename="installment")

# --- URL PATTERNS ---
urlpatterns = [
    # Include all auto-generated URLs from our router
    path("", include(router.urls)),

    # Custom API endpoints that are not part of a standard ViewSet
    path("check-membership-status/", check_membership_status, name="membership-status"),
    path("pay-membership/", pay_membership, name="pay-membership"),

    # Auth endpoint for user login
    path("login/", login_view, name="login"),
]