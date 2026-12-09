import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from database import database_manager as database
from api.transaction_context import TransactionContextModel
from models.predictor import CreditCardFraudTransactionPredictor

load_dotenv()
base_dir = Path(__file__).resolve().parent.parent

api_key_header = APIKeyHeader(name="x-api-key")
predictor = CreditCardFraudTransactionPredictor()

@asynccontextmanager
async def lifespan(app: FastAPI):
    database.create_database()
    yield

app = FastAPI(
    title="API de détection de fraude bancaire",
    description="Cette API estime la probabilité qu'une transaction par carte bancaire soit frauduleuse à partir de son contexte (montant, historique, marchand, appareil, signaux de risque).",
    version="0.0.1",
    openapi_tags=[
        {
            "name": "Détection de fraude",
            "description": "Endpoints de prédiction du risque de fraude sur une transaction"
        }
    ],
    contact={
        "email": "aurelien.clugery@gmail.com",
    }
)

async def verify_api_key(api_key: str = Security(api_key_header)):

    key = os.getenv('API_KEY')

    if not key or api_key != key:
        raise HTTPException(status_code=403)

    return api_key

@app.get(
    "/health",
    summary="Vérifier la santé de l'API",
    description="Permet de vérifier que le serveur de l'API est démarré et répond.",
    responses={
        200: {"description": "Le serveur de l'API fonctionne correctement"},
    }
)
def health_endpoint():
    return {"message": "Alive !"}

@app.post(
    "/predict",
    dependencies=[Depends(verify_api_key)],
    tags=["Détection de fraude"],
    summary="Prédire si une transaction est frauduleuse.",
    description="Reçoit le contexte d'une transaction et renvoie la classe prédite (0 = légitime, 1 = fraude) ainsi que la probabilité de fraude.",
    responses={
        200: {"description": "Prédiction réussie : classe prédite et probabilité de fraude"},
        401: {"description": "Clé API manquante"},
        403: {"description": "Clé API invalide"},
        422: {"description": "Données de transaction invalides (erreur de validation Pydantic)"}
    }
)
def predict_endpoint(application: TransactionContextModel):

    start_time = time.time()
    result = predictor.predict(application)
    end_time = time.time()
    database.save_prediction(application.model_dump(), result['prediction'], result['probability'], end_time - start_time, application.id)

    return result