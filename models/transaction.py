#Modèle de transaction : permet à à Python de représenter les opérations financières avant leur enregistrement dans SQLite.
#Comprendre les trois classes
#- TransactionType : définit les quatre catégories d'opérations.
#- TransactionCreate : décrit les informations nécessaires pour créer une transaction.
#- Transaction : représente une transaction déjà enregistrée, avec son identifiant et sa date.
# La règle gt=0 signifie que le montant doit être strictement supérieur à zéro.


from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class TransactionType(str, Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"


class TransactionCreate(BaseModel):
    account_id: int
    transaction_type: TransactionType
    amount: float = Field(..., gt=0)
    currency: str
    description: str | None = None


class Transaction(BaseModel):
    transaction_id: int
    account_id: int
    transaction_type: TransactionType
    amount: float
    currency: str
    description: str | None = None
    created_at: datetime

#Qjout de la classe Transfert
class TransferRequest(BaseModel):
    source_account_id: int
    destination_account_id: int
    amount: float = Field(..., gt=0)

class AccountTransactionRequest(BaseModel):
    account_id: int
    amount: float = Field(..., gt=0)