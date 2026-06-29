import logging

from django.contrib.auth.models import User
from django.shortcuts import render
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Installment, Loan, MemberFund, Transaction
from .serializers import (
    DepositSerializer,
    InstallmentSerializer,
    LoanSerializer,
    MemberFundSerializer,
    RegisterSerializer,
    TokenObtainPairWithUserSerializer,
    TransactionSerializer,
)
from . import services

financial_logger = logging.getLogger("fund_api.financial")


def index_view(request):
    return render(request, "index.html")


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer


class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = TokenObtainPairWithUserSerializer


class TransactionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Transaction.objects.select_related("fund", "user").order_by("-timestamp")
        return Transaction.objects.filter(user=self.request.user).select_related(
            "fund", "user"
        ).order_by("-timestamp")


class MemberFundViewSet(viewsets.ModelViewSet):
    serializer_class = MemberFundSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return MemberFund.objects.select_related("member").order_by("-created_at")
        return MemberFund.objects.filter(member=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(member=self.request.user)

    @action(detail=True, methods=["post"])
    def deposit(self, request, pk=None):
        fund = self.get_object()
        if fund.member_id != request.user.id and not request.user.is_staff:
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)

        serializer = DepositSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fund = services.record_deposit(fund, request.user, serializer.validated_data["amount"])
        financial_logger.info(
            "Deposit of %s to fund %s by user %s",
            serializer.validated_data["amount"],
            fund.id,
            request.user.username,
        )
        return Response(MemberFundSerializer(fund).data)


class LoanViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = LoanSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Loan.objects.select_related("fund", "user").prefetch_related("installments")
        if self.request.user.is_staff:
            return qs.order_by("-created_at")
        return qs.filter(user=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        fund = serializer.validated_data["fund"]
        if fund.member_id != self.request.user.id:
            raise ValidationError({"fund": "You can only request loans from your own fund."})
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def approve(self, request, pk=None):
        loan = self.get_object()
        try:
            services.approve_loan(loan)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)

        financial_logger.info(
            "Loan %s approved for user %s, amount %s",
            loan.id,
            loan.user.username,
            loan.amount,
        )
        loan.refresh_from_db()
        return Response(LoanSerializer(loan).data)


class InstallmentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = InstallmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Installment.objects.select_related("loan", "loan__user", "loan__fund")
        if self.request.user.is_staff:
            return qs.order_by("due_date")
        return qs.filter(loan__user=self.request.user).order_by("due_date")

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        installment = self.get_object()
        try:
            payment = services.pay_installment(installment, request.user)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)

        financial_logger.info(
            "Installment %s payment requested by user %s, amount %s",
            installment.id,
            request.user.username,
            installment.amount,
        )
        installment.refresh_from_db()
        return Response(
            {
                "installment": InstallmentSerializer(installment).data,
                "payment_id": payment.id,
                "status": payment.status,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def approve(self, request, pk=None):
        installment = self.get_object()
        payment = (
            Transaction.objects.filter(
                installment=installment,
                transaction_type="LOAN_PAYMENT",
                status="PENDING",
            )
            .order_by("-timestamp")
            .first()
        )
        if not payment:
            return Response(
                {"detail": "No pending payment found for this installment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            services.approve_payment(payment.id)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)

        financial_logger.info(
            "Installment %s payment approved by admin %s, amount %s",
            installment.id,
            request.user.username,
            installment.amount,
        )
        installment.refresh_from_db()
        return Response(InstallmentSerializer(installment).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def pay_membership(request):
    fund_id = request.data.get("fund_id")
    try:
        fund = services.resolve_membership_fund(request.user, fund_id)
        services.pay_membership(request.user, fund)
    except ValidationError as exc:
        return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)

    financial_logger.info(
        "Membership paid by user %s to fund %s",
        request.user.username,
        fund.id,
    )
    return Response({"message": "Membership paid successfully."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def membership_status(request):
    return Response({"has_paid": services.membership_paid_this_month(request.user)})
