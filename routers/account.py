from fastapi import Request
from fastapi.templating import Jinja2Templates
from repositories.transaction import get_account_transactions


from models.transaction import TransferRequest, AccountTransactionRequest
from services.transaction import transfer, deposit, withdraw

from fastapi import APIRouter, Depends, HTTPException, status
from models.account import AccountCreate
from models.custom import CustomUser

import csv
import io
from fastapi.responses import StreamingResponse


from repositories.account import (
    create_account, 
    get_account_by_id, 
    get_my_accounts,
    remove_account
    )
from auth.user import get_current_user

router = APIRouter(
    tags=["Account Management"],
    prefix="/accounts"
)
templates = Jinja2Templates(directory="templates")



@router.post("/create")
def create_account_endpoint(account: AccountCreate, current_user: CustomUser = Depends(get_current_user)):
    """
    Choose 'savings' or 'checking' as account_type when creating an account."""
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only create accounts for yourself.")
    
    new_account = create_account(account)
    return {"message": "Account created successfully", "data": new_account}

@router.get("/all")
def get_my_accounts_endpoints(current_user: CustomUser = Depends(get_current_user)):
    accounts = get_my_accounts(current_user.user_id)
    return {"message": "Account list", "data": accounts}


@router.get("/{account_id}")
def get_account_by_id_endpoint(account_id: int, current_user: CustomUser = Depends(get_current_user)):
    account = get_account_by_id(account_id)
    
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")
    
    return {"message": "Account retrieved successfully", "data": account}


@router.delete("/{account_id}")
def remove_user_account(account_id: int, current_user: CustomUser = Depends(get_current_user)):
    account = get_account_by_id(account_id)

    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
        
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")

    remove_account(current_user.user_id, account_id)

    return {"message": "Account delete successfully", "data": None}
    

@router.post("/transfer")
def transfer_endpoint(
    request: TransferRequest,
    current_user: CustomUser = Depends(get_current_user)
):
    try:
        return transfer(
            source_account_id=request.source_account_id,
            destination_account_id=request.destination_account_id,
            amount=request.amount,
            user_id=current_user.user_id
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )



@router.post("/deposit")
def deposit_endpoint(
    request: AccountTransactionRequest,
    current_user: CustomUser = Depends(get_current_user)
):
    try:
        return deposit(
            account_id=request.account_id,
            amount=request.amount,
            user_id=current_user.user_id
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

#route pour retraits
@router.post("/withdraw")
def withdraw_endpoint(
    request: AccountTransactionRequest,
    current_user: CustomUser = Depends(get_current_user)
):
    try:
        return withdraw(
            account_id=request.account_id,
            amount=request.amount,
            user_id=current_user.user_id
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )
    

# Route pour afficher le relevé de compte HTML avec filtre
@router.get("/{account_id}/statement")
def account_statement_endpoint(
    request: Request,
    account_id: int,
    transaction_type: str = None, ### permet le type de transaction demandée
    current_user: CustomUser = Depends(get_current_user)
):
    account = get_account_by_id(account_id)

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found"
        )

    if account.user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access your own accounts."
        )

    transactions = get_account_transactions(account_id, transaction_type) ###

    return templates.TemplateResponse(
        request=request,
        name="account_statement.html",
        context={
            "account": account,
            "transactions": transactions,
            "transaction_type": transaction_type ###
        }
    )


# Route pour exporter l'historique des transactions au format CSV
@router.get("/{account_id}/transactions/export")
def export_transactions_csv(
    account_id: int,
    transaction_type: str = None,
    current_user: CustomUser = Depends(get_current_user)
):
    # Vérifier que le compte existe
    account = get_account_by_id(account_id)

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found"
        )

    # Vérifier que le compte appartient à l'utilisateur connecté
    if account.user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access your own accounts."
        )

    # Récupérer les transactions du compte avec le filtre éventuel
    transactions = get_account_transactions(account_id, transaction_type)

    # Créer le fichier CSV
    output = io.StringIO()
    writer = csv.writer(output)

    # Ajouter les en-têtes du tableau
    writer.writerow([
        "ID",
        "Date",
        "Type",
        "Montant",
        "Devise",
        "Description"
    ])

    # Ajouter les transactions dans le fichier CSV
    for transaction in transactions:
        writer.writerow([
            transaction.transaction_id,
            transaction.created_at,
            transaction.transaction_type,
            transaction.amount,
            transaction.currency,
            transaction.description
        ])

    output.seek(0)

    # Envoyer le fichier CSV à télécharger
    return StreamingResponse(
        iter([output.getvalue().encode("utf-8-sig")]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=transactions_compte_{account_id}.csv"
        }
    )