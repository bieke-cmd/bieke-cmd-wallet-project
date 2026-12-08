from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum

class AccountType(str, Enum):
    SAVINGS = "savings"
    CHECKING = "checking"

#Nous ajoutons la de devise (currency: str = "XOF")
class AccountCreate(BaseModel):
    user_id: int
    account_type: AccountType = AccountType.SAVINGS
    balance: float = Field(..., ge=0, description="Initial balance of the account")
    currency: str = "XOF"


#Pour que chaque compte concerve sa devise (currency: str). Les classes SavingsAccount et CheckingAccount hériteront automatiquement de ce nouveau champ.
class Account(BaseModel):
    account_id: int
    user_id: int
    account_type: AccountType
    balance: float
    currency: str
    created_at: datetime

    class Config:
        # orm_mode = True
        from_attributes = True


class SavingsAccount(Account):
    interest_rate: float

    class Config:
        # orm_mode = True
        from_attributes = True

class CheckingAccount(Account):
    overdraft_limit: float

    class Config:
        # orm_mode = True
        from_attributes = True

#models/account.py définit les différents types de comptes et leurs caractéristiques.
#création de la table transactions dans SQLite
