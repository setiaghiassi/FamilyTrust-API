from django.contrib import admin
from .models import Installment, Loan, MemberFund, Transaction

# --- MEMBER FUND ADMIN ---
@admin.register(MemberFund)
class MemberFundAdmin(admin.ModelAdmin):
    # Show key fields in the admin list view
    list_display = ["id", "title", "member", "balance", "created_at"]
    # Allow searching by title or the member's username
    search_fields = ["title", "member__username"]
    list_filter = ["created_at"]


# --- TRANSACTION ADMIN ---
@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["id", "fund", "amount", "transaction_type", "timestamp"]
    search_fields = ["fund__title"]
    list_filter = ["transaction_type", "timestamp"]


# --- LOAN ADMIN ---
@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = [
        "id", "user", "fund", "amount",
        "term_months", "is_approved", "created_at"
    ]
    # Filter by approval status to easily manage pending requests
    list_filter = ["is_approved"]


# --- INSTALLMENT ADMIN ---
@admin.register(Installment)
class InstallmentAdmin(admin.ModelAdmin):
    list_display = ["id", "loan", "amount", "due_date", "is_paid"]
    list_filter = ["is_paid", "due_date"]