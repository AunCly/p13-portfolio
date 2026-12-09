-- Script de création de la table des prédictions (journal de l'API de détection de fraude)
-- SGBD : SQLite
-- Idempotent : peut être exécuté à chaque démarrage sans perdre les données existantes.

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER,                  -- id de la transaction envoyé par le client (optionnel)
    input_data TEXT NOT NULL,                -- variables d'entrée du modèle, en JSON
    prediction INTEGER NOT NULL,             -- 0 = légitime, 1 = fraude
    probability REAL NOT NULL,               -- probabilité de fraude
    inference_time REAL,                     -- durée de la prédiction, en secondes
    source TEXT NOT NULL DEFAULT 'api',      -- origine : 'api', 'simulation', 'drift_simulation'...
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Le monitoring filtre souvent par période et par source
CREATE INDEX IF NOT EXISTS idx_predictions_created_at ON predictions (created_at);
CREATE INDEX IF NOT EXISTS idx_predictions_source ON predictions (source);
