import json
import os
from pathlib import Path

import pandas as pd
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from api.main import app

load_dotenv()

client = TestClient(app)
headers = {"x-api-key": os.getenv('API_KEY')}

base_dir = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def transactions():
    """Charge une seule fois les transactions de test (sans la cible)."""
    return pd.read_csv(base_dir / 'data/raw/test.csv')


@pytest.fixture
def get_random_context(transactions):
    """Renvoie une transaction tirée au hasard, au format JSON attendu par l'API."""
    row = transactions.sample(1)

    # to_json convertit les types numpy (int64, bool_) en types JSON natifs
    return json.loads(row.to_json(orient="records"))[0]


class TestApi:
    def test_health(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"message": "Alive !"}

    def test_predict_without_api_key(self, get_random_context):
        response = client.post("/predict", json=get_random_context)
        assert response.status_code == 401

    def test_predict_with_wrong_api_key(self, get_random_context):
        response = client.post("/predict", json=get_random_context, headers={"x-api-key": "foo"})
        assert response.status_code == 403
        assert response.json() == {"detail": "Forbidden"}

    def test_predict(self, get_random_context):
        response = client.post("/predict", json=get_random_context, headers=headers)

        assert response.status_code == 200

        result = response.json()
        assert result.keys() == {"prediction", "probability", "threshold"}
        assert result["prediction"] in (0, 1)
        assert 0 <= result["probability"] <= 1
        assert 0 < result["threshold"] < 1

    def test_predict_applies_business_threshold(self, get_random_context):
        """La classe prédite doit découler du seuil métier des métadonnées, pas du seuil par défaut de 0.5."""
        with open(base_dir / 'models/credit_card_fraud_classificator_metadata.json', encoding='utf-8') as f:
            expected_threshold = json.load(f)['threshold']

        response = client.post("/predict", json=get_random_context, headers=headers)
        result = response.json()

        assert result["threshold"] == expected_threshold
        assert result["prediction"] == int(result["probability"] >= expected_threshold)

    def test_predict_without_id(self, get_random_context):
        """L'id est optionnel : il n'est pas utilisé par le modèle."""
        random_context = get_random_context
        del random_context['id']

        response = client.post("/predict", json=random_context, headers=headers)

        assert response.status_code == 200

    def test_predict_with_missing_fields(self, get_random_context):
        random_context = get_random_context
        del random_context['amount_usd']

        response = client.post("/predict", json=random_context, headers=headers)

        assert response.status_code == 422

    def test_predict_with_unknown_category(self, get_random_context):
        random_context = get_random_context
        random_context['merchant_category'] = "Casino"

        response = client.post("/predict", json=random_context, headers=headers)

        assert response.status_code == 422

    @pytest.mark.parametrize("field", ["account_balance_usd", "hours_since_last_txn", "card_age_months"])
    def test_predict_with_zero_denominator(self, get_random_context, field):
        """Ces champs servent de dénominateur dans les features : 0 doit être refusé."""
        random_context = get_random_context
        random_context[field] = 0

        response = client.post("/predict", json=random_context, headers=headers)

        assert response.status_code == 422

    @pytest.mark.parametrize("field, value", [("time_of_day_hour", 24), ("day_of_week", 7), ("merchant_risk_score", 101)])
    def test_predict_with_out_of_range_values(self, get_random_context, field, value):
        random_context = get_random_context
        random_context[field] = value

        response = client.post("/predict", json=random_context, headers=headers)

        assert response.status_code == 422
