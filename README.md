# Détection de fraude carte bancaire — Banque du Littoral

> Projet personnel de fin de formation Data Scientist (OpenClassrooms).
> La Banque du Littoral est une **organisation fictive** : le scénario métier sert de cadre au projet.
>
> **⚠️ Tout le contexte métier est simulé** : la banque, son moteur de règles, son équipe, ses volumes et ses coûts sont des **hypothèses** choisies pour être plausibles (ordres de grandeur du marché français), pas des chiffres réels. Seules les données de transactions proviennent d'une source externe (Kaggle, données synthétiques). Les règles métier « actuelles » ont été fixées arbitrairement, **sans être ajustées sur la cible `is_fraud`**.

## Contexte

La Banque du Littoral est une banque régionale qui émet des cartes de paiement pour environ 400 000 clients particuliers. Pour lutter contre la fraude, elle utilise aujourd'hui un **moteur de règles à seuils fixes** (montant, pays, tentatives de CVV, score de vélocité…), maintenu à la main par une équipe antifraude de 6 analystes.

Ce dispositif montre ses limites :

- **des fraudes ratées** : les fraudeurs contournent les seuils fixes, et chaque fraude acceptée est remboursée par la banque ;
- **des clients bloqués à tort** : appels au service client, insatisfaction, départs de clients ;
- **une équipe saturée** : plus d'alertes que de capacité d'analyse, traitées dans l'ordre d'arrivée plutôt que par niveau de risque ;
- **des règles figées** : chaque nouveau scénario de fraude demande une règle écrite à la main.

## Le dispositif actuel (simulé)

### Périmètre

En amont de la banque, l'autorisation de paiement applique déjà un premier filtre : la grande majorité des paiements à faible risque (environ 99 % des quelque 100 millions de paiements annuels) est acceptée automatiquement. Seules les transactions restantes, environ **58 000 par mois** (≈ 1 900 par jour), passent par le moteur de règles de la banque.

Le jeu de données `train.csv` (699 960 transactions) représente **l'ensemble des transactions passées par ce moteur au cours des 12 derniers mois**. Les résultats mesurés dessus sont donc directement des volumes annuels. Un résultat mesuré sur un jeu de test de 20 % du train se ramène à l'année en le multipliant par 5.

### Règles métier

Chaque transaction est évaluée par 10 règles. Chaque règle déclenchée ajoute **1 point** au score de risque.

| # | Règle | Condition de déclenchement | Justification métier |
| --- | --- | --- | --- |
| 1 | Montant élevé | `amount_usd` > 500 | Les fraudeurs cherchent à maximiser le gain avant le blocage de la carte |
| 2 | Vide le compte | `amount_usd` > 50 % de `account_balance_usd` | Une dépense qui vide le compte est inhabituelle |
| 3 | Échecs CVV | `cvv_retry_count` ≥ 2 | Plusieurs essais de CVV suggèrent que le porteur ne connaît pas le code |
| 4 | Rafale de transactions | `txn_count_last_24h` ≥ 6 | Une série rapide d'achats est typique d'une carte compromise |
| 5 | Loin du domicile | `distance_from_home_km` > 40 | Transaction éloignée des habitudes géographiques du client |
| 6 | Commerçant à risque | `merchant_risk_score` > 70 | Commerçant fréquemment associé à des fraudes |
| 7 | VPN + IP étrangère | `used_vpn` **et** `ip_country_mismatch` | Tentative de masquer la localisation réelle |
| 8 | Arnaque IA | `is_ai_generated_scam_attempt` | Transaction liée à une tentative d'arnaque générée par IA |
| 9 | Transaction de nuit | `time_of_day_hour` entre 0 h et 4 h | Horaire inhabituel pour la majorité des clients |
| 10 | Historique de litiges | `prior_disputes` ≥ 2 | Carte ayant déjà fait l'objet de plusieurs litiges |

**Décision** : dès que **2 règles ou plus** se déclenchent, la transaction est suspendue et une alerte part dans la file de l'équipe antifraude. Un analyste vérifie la transaction, contacte le client si besoin, puis la débloque ou la refuse. Les alertes sont traitées dans l'ordre d'arrivée.

### Équipe antifraude

