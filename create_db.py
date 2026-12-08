#script de création de la base de données
from dependencies.database import initialize_database

if __name__ == "__main__":
    initialize_database()
    print("Base de données créée avec succès.")