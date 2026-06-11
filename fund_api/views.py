import json
from django.db import transaction
from django.db.models import F
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Installment, Loan, MemberFund, Transaction
from .serializers import (
    InstallmentSerializer, LoanSerializer, MemberFundSerializer, TransactionSerializer
)


# --- INDEX VIEW ---
def index_view(request):
    return render(request, 'index.html')


# --- AUTH ---
@csrf_exempt
def register_view(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
        if User.objects.filter(username=username).exists():
            return JsonResponse({'error': 'Username already exists!'}, status=400)
        User.objects.create_user(username=username, password=password)
        return JsonResponse({'message': 'Created!'}, status=201)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


# --- REST VIEWS ---

class TransactionViewSet(viewsets.ModelViewSet):
    queryset = Transaction.objects.all()
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        # Use transaction to keep data safe if errors happen
        with transaction.atomic():
            transaction_obj = serializer.save(user=self.request.user)
            fund = transaction_obj.fund

            # Use F to update balance directly in database, preventing calculation errors
            if transaction_obj.transaction_type in ['DEPOSIT', 'LOAN_PAYMENT', 'MEMBERSHIP']:
                fund.balance = F('balance') + transaction_obj.amount
            elif transaction_obj.transaction_type == 'LOAN_DISBURSEMENT':
                fund.balance = F('balance') - transaction_obj.amount
            fund.save()


class LoanViewSet(viewsets.ModelViewSet):
    serializer_class = LoanSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Only show loans belonging to the current user
        if self.request.user.is_staff:
            return Loan.objects.all()
        return Loan.objects.filter(user=self.request.user)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def approve(self, request, pk=None):
        loan = self.get_object()
        with transaction.atomic():
            if loan.is_approved:
                return Response({"detail": "Already approved."}, status=400)

            loan.is_approved = True
            loan.save()

            # Create transaction and update fund balance atomically
            Transaction.objects.create(fund=loan.fund, user=loan.user,
                                       amount=loan.amount, transaction_type='LOAN_DISBURSEMENT')
            loan.fund.balance = F('balance') - loan.amount
            loan.fund.save()

            # Create all payment dates at once to save time
            installment_amount = loan.amount / loan.term_months
            installments = [
                Installment(loan=loan, amount=installment_amount,
                            due_date=timezone.now().date() + timezone.timedelta(days=30 * i))
                for i in range(1, loan.term_months + 1)
            ]
            Installment.objects.bulk_create(installments)
        return Response({"detail": "Approved and installments generated."})


class InstallmentViewSet(viewsets.ModelViewSet):
    queryset = Installment.objects.all()
    serializer_class = InstallmentSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        installment = self.get_object()
        if installment.is_paid:
            return Response({"detail": "Already paid."}, status=400)

        with transaction.atomic():
            installment.is_paid = True
            installment.paid_at = timezone.now()
            installment.save()

            Transaction.objects.create(fund=installment.loan.fund, user=request.user,
                                       amount=installment.amount, transaction_type='LOAN_PAYMENT')
            fund = installment.loan.fund
            fund.balance = F('balance') + installment.amount
            fund.save()
        return Response({"detail": "Paid successfully."})


class MemberFundViewSet(viewsets.ModelViewSet):
    queryset = MemberFund.objects.all()
    serializer_class = MemberFundSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return MemberFund.objects.filter(member=self.request.user)

    def perform_create(self, serializer):
        serializer.save(member=self.request.user)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@csrf_exempt
def pay_membership(request):
    fund = MemberFund.objects.first()
    if not fund:
        return Response({'error': 'No fund found'}, status=404)

    with transaction.atomic():
        Transaction.objects.create(fund=fund, user=request.user, amount=600, transaction_type='MEMBERSHIP')
        fund.balance = F('balance') + 600
        fund.save()
    return Response({'message': 'Membership paid successfully!'}, status=200)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def load_loans(request):
    loans = Loan.objects.filter(user=request.user)
    serializer = LoanSerializer(loans, many=True)
    return Response(serializer.data)


@csrf_exempt
def check_membership_status(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not logged in'}, status=401)

    today = timezone.now()
    # Check if payment exists for this month quickly
    has_paid = Transaction.objects.filter(
        user=request.user,
        transaction_type='MEMBERSHIP',
        timestamp__year=today.year,
        timestamp__month=today.month
    ).exists()
    return JsonResponse({'has_paid': has_paid})


@csrf_exempt
def login_view(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        user = authenticate(request, username=data.get('username'), password=data.get('password'))
        if user:
            login(request, user)
            return JsonResponse({'message': 'Logged in', 'is_admin': user.is_staff}, status=200)
        return JsonResponse({'error': 'Invalid credentials'}, status=400)
    return JsonResponse({'error': 'Method not allowed'}, status=405)