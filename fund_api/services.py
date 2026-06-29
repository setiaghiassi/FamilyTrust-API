from decimal import Decimal, ROUND_DOWN

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Installment, Loan, MemberFund, MembershipPayment, Transaction


def _membership_fee():
    return Decimal(str(getattr(settings, "MEMBERSHIP_FEE", "600.00")))


def _refresh_balance(fund):
    fund.refresh_from_db(fields=["balance"])
    return fund


@transaction.atomic
def approve_loan(loan):
    if loan.is_approved:
        raise ValidationError({"detail": "Already approved."})

    fund = MemberFund.objects.select_for_update().get(pk=loan.fund_id)
    if fund.balance < loan.amount:
        raise ValidationError({"detail": "Not enough money in the fund."})

    loan.is_approved = True
    loan.save(update_fields=["is_approved"])

    Transaction.objects.create(
        fund=fund,
        user=loan.user,
        amount=loan.amount,
        transaction_type="LOAN_DISBURSEMENT",
        status="APPROVED",
    )
    fund.balance = F("balance") - loan.amount
    fund.save(update_fields=["balance"])

    _create_installments(loan)
    return loan


def _create_installments(loan):
    term = loan.term_months
    base_amount = (loan.amount / term).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    start_date = timezone.now().date()

    installments = []
    for i in range(1, term + 1):
        amount = base_amount if i < term else loan.amount - base_amount * (term - 1)
        installments.append(
            Installment(
                loan=loan,
                amount=amount,
                due_date=start_date + relativedelta(months=i),
            )
        )
    Installment.objects.bulk_create(installments)


@transaction.atomic
def pay_installment(installment, user):
    if installment.is_paid:
        raise ValidationError({"detail": "Already paid."})

    if installment.payment_transactions.filter(status="PENDING").exists():
        raise ValidationError({"detail": "Payment already pending approval."})

    if installment.loan.user_id != user.id and not user.is_staff:
        raise ValidationError({"detail": "You cannot pay this installment."})

    installment.status = "PENDING"
    installment.save(update_fields=["status"])

    payment = Transaction.objects.create(
        fund_id=installment.loan.fund_id,
        user=user,
        installment=installment,
        amount=installment.amount,
        transaction_type="LOAN_PAYMENT",
        status="PENDING",
    )
    return payment


@transaction.atomic
def approve_payment(payment_id):
    payment = (
        Transaction.objects.select_for_update()
        .select_related("installment", "installment__loan")
        .get(pk=payment_id)
    )

    if payment.status != "PENDING":
        raise ValidationError({"detail": "Payment is not pending approval."})

    if payment.transaction_type != "LOAN_PAYMENT" or not payment.installment_id:
        raise ValidationError({"detail": "Invalid payment record."})

    installment = Installment.objects.select_for_update().get(pk=payment.installment_id)
    if installment.is_paid:
        raise ValidationError({"detail": "Installment already paid."})

    fund = MemberFund.objects.select_for_update().get(pk=payment.fund_id)

    payment.status = "APPROVED"
    payment.save(update_fields=["status"])

    installment.is_paid = True
    installment.paid_at = timezone.now()
    installment.status = "APPROVED"
    installment.save(update_fields=["is_paid", "paid_at", "status"])

    fund.balance = F("balance") + payment.amount
    fund.save(update_fields=["balance"])
    return payment


@transaction.atomic
def record_deposit(fund, user, amount):
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValidationError({"amount": "Amount must be more than zero."})

    fund = MemberFund.objects.select_for_update().get(pk=fund.pk)
    Transaction.objects.create(
        fund=fund,
        user=user,
        amount=amount,
        transaction_type="DEPOSIT",
        status="APPROVED",
    )
    fund.balance = F("balance") + amount
    fund.save(update_fields=["balance"])
    return _refresh_balance(fund)


@transaction.atomic
def pay_membership(user, fund):
    fee = _membership_fee()
    today = timezone.now().date()
    month_start = today.replace(day=1)

    if MembershipPayment.objects.filter(
        user=user, month=month_start, is_paid=True
    ).exists():
        raise ValidationError({"detail": "Membership already paid for this month."})

    fund = MemberFund.objects.select_for_update().get(pk=fund.pk)
    if fund.member_id != user.id and not fund.is_shared:
        raise ValidationError({"detail": "You cannot pay membership to this fund."})

    payment, _ = MembershipPayment.objects.get_or_create(
        user=user,
        month=month_start,
        defaults={"amount": fee, "is_paid": False},
    )
    if payment.is_paid:
        raise ValidationError({"detail": "Membership already paid for this month."})

    payment.is_paid = True
    payment.paid_at = timezone.now()
    payment.amount = fee
    payment.save(update_fields=["is_paid", "paid_at", "amount"])

    Transaction.objects.create(
        fund=fund,
        user=user,
        amount=fee,
        transaction_type="MEMBERSHIP",
        status="APPROVED",
    )
    fund.balance = F("balance") + fee
    fund.save(update_fields=["balance"])
    return payment


def membership_paid_this_month(user):
    today = timezone.now().date()
    month_start = today.replace(day=1)
    return MembershipPayment.objects.filter(
        user=user, month=month_start, is_paid=True
    ).exists()


def resolve_membership_fund(user, fund_id=None):
    if fund_id:
        fund = MemberFund.objects.filter(pk=fund_id).first()
        if not fund:
            raise ValidationError({"detail": "Fund not found."})
        if not fund.is_shared and fund.member_id != user.id:
            raise ValidationError({"detail": "You cannot pay membership to this fund."})
        return fund

    shared = MemberFund.objects.filter(is_shared=True).first()
    if shared:
        return shared

    fund = MemberFund.objects.filter(member=user).first()
    if not fund:
        raise ValidationError({"detail": "No fund found. Create a fund first."})
    return fund
