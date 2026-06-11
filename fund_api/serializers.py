from rest_framework import serializers
from .models import Installment, Loan, MemberFund, Transaction

# --- TRANSACTION SERIALIZER ---
class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id", "fund", "user", "amount", "transaction_type", "timestamp"]
        # User and timestamp are set automatically, so they are read-only
        read_only_fields = ["user", "timestamp"]

    def validate(self, data):
        # Validate that the fund has enough money before a loan is given
        fund = data.get("fund")
        amount = data.get("amount")
        t_type = data.get("transaction_type")

        if t_type == "LOAN_DISBURSEMENT" and fund.balance < amount:
            raise serializers.ValidationError({"amount": "Not enough money in the fund!"})
        return data

# --- MEMBER FUND SERIALIZER ---
class MemberFundSerializer(serializers.ModelSerializer):
    # Use read-only field to show the username without needing to change it
    member_username = serializers.ReadOnlyField(source="member.username")

    class Meta:
        model = MemberFund
        fields = ["id", "member", "member_username", "title", "balance", "created_at"]
        # Users shouldn't be able to manually change the balance or member
        read_only_fields = ["member", "balance"]

# --- LOAN SERIALIZER ---
class LoanSerializer(serializers.ModelSerializer):
    user_username = serializers.ReadOnlyField(source="user.username")

    class Meta:
        model = Loan
        fields = ["id", "user", "user_username", "fund", "amount", "term_months", "is_approved", "created_at"]
        # Approval is handled by admins, so it's read-only here
        read_only_fields = ["user", "is_approved", "created_at"]

    def validate(self, data):
        # Ensure the loan amount makes sense
        if data.get("amount", 0) <= 0:
            raise serializers.ValidationError({"amount": "Amount must be more than zero."})
        return data

# --- INSTALLMENT SERIALIZER ---
class InstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Installment
        fields = ["id", "loan", "amount", "due_date", "is_paid", "paid_at"]
        # Payment time is set automatically when the user pays
        read_only_fields = ["paid_at"]