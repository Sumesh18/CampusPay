# CampusPay — TDD Relay Lab (CM3)

CampusPay is a small student wallet and payment service I built for **TP 3 of the Engineering Tools course at EPITA**. I built it test-first, with **Test-Driven Development** and **pytest**: for every feature, the failing tests were written and committed before the code that makes them pass.

The lab is designed for a team of three students taking turns. I did it on my own, so I played all three roles (A, B and C) and kept the same relay order in the commit history.

## What it does

- **Wallets:** each student has a wallet with a balance in cents and a profile (`standard` or `boursier`). Negative balances and unknown profiles are rejected.
- **Discounts:** boursier students get 20% off; standard students pay full price.
- **Transfers:** money can be moved between wallets. Transfers are atomic: if anything is wrong (not enough money, unknown account, invalid amount), neither balance changes.
- **Payments with notifications:** a payment applies the discount, charges the wallet and sends a notification to an external HTTP API. If the notification fails, the payment is rolled back.

## Project structure

```
campuspay/
├── pyproject.toml
├── src/campuspay/
│   ├── exceptions.py    # custom errors (InsufficientFundsError, etc.)
│   ├── wallet.py        # Wallet model + discount calculation
│   ├── repository.py    # in-memory wallet store + atomic transfers
│   └── service.py       # payments + HTTP notifications
└── tests/
    ├── conftest.py          # shared fixtures: empty_repo, funded_repo
    ├── test_wallet.py       # Cycle 1
    ├── test_repository.py   # Cycle 2
    └── test_service.py      # Cycle 3 (+ Cycle 4 edge cases)
```

## Getting started

The project uses [`uv`](https://docs.astral.sh/uv/) to manage dependencies.

```bash
# install the project and the dev tools (pytest, pytest-cov)
uv sync --extra dev

# run all the tests
uv run pytest

# run the tests with a branch coverage report
uv run pytest --cov=src --cov-branch --cov-report=term-missing
```

The tests never reach the real internet. Every HTTP call is replaced with a fake using pytest's `monkeypatch`, so the suite runs offline in well under a second.

## How it was built

The work is split into cycles. Each cycle has a RED step (write tests that fail) and a GREEN step (write the code that makes them pass):

| Cycle | Focus | Tests (RED) | Code (GREEN) |
| :--- | :--- | :--- | :--- |
| 1 | Wallet model & parametrized discounts | `tests/test_wallet.py` | `src/campuspay/wallet.py` |
| 2 | In-memory store, fixtures & atomic transfers | `tests/conftest.py`, `tests/test_repository.py` | `src/campuspay/repository.py` |
| 3 | External notifications & mocking with `monkeypatch` | `tests/test_service.py` | `src/campuspay/service.py` |
| 4 | Quality gate: extra edge cases & coverage | `tests/test_service.py` | — |

### Commit history

Every step has its own commit, so you can check out any RED commit and watch the tests fail:

| Commit | Step |
| :--- | :--- |
| `aabed65` | chore: initial CampusPay starter kit |
| `fde0077` | test(cycle1): add tests for wallet validation and parametrized discounts |
| `eca670b` | feat(cycle1): implement wallet validation and discount logic |
| `cca1760` | test(cycle2): add repo fixtures and atomic transfer tests |
| `be2ec86` | feat(cycle2): implement WalletRepository in-memory store and transfer |
| `560d80d` | test(cycle3): add mocked notification and payment integration tests |
| `21a137d` | feat(cycle3): implement resilient PaymentService |
| `[sha]` | chore(cycle4): add edge-case tests, reach 100% branch coverage |

## Results

- **36 tests**, all passing
- **100% branch coverage** across `src/campuspay` (the target was 85%)

The full coverage output and the written answers are in the lab report.

## Notes

- The starter kit's network-failure test expected the error message to contain `"unreachable"`, but the specification says the service must raise `"Failed to reach notification gateway"`. I changed the test to match the specification.
- Beyond the tests listed in the lab instructions, I added extra boundary and failure cases: transferring an exact balance, a zero amount, an unknown receiver, a request timeout, an empty API key, and a refund after a failed notification.

## Submission

The repository URL (`https://github.com/sumesh18/campuspay`) was submitted through the `guelmimcq` terminal client.