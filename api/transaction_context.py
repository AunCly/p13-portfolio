from typing import Literal, Optional

from pydantic import BaseModel, Field

MerchantCategory = Literal[
    "Fuel", "Travel", "Gaming", "Streaming", "Groceries", "Electronics",
    "Online Retail", "Utilities", "Healthcare", "Restaurants",
    "Crypto Exchange", "Gift Cards",
]
CardType = Literal["Visa", "RuPay", "Mastercard", "Amex", "Discover"]
AuthMethod = Literal["OTP", "PIN", "No Authentication", "Biometric", "3D Secure"]
Channel = Literal["Online", "Contactless", "In-App", "POS", "ATM"]
DeviceType = Literal[
    "iPhone", "Android Phone", "Mac", "Windows PC", "Tablet",
    "ATM Machine", "POS Terminal", "Smart Watch",
]


class TransactionContextModel(BaseModel):
    id: Optional[int] = None

    # Variables numériques
    amount_usd: float = Field(gt=0, description="Montant de la transaction en USD")
    hours_since_last_txn: float = Field(gt=0, description="Heures depuis la dernière transaction")
    txn_count_last_24h: int = Field(ge=0, description="Nombre de transactions sur les dernières 24h")
    distance_from_home_km: float = Field(ge=0, description="Distance du domicile en km")
    card_age_months: int = Field(gt=0, description="Ancienneté de la carte en mois")
    customer_age: int = Field(ge=18, le=120, description="Âge du client")
    account_balance_usd: float = Field(gt=0, description="Solde du compte en USD")
    cvv_retry_count: int = Field(ge=0, description="Nombre de tentatives CVV")
    velocity_score: float = Field(ge=0, description="Score de vélocité")
    time_of_day_hour: int = Field(ge=0, le=23, description="Heure de la transaction (0-23)")
    day_of_week: int = Field(ge=0, le=6, description="Jour de la semaine (0-6)")
    merchant_risk_score: float = Field(ge=0, le=100, description="Score de risque du marchand (0-100)")
    prior_disputes: int = Field(ge=0, description="Nombre de litiges antérieurs")

    # Variables catégorielles
    merchant_category: MerchantCategory
    card_type: CardType
    auth_method: AuthMethod
    channel: Channel
    device_type: DeviceType

    # Variables booléennes
    is_foreign_transaction: bool
    is_new_merchant: bool
    used_vpn: bool
    ip_country_mismatch: bool
    billing_shipping_mismatch: bool
    is_ai_generated_scam_attempt: bool
