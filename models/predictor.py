import os
from pathlib import Path

import joblib
import pandas as pd

from api.transaction_context import TransactionContextModel

base_dir = Path(__file__).resolve().parent.parent

def build_row(context: TransactionContextModel) -> dict:
    """Construit une ligne d'entrée du modèle à partir du contexte de la transaction."""
    row = {
    "amount_usd": context.amount_usd,
    "hours_since_last_txn": context.hours_since_last_txn,
    "txn_count_last_24h": context.txn_count_last_24h,
    "distance_from_home_km": context.distance_from_home_km,
    "card_age_months": context.card_age_months,
    "customer_age": context.customer_age,
    "account_balance_usd": context.account_balance_usd,
    "cvv_retry_count": context.cvv_retry_count,
    "velocity_score": context.velocity_score,
    "time_of_day_hour": context.time_of_day_hour,
    "day_of_week": context.day_of_week,
    "merchant_risk_score": context.merchant_risk_score,
    "prior_disputes": context.prior_disputes,
    "merchant_category": context.merchant_category,
    "card_type": context.card_type,
    "auth_method": context.auth_method,
    "channel": context.channel,
    "device_type": context.device_type,
    "is_foreign_transaction": context.is_foreign_transaction,
    "is_new_merchant": context.is_new_merchant,
    "used_vpn": context.used_vpn,
    "ip_country_mismatch": context.ip_country_mismatch,
    "billing_shipping_mismatch": context.billing_shipping_mismatch,
    "is_ai_generated_scam_attempt": context.is_ai_generated_scam_attempt,
  }

    return row


def format_data_for_ml_model(context: TransactionContextModel) -> pd.DataFrame:
    """Construit le DataFrame d'entrée du modèle (une seule ligne pour la transaction)."""
    return pd.DataFrame([build_row(context)])


def load_artifact(path: Path):
    """Charge un artefact joblib en vérifiant qu'il existe."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Artefact introuvable : {path}")
    return joblib.load(path)

class CreditCardFraudTransactionPredictor:
    """Charge le modèle de détection de fraude et prédit le risque d'une transaction."""

    def __init__(self, model_name: str = "credit_card_fraud_classificator"):
        model_path = base_dir / "models" / f"{model_name}.joblib"
        self.model = load_artifact(model_path)

    def predict(self, context: TransactionContextModel) -> dict:
        """Prédit si la transaction est frauduleuse et renvoie la classe prédite et la probabilité de fraude."""
        data = format_data_for_ml_model(context)

        prediction = self.model.predict(data)
        probability = self.model.predict_proba(data)

        return {
            "prediction": int(prediction[0]),
            "probability": float(probability[0][1]),
        }
