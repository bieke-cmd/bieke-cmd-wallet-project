
import sqlite3
import pytest

import services.transaction as transaction_service


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_wallet.db"

    def get_test_connection():
        conn = sqlite3.connect(db_path)
        conn.row_factory = lambda cursor, row: {
            col[0]: row[idx]
            for idx, col in enumerate(cursor.description)
        }
        return conn

    conn = get_test_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE accounts (
            account_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            account_type TEXT NOT NULL,
            balance REAL NOT NULL,
            currency TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE transactions (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            transaction_type TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.executemany("""
        INSERT INTO accounts
        (account_id, user_id, account_type, balance, currency)
        VALUES (?, ?, ?, ?, ?)
    """, [
        (1, 10, "savings", 100, "XOF"),
        (2, 10, "checking", 50, "XOF"),
        (3, 20, "savings", 100, "XOF")
    ])

    conn.commit()
    conn.close()

    monkeypatch.setattr(
        transaction_service,
        "get_db_connection",
        get_test_connection
    )

    return get_test_connection


def test_deposit_success(test_db):
    result = transaction_service.deposit(1, 50, 10)

    assert result["new_balance"] == 150


def test_deposit_invalid_amount():
    with pytest.raises(ValueError):
        transaction_service.deposit(1, 0, 10)


def test_withdraw_insufficient_balance(test_db):
    with pytest.raises(ValueError):
        transaction_service.withdraw(1, 150, 10)


def test_withdraw_checking_account(test_db):
    result = transaction_service.withdraw(2, 30, 10)

    assert result["new_balance"] == 20


def test_transfer_success(test_db):
    result = transaction_service.transfer(1, 2, 30, 10)

    assert result["new_source_balance"] == 70
    assert result["new_destination_balance"] == 80


def test_transfer_unauthorized_account(test_db):
    with pytest.raises(ValueError):
        transaction_service.transfer(1, 3, 30, 10)


def test_transfer_same_account():
    with pytest.raises(ValueError):
        transaction_service.transfer(1, 1, 30, 10)
