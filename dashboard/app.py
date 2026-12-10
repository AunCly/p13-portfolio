"""Dashboard Streamlit : front-end de l'API de détection de fraude bancaire.

Aucune logique de Machine Learning ici : l'application interroge l'API FastAPI
et affiche ses réponses, ainsi que les rapports de drift produits par le notebook
notebooks/drift_analysis.ipynb.
"""
import json
import os
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.getenv("API_KEY", "")
TIMEOUT_SECONDS = 30

# Transactions réelles utilisées pour pré-remplir le formulaire (optionnel)
SAMPLE_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "test.csv"

# Rapports de drift générés par notebooks/drift_analysis.ipynb
DRIFT_REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports" / "drift"
DRIFT_SOURCES = {
    "api": "Appels réels à l'API",
    "simulation": "Simulation sans drift (test.csv inchangé)",
    "drift_simulation": "Simulation avec drift (test.csv modifié)",
}

# Valeurs acceptées par l'API (identiques aux Literal de TransactionContextModel)
CATEGORIES = {
    "merchant_category": {
        "label": "Catégorie du marchand",
        "options": [
            "Fuel", "Travel", "Gaming", "Streaming", "Groceries", "Electronics",
            "Online Retail", "Utilities", "Healthcare", "Restaurants",
            "Crypto Exchange", "Gift Cards",
        ],
    },
    "card_type": {"label": "Type de carte", "options": ["Visa", "RuPay", "Mastercard", "Amex", "Discover"]},
    "auth_method": {
        "label": "Méthode d'authentification",
        "options": ["OTP", "PIN", "No Authentication", "Biometric", "3D Secure"],
    },
    "channel": {"label": "Canal", "options": ["Online", "Contactless", "In-App", "POS", "ATM"]},
    "device_type": {
        "label": "Appareil",
        "options": [
            "iPhone", "Android Phone", "Mac", "Windows PC", "Tablet",
            "ATM Machine", "POS Terminal", "Smart Watch",
        ],
    },
}

# Variables numériques : bornes cohérentes avec l'API, valeur par défaut = médiane du jeu de test
NUMERICS = {
    "Transaction": {
        "amount_usd": {"label": "Montant (USD)", "min": 0.01, "max": None, "default": 27.28, "step": 1.0},
        "account_balance_usd": {"label": "Solde du compte (USD)", "min": 0.01, "max": None, "default": 1388.54, "step": 10.0},
        "time_of_day_hour": {"label": "Heure (0-23)", "min": 0, "max": 23, "default": 12, "step": 1, "widget": "slider"},
        "day_of_week": {"label": "Jour de la semaine (0-6)", "min": 0, "max": 6, "default": 3, "step": 1, "widget": "slider"},
        "distance_from_home_km": {"label": "Distance du domicile (km)", "min": 0.0, "max": None, "default": 10.27, "step": 1.0},
        "merchant_risk_score": {"label": "Score de risque du marchand (0-100)", "min": 0.0, "max": 100.0, "default": 34.2, "step": 0.1, "widget": "slider"},
    },
    "Historique du client": {
        "hours_since_last_txn": {"label": "Heures depuis la dernière transaction", "min": 0.01, "max": None, "default": 4.72, "step": 0.5},
        "txn_count_last_24h": {"label": "Transactions sur les dernières 24h", "min": 0, "max": None, "default": 3, "step": 1},
        "velocity_score": {"label": "Score de vélocité", "min": 0.0, "max": None, "default": 18.7, "step": 0.1},
        "cvv_retry_count": {"label": "Tentatives de CVV", "min": 0, "max": None, "default": 0, "step": 1},
        "prior_disputes": {"label": "Litiges antérieurs", "min": 0, "max": None, "default": 0, "step": 1},
        "card_age_months": {"label": "Ancienneté de la carte (mois)", "min": 1, "max": None, "default": 47, "step": 1},
        "customer_age": {"label": "Âge du client", "min": 18, "max": 120, "default": 52, "step": 1},
    },
}

