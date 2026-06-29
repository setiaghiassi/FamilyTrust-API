from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from fund_api.models import Installment, Loan, MemberFund, MembershipPayment, Transaction
from fund_api import services


class ServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="member1", password="testpass123")
        self.admin = User.objects.create_superuser(username="admin", password="adminpass123")
        self.fund = MemberFund.objects.create(
            member=self.user, title="Family Fund", balance=Decimal("5000.00"), is_shared=True
        )

    def test_approve_loan_creates_installments_and_deducts_balance(self):
        loan = Loan.objects.create(
            fund=self.fund, user=self.user, amount=Decimal("1200.00"), term_months=3
        )
        services.approve_loan(loan)

        loan.refresh_from_db()
        self.fund.refresh_from_db()
        self.assertTrue(loan.is_approved)
        self.assertEqual(self.fund.balance, Decimal("3800.00"))
        self.assertEqual(loan.installments.count(), 3)
        total = sum(i.amount for i in loan.installments.all())
        self.assertEqual(total, Decimal("1200.00"))

    def test_approve_loan_insufficient_funds(self):
        loan = Loan.objects.create(
            fund=self.fund, user=self.user, amount=Decimal("10000.00"), term_months=12
        )
        with self.assertRaises(Exception):
            services.approve_loan(loan)
        self.assertFalse(Loan.objects.get(pk=loan.pk).is_approved)

    def test_pay_installment_requires_approval(self):
        loan = Loan.objects.create(
            fund=self.fund, user=self.user, amount=Decimal("300.00"), term_months=3
        )
        services.approve_loan(loan)
        installment = loan.installments.first()
        balance_before = MemberFund.objects.get(pk=self.fund.pk).balance

        payment = services.pay_installment(installment, self.user)
        self.fund.refresh_from_db()
        installment.refresh_from_db()

        self.assertFalse(installment.is_paid)
        self.assertEqual(installment.status, "PENDING")
        self.assertEqual(payment.status, "PENDING")
        self.assertEqual(self.fund.balance, balance_before)

        services.approve_payment(payment.id)
        self.fund.refresh_from_db()
        installment.refresh_from_db()

        self.assertTrue(installment.is_paid)
        self.assertEqual(installment.status, "APPROVED")
        self.assertEqual(self.fund.balance, balance_before + installment.amount)

    def test_membership_duplicate_blocked(self):
        services.pay_membership(self.user, self.fund)
        with self.assertRaises(Exception):
            services.pay_membership(self.user, self.fund)
        self.assertEqual(MembershipPayment.objects.filter(user=self.user, is_paid=True).count(), 1)

    def test_transaction_rollback_on_failure(self):
        initial_count = Loan.objects.count()
        try:
            from django.db import transaction

            with transaction.atomic():
                Loan.objects.create(
                    fund=self.fund, user=self.user, amount=Decimal("100.00"), term_months=1
                )
                raise RuntimeError("forced rollback")
        except RuntimeError:
            pass
        self.assertEqual(Loan.objects.count(), initial_count)


class APITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="apiuser", password="testpass123")
        self.admin = User.objects.create_superuser(username="apiadmin", password="adminpass123")
        self.other = User.objects.create_user(username="other", password="otherpass123")
        self.fund = MemberFund.objects.create(
            member=self.user, title="API Fund", balance=Decimal("3000.00"), is_shared=True
        )
        self.other_fund = MemberFund.objects.create(
            member=self.other, title="Other Fund", balance=Decimal("1000.00")
        )

    def _auth(self, user):
        token = RefreshToken.for_user(user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_register_and_login(self):
        res = self.client.post(
            reverse("register"),
            {"username": "newuser", "password": "newpass123"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        res = self.client.post(
            reverse("login"),
            {"username": "newuser", "password": "newpass123"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)

    def test_user_only_sees_own_installments(self):
        loan = Loan.objects.create(
            fund=self.fund, user=self.user, amount=Decimal("600.00"), term_months=2, is_approved=True
        )
        Installment.objects.create(loan=loan, amount=Decimal("300.00"), due_date="2026-07-01")
        other_loan = Loan.objects.create(
            fund=self.other_fund, user=self.other, amount=Decimal("200.00"), term_months=1, is_approved=True
        )
        Installment.objects.create(loan=other_loan, amount=Decimal("200.00"), due_date="2026-07-01")

        self._auth(self.user)
        res = self.client.get(reverse("installment-list"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["loan"] for item in res.data["results"]]
        self.assertIn(loan.id, ids)
        self.assertNotIn(other_loan.id, ids)

    def test_cannot_create_transaction_directly(self):
        self._auth(self.user)
        res = self.client.post(
            reverse("transaction-list"),
            {
                "fund": self.fund.id,
                "amount": "999.00",
                "transaction_type": "DEPOSIT",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_deposit_via_fund_action(self):
        self._auth(self.user)
        res = self.client.post(
            reverse("fund-deposit", kwargs={"pk": self.fund.pk}),
            {"amount": "250.00"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.fund.refresh_from_db()
        self.assertEqual(self.fund.balance, Decimal("3250.00"))

    def test_admin_can_approve_loan(self):
        loan = Loan.objects.create(
            fund=self.fund, user=self.user, amount=Decimal("600.00"), term_months=2
        )
        self._auth(self.admin)
        res = self.client.post(reverse("loan-approve", kwargs={"pk": loan.pk}))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        loan.refresh_from_db()
        self.assertTrue(loan.is_approved)

    def test_membership_status_and_pay(self):
        self._auth(self.user)
        res = self.client.get(reverse("membership-status"))
        self.assertFalse(res.data["has_paid"])

        res = self.client.post(reverse("pay-membership"), {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        res = self.client.get(reverse("membership-status"))
        self.assertTrue(res.data["has_paid"])

        res = self.client.post(reverse("pay-membership"), {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
