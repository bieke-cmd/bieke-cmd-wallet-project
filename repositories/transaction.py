#repository des transactions
#Son rôle sera de faire le lien entre nos modèles Python et la base de données SQLite : enregistrer une transaction et consulter l'historique.
from datetime import datetime

from dependencies.database import get_db_connection
from models.transaction import Transaction, TransactionCreate


def create_transaction(transaction: TransactionCreate) -> Transaction:
    conn = get_db_connection()
    cursor = conn.cursor()

    created_at = datetime.now()

    cursor.execute(
        """
        INSERT INTO transactions (
            account_id,
            transaction_type,
            amount,
            currency,
            description,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            transaction.account_id,
            transaction.transaction_type.value,
            transaction.amount,
            transaction.currency,
            transaction.description,
            created_at.isoformat(),
        ),
    )

    conn.commit()
    transaction_id = cursor.lastrowid
    conn.close()

    return Transaction(
        transaction_id=transaction_id,
        account_id=transaction.account_id,
        transaction_type=transaction.transaction_type,
        amount=transaction.amount,
        currency=transaction.currency,
        description=transaction.description,
        created_at=created_at,
    )


def get_account_transactions(
    account_id: int,
    transaction_type: str = None
) -> list[Transaction]:

    conn = get_db_connection()
    cursor = conn.cursor()

    query = """
        SELECT * FROM transactions
        WHERE account_id = ?
    """
    params = [account_id]

    if transaction_type:
        query += " AND transaction_type = ?"
        params.append(transaction_type)

    query += " ORDER BY created_at DESC"

    cursor.execute(query, params)

    rows = cursor.fetchall()
    conn.close()

    return [
        Transaction(
            transaction_id=row["transaction_id"],
            account_id=row["account_id"],
            transaction_type=row["transaction_type"],
            amount=row["amount"],
            currency=row["currency"],
            description=row["description"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
        for row in rows
    ]