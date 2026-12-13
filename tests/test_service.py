"""Cycle 3: Tests for PaymentService, monkeypatching, and external isolation.

Lead Test Engineer: Student C
Lead Implementation Engineer: Student A
"""

import pytest
import requests
from campuspay.exceptions import (
    AccountNotFoundError,
    InsufficientFundsError,
    MissingApiKeyError,
    NotificationFailedError,
)
from campuspay.service import PaymentService


# A dummy HTTP response class to simulate requests.post responses in unit tests
class DummyResponse:
    def __init__(self, status_code: int = 200, json_data: dict = None):
        self.status_code = status_code
        self._json_data = json_data or {"status": "ok"}

    def json(self):
        return self._json_data


def forbid_network(*args, **kwargs):
    """Replacement for requests.post in tests where NO HTTP call may happen."""
    pytest.fail("requests.post was called, but this test must not send a notification")


# ==============================================================================
# Task 3.1: Environment Variable Mocking with monkeypatch.setenv (Student C)
# ==============================================================================

def test_notification_missing_api_key_raises(monkeypatch, empty_repo):
    """Verify that MissingApiKeyError is raised when CAMPUSPAY_API_KEY is not set."""
    monkeypatch.delenv("CAMPUSPAY_API_KEY", raising=False)
    monkeypatch.setattr(requests, "post", forbid_network)
    service = PaymentService(empty_repo)

    with pytest.raises(MissingApiKeyError):
        service.send_payment_notification("alice.epita", 1000, "Coffee")


def test_notification_empty_api_key_raises(monkeypatch, empty_repo):
    """Verify that an empty CAMPUSPAY_API_KEY is treated the same as a missing one."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "")
    monkeypatch.setattr(requests, "post", forbid_network)
    service = PaymentService(empty_repo)

    with pytest.raises(MissingApiKeyError):
        service.send_payment_notification("alice.epita", 1000, "Coffee")


# ==============================================================================
# Task 3.2: HTTP Network Mocking with monkeypatch.setattr (Student C)
# ==============================================================================

def test_notification_success_mocked(monkeypatch, empty_repo):
    """Verify successful notification delivery when requests.post returns HTTP 200.

    CRITICAL RULE: This test MUST NEVER reach out to the real Internet!
    """
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_secret_key_123")
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return DummyResponse(status_code=200)

    monkeypatch.setattr(requests, "post", fake_post)
    service = PaymentService(empty_repo)

    result = service.send_payment_notification("alice.epita", 1500, "Cafeteria lunch")

    assert result is True
    assert len(calls) == 1  # exactly one (fake) HTTP call
    call = calls[0]
    assert call["url"] == PaymentService.DEFAULT_NOTIFICATION_URL
    assert call["headers"]["Authorization"] == "Bearer test_secret_key_123"
    assert call["json"] == {
        "student_id": "alice.epita",
        "amount_cents": 1500,
        "message": "Cafeteria lunch",
    }
    assert call["timeout"] == 5.0


def test_notification_network_failure_handled(monkeypatch, empty_repo):
    """Verify that network outages (ConnectionError) raise NotificationFailedError cleanly."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    def fake_failing_post(url, headers, json, timeout):
        raise requests.exceptions.ConnectionError("DNS failure: host unreachable")

    monkeypatch.setattr(requests, "post", fake_failing_post)
    service = PaymentService(empty_repo)

    with pytest.raises(NotificationFailedError, match="Failed to reach notification gateway") as exc_info:
        service.send_payment_notification("alice.epita", 1500, "Cafeteria lunch")

    # The original network error is kept as the cause (raise ... from err)
    assert isinstance(exc_info.value.__cause__, requests.exceptions.ConnectionError)


def test_notification_timeout_handled(monkeypatch, empty_repo):
    """Verify that a request Timeout is also converted to NotificationFailedError."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    def fake_timeout_post(url, headers, json, timeout):
        raise requests.exceptions.Timeout("Gateway took too long")

    monkeypatch.setattr(requests, "post", fake_timeout_post)
    service = PaymentService(empty_repo)

    with pytest.raises(NotificationFailedError, match="Failed to reach"):
        service.send_payment_notification("alice.epita", 1500, "Cafeteria lunch")


def test_notification_http_500_raises(monkeypatch, empty_repo):
    """Verify that external HTTP server error responses raise NotificationFailedError."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")
    monkeypatch.setattr(requests, "post", lambda *a, **k: DummyResponse(status_code=500))
    service = PaymentService(empty_repo)

    with pytest.raises(NotificationFailedError, match="500"):
        service.send_payment_notification("alice.epita", 500, "Coffee")


