from django.contrib import admin, messages

from . import services
from .models import Installment, Loan, MemberFund, MembershipPayment, Transaction


@admin.register(MemberFund)
class MemberFundAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "member", "balance", "is_shared", "created_at"]
    search_fields = ["title", "member__username"]
    list_filter = ["is_shared", "created_at"]


@admin.register(MembershipPayment)
class MembershipPaymentAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "amount", "month", "is_paid", "paid_at"]
    search_fields = ["user__username"]
    list_filter = ["is_paid", "month"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["id", "fund", "user", "amount", "transaction_type", "timestamp"]
    search_fields = ["fund__title", "user__username"]
    list_filter = ["transaction_type", "timestamp"]


@admin.action(description="Approve selected loans")
def approve_loans(modeladmin, request, queryset):
    approved = 0
    for loan in queryset.filter(is_approved=False):
        try:
            services.approve_loan(loan)
            approved += 1
        except Exception as exc:
            modeladmin.message_user(
                request,
                f"Loan #{loan.id}: {exc}",
                level=messages.ERROR,
            )
    if approved:
        modeladmin.message_user(request, f"{approved} loan(s) approved.", level=messages.SUCCESS)


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "user",
        "fund",
        "amount",
        "term_months",
        "is_approved",
        "created_at",
    ]
    list_filter = ["is_approved"]
    actions = [approve_loans]


@admin.register(Installment)
class InstallmentAdmin(admin.ModelAdmin):
    list_display = ["id", "loan", "amount", "due_date", "is_paid"]
    list_filter = ["is_paid", "due_date"]
