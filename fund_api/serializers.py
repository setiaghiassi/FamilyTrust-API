from django.contrib.auth.models import User
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Installment, Loan, MemberFund, Transaction


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "password"]

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
        )


class TokenObtainPairWithUserSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["is_admin"] = user.is_staff
        token["username"] = user.username
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["is_admin"] = self.user.is_staff
        data["username"] = self.user.username
        return data


class TransactionSerializer(serializers.ModelSerializer):
    user_username = serializers.ReadOnlyField(source="user.username")
    fund_title = serializers.ReadOnlyField(source="fund.title")

    class Meta:
        model = Transaction
        fields = [
            "id",
            "fund",
            "fund_title",
            "user",
            "user_username",
            "amount",
            "transaction_type",
            "status",
            "timestamp",
        ]
        read_only_fields = fields


class MemberFundSerializer(serializers.ModelSerializer):
    member_username = serializers.ReadOnlyField(source="member.username")

    class Meta:
        model = MemberFund
        fields = [
            "id",
            "member",
            "member_username",
            "title",
            "balance",
            "is_shared",
            "created_at",
        ]
        read_only_fields = ["member", "balance"]

    def validate(self, data):
        if data.get("is_shared") and MemberFund.objects.filter(is_shared=True).exists():
            if not self.instance or not self.instance.is_shared:
                raise serializers.ValidationError(
                    {"is_shared": "A shared fund already exists."}
                )
        return data


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


class LoanSerializer(serializers.ModelSerializer):
    user_username = serializers.ReadOnlyField(source="user.username")
    fund_title = serializers.ReadOnlyField(source="fund.title")
    installments = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = [
            "id",
            "user",
            "user_username",
            "fund",
            "fund_title",
            "amount",
            "term_months",
            "is_approved",
            "created_at",
            "installments",
        ]
        read_only_fields = ["user", "is_approved", "created_at", "installments"]

    def get_installments(self, obj):
        if not obj.is_approved:
            return []
        return InstallmentSerializer(obj.installments.all(), many=True).data

    def validate(self, data):
        if data.get("amount", 0) <= 0:
            raise serializers.ValidationError({"amount": "Amount must be more than zero."})
        if data.get("term_months", 0) <= 0:
            raise serializers.ValidationError({"term_months": "Term must be at least 1 month."})
        return data


class InstallmentSerializer(serializers.ModelSerializer):
    loan_user = serializers.ReadOnlyField(source="loan.user.username")

    class Meta:
        model = Installment
        fields = ["id", "loan", "loan_user", "amount", "due_date", "is_paid", "paid_at", "status"]
        read_only_fields = ["paid_at", "status"]
