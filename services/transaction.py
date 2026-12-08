#Ce fichier aura trois responsabilités principales :
#1. Dépôt : augmenter le solde du compte et enregistrer la transaction.
#2. Retrait : vérifier le solde disponible, appliquer la limite de découvert autorisée pour un compte courant, puis enregistrer la transaction.
#3. Sécurité : empêcher un utilisateur d'effectuer des opérations sur le compte d'un autre utilisateur.
#Nous veillerons aussi à ce que la modification du solde et l'enregistrement de la transaction soient effectués dans une même transaction SQLite : ainsi, une erreur ne laissera pas le solde modifié sans historique correspondant.

#DEPOTS
from datetime import datetime
from services.exchange import call_exchange_api
import json
import logging


from dependencies.database import get_db_connection
from models.transaction import TransactionType
from dependencies.helpers import OVERDRAFT_LIMIT #pour le plafond de retrait

logging.basicConfig(
    filename="wallet.log",
    encoding="utf-8",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True # pour réinitialiser la configuration du système de journalisation avant d'appliquer la nouvelle configuration pour wallet.log
)

logging.getLogger("watchfiles").setLevel(logging.WARNING) # Pour éviter le long message de surveillance de fstapi : Filtre les messages ordinaires de WatchFiles

logger = logging.getLogger(__name__)



def deposit(account_id: int, amount: float, user_id: int): # user_id: int pour montrer que le cmpte appqrtient au user connecté
    if amount <= 0:
        raise ValueError("Le montant du dépôt doit être supérieur à zéro.")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
        """
        SELECT * FROM accounts
        WHERE account_id = ? AND user_id = ?
        """,
        (account_id, user_id),
    )


        account = cursor.fetchone()

        if account is None:
            raise ValueError("Compte introuvable.")

        cursor.execute(
            """
            UPDATE accounts
            SET balance = balance + ?
            WHERE account_id = ? AND user_id = ?
            """,
            (amount, account_id, user_id),
        )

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
                account_id,
                TransactionType.DEPOSIT.value,
                amount,
                account["currency"],
                "Dépôt d'argent",
                datetime.now().isoformat(),
            ),
        )

        conn.commit()
        logger.info("Dépôt effectué sur le compte %s", account_id) #cest le messagde de réussite

        return {
            "message": "Dépôt effectué avec succès.",
            "account_id": account_id,
            "amount": amount,
            "currency": account["currency"],
            "new_balance": account["balance"] + amount,
        }

    except Exception:
        logger.exception("Erreur lors de l'opération") #cela journalise les erreurs
        conn.rollback()
        raise

    finally:
        conn.close()

# RETRAITS

def withdraw(account_id: int, amount: float, user_id: int):
    if amount <= 0:
        raise ValueError("Le montant du retrait doit être supérieur à zéro.")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT * FROM accounts
            WHERE account_id = ? AND user_id = ?
            """,
            (account_id, user_id),
        )
        account = cursor.fetchone()

        if account is None:
            raise ValueError("Compte introuvable ou accès non autorisé.")

        new_balance = account["balance"] - amount

        if account["account_type"] == "savings":
            if new_balance < 0:
                raise ValueError("Solde insuffisant.")

        elif account["account_type"] == "checking":
            if new_balance < -OVERDRAFT_LIMIT:
                raise ValueError("Limite de découvert dépassée.")

        else:
            raise ValueError("Type de compte non reconnu.")

        cursor.execute(
            """
            UPDATE accounts
            SET balance = ?
            WHERE account_id = ? AND user_id = ?
            """,
            (new_balance, account_id, user_id),
        )

        cursor.execute(
            """
            INSERT INTO transactions (
                account_id, transaction_type, amount, currency,
                description, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                account_id,
                TransactionType.WITHDRAWAL.value,
                amount,
                account["currency"],
                "Retrait d'argent",
                datetime.now().isoformat(),
            ),
        )

        conn.commit()
        logger.info("Retrait effectué sur le compte %s", account_id) #message de reussite de retrait

        return {
            "message": "Retrait effectué avec succès.",
            "account_id": account_id,
            "amount": amount,
            "currency": account["currency"],
            "new_balance": new_balance,
        }

    except Exception:
        logger.exception("Erreur lors de l'opération") #Journalisation des erreurs de retrqit
        conn.rollback()
        raise

    finally:
        conn.close()




