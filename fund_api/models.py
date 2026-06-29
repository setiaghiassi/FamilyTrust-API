from django.conf import settings
from django.db import models


class MemberFund(models.Model):
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="funds"
    )
    title = models.CharField(max_length=200, unique=True)
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_shared = models.BooleanField(
        default=False,
        help_text="Shared family fund that receives membership payments.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_shared"],
                condition=models.Q(is_shared=True),
                name="unique_shared_fund",
            )
        ]

    def __str__(self):
        return f"{self.title} - {self.member.username}"


class MembershipPayment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=600.00)
    month = models.DateField(help_text="First day of the membership month.")
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "month"],
                name="unique_membership_per_user_month",
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.month.strftime('%Y-%m')}"


class Loan(models.Model):
    fund = models.ForeignKey(MemberFund, on_delete=models.CASCADE, related_name="loans")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loans"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    term_months = models.IntegerField(default=12)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = "Approved" if self.is_approved else "Pending"
        return f"Loan {self.amount} - {self.user.username} ({status})"


class Installment(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="installments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField()
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="PENDING")

    def __str__(self):
        return f"Installment #{self.id} for Loan #{self.loan.id}"


class Transaction(models.Model):
    TRANSACTION_TYPES = [
        ("MEMBERSHIP", "Membership Payment"),
        ("DEPOSIT", "General Deposit"),
        ("LOAN_PAYMENT", "Installment Payment"),
        ("LOAN_DISBURSEMENT", "Loan Received"),
    ]
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    fund = models.ForeignKey(MemberFund, on_delete=models.CASCADE, related_name="transactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True)
    installment = models.ForeignKey(
        Installment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="payment_transactions",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="PENDING")
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        username = self.user.username if self.user else "System"
        return f"{self.transaction_type} - {self.amount} by {username}"