# ==============================================================================
# Task 3.3: End-to-End Orchestration: pay_with_discount (Student C)
# ==============================================================================

def test_pay_with_discount_success(monkeypatch, funded_repo):
    """Verify that Alice ('boursier') buys a 10.00€ book, receives 20% discount,

    is charged 8.00€ (800 cents), and notification is triggered!
    """
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")
    sent = []

    def fake_post(url, headers, json, timeout):
        sent.append(json)
        return DummyResponse(status_code=200)

    monkeypatch.setattr(requests, "post", fake_post)
    service = PaymentService(funded_repo)

    charged = service.pay_with_discount("alice.epita", 1000, "Algorithms Book")

    assert charged == 800  # 1000 - 20% = 800
    assert funded_repo.get_wallet("alice.epita").balance_cents == 4200  # 5000 - 800
    assert len(sent) == 1
    assert sent[0]["student_id"] == "alice.epita"
    assert sent[0]["amount_cents"] == 800


def test_pay_standard_profile_pays_full_price(monkeypatch, funded_repo):
    """Verify that Bob ('standard') pays the full price with no discount."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")
    monkeypatch.setattr(requests, "post", lambda *a, **k: DummyResponse(status_code=200))
    service = PaymentService(funded_repo)

    charged = service.pay_with_discount("bob.epita", 1500, "Sandwich")

    assert charged == 1500
    assert funded_repo.get_wallet("bob.epita").balance_cents == 500


def test_pay_with_discount_insufficient_funds_raises(monkeypatch, funded_repo):
    """Verify that Bob (2000 cents) attempting to buy a 50.00€ item raises InsufficientFundsError."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")
    monkeypatch.setattr(requests, "post", forbid_network)  # no notification on failure
    service = PaymentService(funded_repo)

    with pytest.raises(InsufficientFundsError):
        service.pay_with_discount("bob.epita", 5000, "Computer monitor")

    assert funded_repo.get_wallet("bob.epita").balance_cents == 2000


def test_pay_with_discount_notification_failure_refunds(monkeypatch, funded_repo):
    """Verify that if the notification fails, the payment is rolled back (no money lost)."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    def fake_failing_post(url, headers, json, timeout):
        raise requests.exceptions.ConnectionError("Network down")

    monkeypatch.setattr(requests, "post", fake_failing_post)
    service = PaymentService(funded_repo)

    with pytest.raises(NotificationFailedError):
        service.pay_with_discount("alice.epita", 1000, "Algorithms Book")

    assert funded_repo.get_wallet("alice.epita").balance_cents == 5000


# ==============================================================================
# Cycle 4: Extra edge cases (whole team)
# ==============================================================================

def test_pay_unknown_student_raises(monkeypatch, funded_repo):
    """Verify that paying from an unregistered account raises AccountNotFoundError."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")
    monkeypatch.setattr(requests, "post", forbid_network)
    service = PaymentService(funded_repo)

    with pytest.raises(AccountNotFoundError):
        service.pay_with_discount("ghost.user", 1000, "Coffee")


def test_pay_negative_amount_raises(monkeypatch, funded_repo):
    """Verify that a negative price is rejected and no balance changes."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")
    monkeypatch.setattr(requests, "post", forbid_network)
    service = PaymentService(funded_repo)

    with pytest.raises(ValueError, match="negative"):
        service.pay_with_discount("alice.epita", -1000, "Refund trick")

    assert funded_repo.get_wallet("alice.epita").balance_cents == 5000


def test_pay_missing_api_key_refunds(monkeypatch, funded_repo):
    """Verify that a missing API key also rolls the payment back."""
    monkeypatch.delenv("CAMPUSPAY_API_KEY", raising=False)
    monkeypatch.setattr(requests, "post", forbid_network)
    service = PaymentService(funded_repo)

    with pytest.raises(MissingApiKeyError):
        service.pay_with_discount("bob.epita", 1000, "Sandwich")

    assert funded_repo.get_wallet("bob.epita").balance_cents == 2000