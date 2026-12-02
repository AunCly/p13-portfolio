# Détection de fraude carte bancaire — Banque du Littoral

> Projet personnel de fin de formation Data Scientist (OpenClassrooms).
> La Banque du Littoral est une **organisation fictive** : le scénario métier sert de cadre au projet.

## Contexte

La Banque du Littoral est une banque régionale qui émet des cartes de paiement pour environ 400 000 clients particuliers. Pour lutter contre la fraude, elle utilise aujourd'hui un **moteur de règles à seuils fixes** (montant, pays, tentatives de CVV, score de vélocité…), maintenu à la main par une équipe antifraude de 6 analystes.

Ce dispositif montre ses limites :

- **des fraudes ratées** : les fraudeurs contournent les seuils fixes, et chaque fraude acceptée est remboursée par la banque ;
- **des clients bloqués à tort** : appels au service client, insatisfaction, départs de clients ;
- **une équipe saturée** : plus d'alertes que de capacité d'analyse, traitées dans l'ordre d'arrivée plutôt que par niveau de risque ;
- **des règles figées** : chaque nouveau scénario de fraude demande une règle écrite à la main.

## Objectifs

1. **Auditer l'existant** : reconstituer le moteur de règles sur les données et mesurer sa performance (matrice de confusion, rappel, précision, volume d'alertes, coût).
2. **Construire un score de risque** par transaction et le comparer aux règles : régression logistique, gradient boosting (LightGBM / XGBoost) et réseau de neurones simple (MLP).
3. **Définir une stratégie de décision à trois actions** (accepter, authentification renforcée, bloquer) à partir de deux seuils, choisis pour minimiser le coût total sous la contrainte de capacité de l'équipe antifraude.
4. **Éclairer la décision** : note de recommandation chiffrée (gain par rapport aux règles, seuils retenus, limites, plan de déploiement).
5. **Évaluer de façon indépendante** le modèle par une soumission tardive à la compétition Kaggle.

## Données

- **Source** : compétition Kaggle [Predicting Credit Card Fraud — Playground Series S6E11](https://www.kaggle.com/competitions/playground-series-s6e11) (close le 30 novembre 2026, soumissions tardives possibles).
- **Nature** : données **synthétiques**, générées à partir de données réelles.
- **Volume** : 699 960 transactions, 26 colonnes.
- **Cible** : `is_fraud` (1 = fraude), **1,67 %** de fraudes (11 689 transactions), soit un fort déséquilibre de classes.
- **Métrique de la compétition** : AUC ROC.

| Famille | Colonnes |
| --- | --- |
| Transaction | `amount_usd`, `time_of_day_hour`, `day_of_week`, `merchant_category`, `channel` |
| Comportement récent | `hours_since_last_txn`, `txn_count_last_24h`, `velocity_score`, `distance_from_home_km` |
| Client et carte | `customer_age`, `card_age_months`, `account_balance_usd`, `prior_disputes`, `card_type` |
| Sécurité du paiement | `auth_method`, `cvv_retry_count`, `device_type`, `used_vpn`, `ip_country_mismatch`, `billing_shipping_mismatch` |
| Commerçant | `merchant_risk_score`, `is_new_merchant`, `is_foreign_transaction` |
| À vérifier (fuite possible de la cible) | `is_ai_generated_scam_attempt` |
| Identifiant / cible | `id`, `is_fraud` |

Les données ne sont pas incluses dans ce dépôt. Pour les télécharger (compte Kaggle et règles de la compétition acceptées) :

```bash
kaggle competitions download -c playground-series-s6e11
```