FLAGS = {
    "is_foreign_transaction": "Transaction à l'étranger",
    "is_new_merchant": "Nouveau marchand",
    "used_vpn": "Utilisation d'un VPN",
    "ip_country_mismatch": "Pays de l'IP différent",
    "billing_shipping_mismatch": "Adresses de facturation et livraison différentes",
    "is_ai_generated_scam_attempt": "Tentative d'arnaque générée par IA",
}


# Nombre de colonnes du formulaire (la page est en mise en page large)
FORM_COLUMNS = 3

# Clés des widgets du formulaire, à conserver quand on change de page
FORM_KEYS = [*CATEGORIES, *FLAGS, *(name for group in NUMERICS.values() for name in group)]


class ApiError(Exception):
    """Erreur lisible renvoyée par l'appel à l'API."""


def call_api(method: str, endpoint: str, payload: dict | None = None) -> dict:
    """Appelle l'API et transforme les erreurs techniques en messages compréhensibles."""
    try:
        response = requests.request(
            method,
            f"{API_URL}{endpoint}",
            json=payload,
            headers={"x-api-key": API_KEY},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.ConnectionError:
        raise ApiError(f"Impossible de joindre l'API ({API_URL}). Est-elle démarrée ?")
    except requests.Timeout:
        raise ApiError(f"L'API n'a pas répondu en moins de {TIMEOUT_SECONDS} secondes.")

    if response.status_code in (401, 403):
        raise ApiError("Clé API absente ou refusée : vérifiez la variable API_KEY dans le fichier .env.")
    if response.status_code == 422:
        raise ApiError(f"Données refusées par l'API : {response.json().get('detail')}")
    if not response.ok:
        raise ApiError(f"Erreur de l'API (code {response.status_code}).")

    return response.json()


def api_is_alive() -> bool:
    try:
        requests.get(f"{API_URL}/health", timeout=5).raise_for_status()
        return True
    except requests.RequestException:
        return False


@st.cache_data(show_spinner="Chargement des transactions d'exemple…")
def load_sample_transactions() -> pd.DataFrame | None:
    if not SAMPLE_PATH.exists():
        return None
    return pd.read_csv(SAMPLE_PATH)


def init_defaults() -> None:
    """Initialise les valeurs du formulaire au premier affichage."""
    for name, config in CATEGORIES.items():
        st.session_state.setdefault(name, config["options"][0])
    for group in NUMERICS.values():
        for name, config in group.items():
            st.session_state.setdefault(name, config["default"])
    for name in FLAGS:
        st.session_state.setdefault(name, False)


def fill_with_random_transaction() -> None:
    """Callback : remplace les valeurs du formulaire par une transaction tirée au hasard."""
    sample = load_sample_transactions()
    # to_json convertit les types numpy en types Python natifs
    row = json.loads(sample.sample(1).to_json(orient="records"))[0]
    for group in NUMERICS.values():
        for name, config in group.items():
            # Le widget attend le même type (int ou float) que sa valeur par défaut
            st.session_state[name] = type(config["default"])(row[name])
    for name in [*CATEGORIES, *FLAGS]:
        st.session_state[name] = row[name]
    st.session_state["sample_id"] = row["id"]


def numeric_input(name: str, config: dict):
    common = {"label": config["label"], "min_value": config["min"], "step": config["step"], "key": name}
    if config.get("widget") == "slider":
        return st.slider(max_value=config["max"], **common)
    return st.number_input(max_value=config["max"], **common)


def transaction_form() -> dict | None:
    """Affiche le formulaire et renvoie la transaction saisie lorsqu'il est soumis."""
    with st.form("transaction"):
        st.subheader("Marchand et carte")
        columns = st.columns(FORM_COLUMNS)
        for index, (name, config) in enumerate(CATEGORIES.items()):
            with columns[index % FORM_COLUMNS]:
                st.selectbox(config["label"], config["options"], key=name)

        for title, group in NUMERICS.items():
            st.subheader(title)
            columns = st.columns(FORM_COLUMNS)
            for index, (name, config) in enumerate(group.items()):
                with columns[index % FORM_COLUMNS]:
                    numeric_input(name, config)

        st.subheader("Signaux de risque")
        columns = st.columns(FORM_COLUMNS)
        for index, (name, label) in enumerate(FLAGS.items()):
            with columns[index % FORM_COLUMNS]:
                st.checkbox(label, key=name)

        submitted = st.form_submit_button("Analyser la transaction", type="primary", width="stretch")

    if not submitted:
        return None

    return {name: st.session_state[name] for name in FORM_KEYS}


def show_prediction(result: dict) -> None:
    probability = result["probability"]

    if result["prediction"] == 1:
        st.error("Transaction suspecte : à vérifier", icon="🚨")
    else:
        st.success("Transaction jugée légitime", icon="✅")

    st.metric("Probabilité de fraude", f"{probability:.1%}".replace(".", ","))
    st.progress(probability)

    threshold = result.get("threshold")
    if threshold is not None:
        st.caption(f"Seuil d'alerte : {threshold:.0%} (choisi pour minimiser le coût total de la fraude)")


def prediction_page() -> None:
    st.title("Prédiction")
    st.caption("Renseignez le contexte d'une transaction par carte pour estimer son risque de fraude.")

    if load_sample_transactions() is not None:
        with st.sidebar:
            st.header("Exemple")
            st.button(
                "Charger une transaction aléatoire",
                on_click=fill_with_random_transaction,
                width="stretch",
                help="Pré-remplit le formulaire avec une transaction du jeu de test.",
            )
            if "sample_id" in st.session_state:
                st.caption(f"Transaction chargée : n° {st.session_state['sample_id']}")

    init_defaults()
    form_column, result_column = st.columns([3, 1], gap="large")

    with form_column:
        payload = transaction_form()

    with result_column:
        st.subheader("Résultat")
        if payload is not None:
            try:
                with st.spinner("Interrogation de l'API…"):
                    result = call_api("POST", "/predict", payload)
                st.session_state["last"] = {"payload": payload, "result": result}
            except ApiError as error:
                st.error(str(error))

        # Le dernier résultat reste affiché après les interactions suivantes
        last = st.session_state.get("last")
        if last:
            show_prediction(last["result"])
        else:
            st.info("Remplissez le formulaire puis cliquez sur « Analyser la transaction ».")


def load_drift_summaries() -> dict[str, dict]:
    """Lit les résumés JSON disponibles, indexés par source (relus à chaque affichage)."""
    summaries = {}
    for path in sorted(DRIFT_REPORTS_DIR.glob("drift_summary_*.json")):
        summary = json.loads(path.read_text(encoding="utf-8"))
        summaries[summary["source"]] = summary
    return summaries


def drift_scores_chart(columns: pd.DataFrame) -> alt.Chart:
    """Score de drift de chaque colonne, coloré selon que le seuil est dépassé ou non."""
    bars = alt.Chart(columns).mark_bar().encode(
        x=alt.X("score:Q", title="Score de drift"),
        y=alt.Y("column:N", sort="-x", title=None),
        color=alt.Color(
            "statut:N",
            scale=alt.Scale(domain=["Drift", "Stable"], range=["#d62728", "#9e9e9e"]),
            legend=alt.Legend(title=None, orient="bottom"),
        ),
        tooltip=[
            alt.Tooltip("column:N", title="Colonne"),
            alt.Tooltip("method:N", title="Méthode"),
            alt.Tooltip("score:Q", title="Score", format=".3f"),
            alt.Tooltip("threshold:Q", title="Seuil"),
        ],
    )
    # Seuil de chaque colonne (souvent 0,1 pour toutes)
    thresholds = alt.Chart(columns).mark_tick(color="black", thickness=2).encode(
        x="threshold:Q",
        y=alt.Y("column:N", sort=alt.EncodingSortField("score", order="descending")),
    )
    return (bars + thresholds).properties(height=alt.Step(18))


def drift_page() -> None:
    st.title("Suivi du drift")
    st.caption(
        "Comparaison des transactions reçues en production aux données d'entraînement (Evidently). "
        "Les rapports sont générés par le notebook drift_analysis."
    )

    summaries = load_drift_summaries()
    if not summaries:
        st.info(
            f"Aucun rapport de drift trouvé dans {DRIFT_REPORTS_DIR}. "
            "Exécutez le notebook notebooks/drift_analysis.ipynb pour les générer."
        )
        return

    source = st.selectbox(
        "Données analysées",
        list(summaries),
        format_func=lambda name: DRIFT_SOURCES.get(name, name),
        width=450,
    )
    summary = summaries[source]

    st.caption(
        f"Rapport généré le {summary['generated_at'].replace('T', ' à ')} · "
        f"{summary['current_rows']:,} transactions analysées du {summary['period_start']} au {summary['period_end']} · "
        f"référence : {summary['reference_rows']:,} transactions d'entraînement".replace(",", " ")
    )

    # Verdict global
    if summary["dataset_drift"]:
        st.error("Drift du jeu de données détecté : un réentraînement du modèle est à envisager.", icon="🚨")
    elif summary["prediction_drift"] or summary["drifted_columns"] > 0:
        st.warning(
            "Drift détecté sur une partie des variables : à surveiller, le seuil global n'est pas atteint.",
            icon="⚠️",
        )
    else:
        st.success("Aucun drift détecté : les données sont comparables à celles de l'entraînement.", icon="✅")

    col0, col1, col2, col3 = st.columns(4, border=True)
    col0.metric("Transactions analysées", f"{summary['current_rows']:,}".replace(",", " "))
    col1.metric("Colonnes en drift", f"{summary['drifted_columns']} / {summary['total_columns']}")
    col2.metric(
        "Part de colonnes en drift",
        f"{summary['drift_share']:.0%}",
        help=f"Le jeu de données est déclaré en drift au-delà de {summary['drift_share_threshold']:.0%}.",
    )
    col3.metric(
        "Drift des prédictions",
        "Oui" if summary["prediction_drift"] else "Non",
        help="Drift de la probabilité de fraude prédite par le modèle.",
    )

    columns = pd.DataFrame(summary["columns"])
    columns["statut"] = columns["drift_detected"].map({True: "Drift", False: "Stable"})

    chart_column, table_column = st.columns(2, gap="large")
    with chart_column:
        st.subheader("Score de drift par colonne")
        st.caption("Le trait noir indique le seuil de chaque colonne : au-delà, Evidently considère qu'elle dérive.")
        st.altair_chart(drift_scores_chart(columns), width="stretch")

    with table_column:
        st.subheader("Détail par colonne")
        st.caption("Colonnes triées de la plus à la moins dérivante.")
        st.dataframe(
            columns[["column", "type", "method", "score", "threshold", "drift_detected"]],
            column_config={
                "column": "Colonne",
                "type": "Type",
                "method": "Méthode",
                "score": st.column_config.NumberColumn("Score", format="%.3f"),
                "threshold": "Seuil",
                "drift_detected": "Drift",
            },
            hide_index=True,
            width="stretch",
            height=35 * (len(columns) + 1) + 3,  # toutes les lignes visibles, sans défilement
        )


def main() -> None:
    st.set_page_config(page_title="Détection de fraude bancaire", page_icon="💳", layout="wide")

    # Streamlit efface l'état d'un widget absent de la page affichée :
    # on le réaffecte pour garder le formulaire rempli en changeant de page.
    for key in FORM_KEYS:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]

    page = st.navigation([
        st.Page(prediction_page, title="Prédiction", icon="💳", url_path="prediction", default=True),
        st.Page(drift_page, title="Suivi du drift", icon="📈", url_path="drift"),
    ])

    with st.sidebar:
        st.header("API")
        if api_is_alive():
            st.success(f"Connectée ({API_URL})")
        else:
            st.error(f"Injoignable ({API_URL})")

    page.run()


main()
