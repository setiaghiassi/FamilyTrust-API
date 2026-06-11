from django.conf import settings
from django.db import models

# --- MEMBER FUND ---
class MemberFund(models.Model):
    # Each fund is linked to a user (owner)
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="funds")
    title = models.CharField(max_length=200, unique=True)
    # Using DecimalField for money to keep numbers accurate
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.member.username}"


# --- MEMBERSHIP ---
class MembershipPayment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=600.00)
    month = models.DateField()
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.month.strftime('%Y-%m')}"


# --- LOAN ---
class Loan(models.Model):
    fund = models.ForeignKey(MemberFund, on_delete=models.CASCADE, related_name="loans")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loans")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    term_months = models.IntegerField(default=12)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = "Approved" if self.is_approved else "Pending"
        return f"Loan {self.amount} - {self.user.username} ({status})"


# --- INSTALLMENT ---
class Installment(models.Model):
    # Link installment to the specific loan
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="installments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField()
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Installment #{self.id} for Loan #{self.loan.id}"


# --- TRANSACTION ---
class Transaction(models.Model):
    fund = models.ForeignKey(MemberFund, on_delete=models.CASCADE, related_name="transactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    # Define types of money movement
    TRANSACTION_TYPES = [
        ("MEMBERSHIP", "Membership Payment"),
        ("DEPOSIT", "General Deposit"),
        ("LOAN_PAYMENT", "Installment Payment"),
        ("LOAN_DISBURSEMENT", "Loan Received"),
    ]
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        username = self.user.username if self.user else 'System'
        return f"{self.transaction_type} - {self.amount} by {username}"