# TRANSFERTS

def transfer(
    source_account_id: int,
    destination_account_id: int,
    amount: float,
    user_id: int
):
    if amount <= 0:
        raise ValueError("Le montant du transfert doit être supérieur à zéro.")

    if source_account_id == destination_account_id:
        raise ValueError("Les deux comptes doivent être différents.")

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT * FROM accounts
            WHERE account_id = ? AND user_id = ?
            """,
            (source_account_id, user_id),
        )
        source = cursor.fetchone()

        cursor.execute(
            """
            SELECT * FROM accounts
            WHERE account_id = ? AND user_id = ?
            """,
            (destination_account_id, user_id),
        )
        destination = cursor.fetchone()

        if source is None or destination is None:
            raise ValueError("Compte introuvable ou accès non autorisé.")

        new_source_balance = source["balance"] - amount

        if source["account_type"] == "savings":
            if new_source_balance < 0:
                raise ValueError("Solde insuffisant sur le compte épargne.")
        elif source["account_type"] == "checking":
            if new_source_balance < -OVERDRAFT_LIMIT:
                raise ValueError("Limite de découvert dépassée.")
        else:
            raise ValueError("Type de compte source non reconnu.")

        # Conversion des devises
        if source["currency"] == destination["currency"]:
            converted_amount = amount
        else:
            try:
                exchange_data = call_exchange_api(source["currency"])
                rate = exchange_data["rates"][destination["currency"]]
            except Exception:
                with open("exchange_rates.json", "r") as file:
                    rates = json.load(file)

                rate = rates[destination["currency"]] / rates[source["currency"]]

            converted_amount = amount * rate

        new_destination_balance = destination["balance"] + converted_amount

        cursor.execute(
            """
            UPDATE accounts
            SET balance = ?
            WHERE account_id = ? AND user_id = ?
            """,
            (new_source_balance, source_account_id, user_id),
        )

        cursor.execute(
            """
            UPDATE accounts
            SET balance = ?
            WHERE account_id = ? AND user_id = ?
            """,
            (new_destination_balance, destination_account_id, user_id),
        )

        now = datetime.now().isoformat()

        cursor.execute(
            """
            INSERT INTO transactions (
                account_id, transaction_type, amount, currency,
                description, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                source_account_id,
                TransactionType.TRANSFER_OUT.value,
                amount,
                source["currency"],
                "Transfert envoyé",
                now,
            ),
        )

        cursor.execute(
            """
            INSERT INTO transactions (
                account_id, transaction_type, amount, currency,
                description, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                destination_account_id,
                TransactionType.TRANSFER_IN.value,
                converted_amount,
                destination["currency"],
                "Transfert reçu",
                now,
            ),
        )

        conn.commit()
        logger.info(
            "Transfert effectué du compte %s vers le compte %s", #message de succès de transfert
            source_account_id,
            destination_account_id
        )

        return {
            "message": "Transfert effectué avec succès.",
            "source_account_id": source_account_id,
            "destination_account_id": destination_account_id,
            "amount_sent": amount,
            "currency_sent": source["currency"],
            "amount_received": converted_amount,
            "currency_received": destination["currency"],
            "new_source_balance": new_source_balance,
            "new_destination_balance": new_destination_balance,
        }

    except Exception:
        logger.exception("Erreur lors de l'opération") #Journalisation des erreurs de transfert ds le ficiher wallet.log
        conn.rollback()
        raise

    finally:
        conn.close()
