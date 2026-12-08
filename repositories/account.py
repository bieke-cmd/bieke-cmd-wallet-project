from datetime import datetime

from models.account import (
    Account,
    AccountType,
    SavingsAccount,
    CheckingAccount,
    AccountCreate,
)
from dependencies.database import get_db_connection
from dependencies.helpers import OVERDRAFT_LIMIT, INTEREST_RATE


def create_account(account: AccountCreate) -> Account:
    conn = get_db_connection()
    cursor = conn.cursor()

    created_at = datetime.now().isoformat()

    cursor.execute(
        """
        INSERT INTO accounts (
            user_id, account_type, balance, currency, created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            account.user_id,
            account.account_type.value,
            account.balance,
            account.currency,
            created_at,
        ),
    )

    conn.commit()
    account_id = cursor.lastrowid
    conn.close()

    account_data = {
        "account_id": account_id,
        "user_id": account.user_id,
        "account_type": account.account_type,
        "balance": account.balance,
        "currency": account.currency,
        "created_at": datetime.fromisoformat(created_at),
    }

    if account.account_type == AccountType.SAVINGS:
        return SavingsAccount(
            **account_data,
            interest_rate=INTEREST_RATE,
        )

    return CheckingAccount(
        **account_data,
        overdraft_limit=OVERDRAFT_LIMIT,
    )


def get_account_by_id(account_id: int) -> Account | None:
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM accounts WHERE account_id = ?",
        (account_id,),
    )

    account_row = cursor.fetchone()
    conn.close()

    if account_row is None:
        return None

    account_data = {
        "account_id": account_row["account_id"],
        "user_id": account_row["user_id"],
        "account_type": account_row["account_type"],
        "balance": account_row["balance"],
        "currency": account_row["currency"],
        "created_at": datetime.fromisoformat(account_row["created_at"]),
    }

    if account_row["account_type"] == AccountType.SAVINGS:
        return SavingsAccount(
            **account_data,
            interest_rate=INTEREST_RATE,
        )

    return CheckingAccount(
        **account_data,
        overdraft_limit=OVERDRAFT_LIMIT,
    )


def get_my_accounts(user_id: int) -> list[Account]:
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM accounts WHERE user_id = ?",
        (user_id,),
    )

    account_rows = cursor.fetchall()
    conn.close()

    accounts = []

    for account_row in account_rows:
        account_data = {
            "account_id": account_row["account_id"],
            "user_id": account_row["user_id"],
            "account_type": account_row["account_type"],
            "balance": account_row["balance"],
            "currency": account_row["currency"],
            "created_at": datetime.fromisoformat(account_row["created_at"]),
        }

        if account_row["account_type"] == AccountType.SAVINGS:
            accounts.append(
                SavingsAccount(
                    **account_data,
                    interest_rate=INTEREST_RATE,
                )
            )
        else:
            accounts.append(
                CheckingAccount(
                    **account_data,
                    overdraft_limit=OVERDRAFT_LIMIT,
                )
            )

    return accounts


def remove_account(user_id: int, account_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM accounts WHERE account_id = ? AND user_id = ?",
        (account_id, user_id),
    )

    deleted = cursor.rowcount > 0

    conn.commit()
    conn.close()

    return deleted