| Élément | Hypothèse |
| --- | --- |
| Effectif | 6 analystes antifraude |
| Salaire | 38 000 € brut annuel, soit **≈ 55 000 € de coût employeur** (charges patronales ≈ 45 %) |
| Temps productif | 210 jours par an × 6 h consacrées aux alertes |
| Temps moyen par alerte | 12 minutes (consultation de l'historique, appel du client si nécessaire) |
| Capacité | ≈ 30 alertes par jour et par analyste, soit **≈ 37 800 alertes par an** pour l'équipe |
| Coût d'une alerte traitée | 55 000 € / 6 300 alertes par an et par analyste ≈ **8,70 €** |

## Hypothèses de coûts

Les montants du jeu de données sont en dollars. Par simplification, on retient **1 $ = 1 €** : les montants `amount_usd` sont lus directement en euros.

| Cas | Composantes | Coût unitaire retenu |
| --- | --- | --- |
| **Fraude non détectée** (faux négatif) | Montant remboursé au client (obligation de la directive DSP2 pour un paiement non autorisé) + gestion du litige (≈ 20 €) + refabrication et envoi de la carte (≈ 10 €) | **montant de la transaction + 30 €** |
| **Fraude bloquée** (vrai positif) | Temps analyste (8,70 €) + refabrication de la carte (≈ 10 €) ; le montant n'est pas perdu | **≈ 19 €** |
| **Fausse alerte** (faux positif) | Temps analyste (8,70 €) + appel au service client (30 % des clients × 6 €) + risque d'attrition (1 % des clients bloqués partent × ≈ 1 000 € de valeur client sur 5 ans) | **≈ 20,50 €** |
| **Transaction légitime acceptée** (vrai négatif) | — | **0 €** |
| **Authentification renforcée** (pour la stratégie à trois actions) | SMS / notification (≈ 0,05 €) + friction : 3 % d'abandon d'achat chez les clients légitimes ; on suppose qu'elle bloque 80 % des fraudes | **≈ 0,05 € + friction** |

Contrainte opérationnelle : le nombre d'alertes envoyées aux analystes ne doit pas dépasser leur capacité, **≈ 37 800 par an** (≈ 150 par jour ouvré). Au-delà, les alertes s'accumulent et les clients concernés attendent plus longtemps le déblocage de leur paiement.

## Besoin de la banque

La direction des risques souhaite remplacer, ou au minimum compléter, le moteur de règles par un **score de risque appris sur l'historique**, avec les attentes suivantes :

- **Réduire les pertes** : détecter nettement plus de fraudes que le moteur actuel, en priorité les fraudes aux montants élevés.
- **Réduire les fausses alertes** : moins de clients honnêtes bloqués, et un volume d'alertes compatible avec la capacité de l'équipe, sans recrutement supplémentaire.
- **Prioriser le travail des analystes** : traiter les alertes par niveau de risque plutôt que par ordre d'arrivée.
- **Minimiser le coût total** (fraudes + alertes + friction client) selon les hypothèses ci-dessus, et chiffrer le gain par rapport à l'existant.
- **Rester explicable** : pouvoir justifier une décision de blocage auprès du client, de l'équipe antifraude et du régulateur.
- **Répondre en temps réel** : le score doit être calculé pendant l'autorisation du paiement, en quelques dizaines de millisecondes.
- **Être maintenable** : pouvoir réentraîner le modèle quand les schémas de fraude évoluent, au lieu de réécrire des règles à la main.

## Objectifs

1. **Auditer l'existant** : reconstituer le moteur de règles sur les données et mesurer sa performance (matrice de confusion, rappel, précision, volume d'alertes, coût).
2. **Construire un score de risque** par transaction et le comparer aux règles : régression logistique, gradient boosting (LightGBM / XGBoost) et réseau de neurones simple (MLP).
3. **Définir une stratégie de décision à trois actions** (accepter, authentification renforcée, bloquer) à partir de deux seuils, choisis pour minimiser le coût total sous la contrainte de capacité de l'équipe antifraude.
4. **Éclairer la décision** : note de recommandation chiffrée (gain par rapport aux règles, seuils retenus, limites, plan de déploiement).
5. **Évaluer de façon indépendante** le modèle par une soumission tardive à la compétition Kaggle.

## Données

- **Source** : compétition Kaggle [Predicting Credit Card Fraud — Playground Series S6E11](https://www.kaggle.com/competitions/playground-series-s6e11) (close le 30 novembre 2026, soumissions tardives possibles).
- **Nature** : données **synthétiques**, générées à partir de données réelles.
- **Volume** : 699 960 transactions, 26 colonnes. Dans le scénario, elles représentent les 12 derniers mois de transactions passées par le moteur de règles (voir [Périmètre](#périmètre)).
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