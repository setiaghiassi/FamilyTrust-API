from django.test import TestCase
from django.db import transaction
from fund_api.models import Member, Loan, Payment
from django.core.exceptions import ValidationError


class FinancialTests(TestCase):
    def setUp(self):
        # Create initial data for testing
        self.member = Member.objects.create(name="Test Member", balance=1000)

    def test_loan_creation(self):
        # Test if the loan is created correctly
        loan = Loan.objects.create(member=self.member, amount=500)
        self.assertEqual(loan.amount, 500)
        self.assertEqual(loan.member.name, "Test Member")

    def test_payment_logic(self):
        # Test payment registration and deduction from the remaining loan amount
        loan = Loan.objects.create(member=self.member, amount=500)
        payment = Payment.objects.create(loan=loan, amount=200)

        loan.refresh_from_db()
        self.assertEqual(loan.remaining_amount, 300)

    def test_transaction_integrity(self):
        # Test if transaction rollback works correctly on failure
        with self.assertRaises(Exception):
            with transaction.atomic():
                loan = Loan.objects.create(member=self.member, amount=500)
                # Force an error to test the transaction rollback
                raise Exception("Forced error for testing transaction")

        # Verify that the loan was not saved in the database due to rollback
        self.assertEqual(Loan.objects.count(), 0)

    def test_insufficient_funds_logic(self):
        # Test validation when payment amount exceeds the remaining loan
        loan = Loan.objects.create(member=self.member, amount=100)
        with self.assertRaises(ValidationError):
            payment = Payment(loan=loan, amount=200)
            payment.full_clean()  # Triggers Django model validation