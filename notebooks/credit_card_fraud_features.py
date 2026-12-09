from sklearn.base import BaseEstimator, TransformerMixin

class CreditCardFraudFeatures(BaseEstimator, TransformerMixin):
    def __init__(self):
        pass

    def fit(self, X, y=None):
        return self

    def transform(self, X, y=None):
        data = X.copy()

        data['customer_age_square'] = data['customer_age']**2
        # Score de risque cumulé
        data['avg_risk_score'] = (data['is_foreign_transaction'] + data['is_new_merchant'] + data['used_vpn'] + data['ip_country_mismatch'] + data['billing_shipping_mismatch'] + data['is_ai_generated_scam_attempt']) / 6
        # un achat qui vide le compte est suspect
        data['ratio_amount_vs_account_balance'] = data['amount_usd'] / data['account_balance_usd']
        # mesure une rafale de transactions
        data['ratio_txn_count_vs_last'] = data['txn_count_last_24h'] / data['hours_since_last_txn']
        # une grosse dépense sur une carte récente
        data['ratio_amount_vs_card_age'] = data['amount_usd'] / data['card_age_months']

        return data

