from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    InstallmentViewSet,
    LoanViewSet,
    LoginView,
    MemberFundViewSet,
    RegisterView,
    TransactionViewSet,
    membership_status,
    pay_membership,
)

router = DefaultRouter()
router.register(r"funds", MemberFundViewSet, basename="fund")
router.register(r"transactions", TransactionViewSet, basename="transaction")
router.register(r"loans", LoanViewSet, basename="loan")
router.register(r"installments", InstallmentViewSet, basename="installment")

urlpatterns = [
    path("", include(router.urls)),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("membership/status/", membership_status, name="membership-status"),
    path("membership/pay/", pay_membership, name="pay-membership"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
