import datetime
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

DEFAULT_DATABASE_PATH = Path(__file__).parent / "database.sqlite"
STRUCTURE_SQL = Path(__file__).parent / "structure.sql"


def get_database_path() -> Path:
    return Path(os.getenv("DATABASE_PATH", DEFAULT_DATABASE_PATH))


def get_engine() -> sqlite3.Connection:
    return sqlite3.connect(get_database_path())


def create_database(reset: bool = False) -> None:
    with closing(get_engine()) as conn, conn:
        if reset:
            conn.execute("DROP TABLE IF EXISTS predictions")
        conn.executescript(STRUCTURE_SQL.read_text())


def save_prediction(
    input_data: dict,
    prediction: int,
    probability: float,
    inference_time: float | None = None,
    transaction_id: int | None = None,
    source: str = "api",
) -> None:
    with closing(get_engine()) as conn, conn:
        conn.execute(
            "INSERT INTO predictions (transaction_id, input_data, prediction, probability, inference_time, source, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                transaction_id,
                json.dumps(input_data),
                prediction,
                probability,
                inference_time,
                source,
                datetime.datetime.now().isoformat(sep=" "),
            ),
        )


def get_predictions(source: str | None = None) -> list[dict]:
    query = "SELECT * FROM predictions"
    params: tuple = ()
    if source is not None:
        query += " WHERE source = ?"
        params = (source,)

    with closing(get_engine()) as conn:
        result = conn.execute(query + " ORDER BY created_at", params)
        colonnes = [col[0] for col in result.description]

        predictions = []
        for row in result.fetchall():
            row_dict = dict(zip(colonnes, row))
            row_dict['input_data'] = json.loads(row_dict['input_data'])
            predictions.append(row_dict)

    return predictions


def get_predictions_dataframe(source: str | None = None) -> pd.DataFrame:
    predictions = get_predictions(source)
    if not predictions:
        return pd.DataFrame()

    meta = pd.DataFrame(predictions).drop(columns="input_data")
    inputs = pd.DataFrame([prediction["input_data"] for prediction in predictions])
    data = pd.concat([meta, inputs], axis=1)
    data["created_at"] = pd.to_datetime(data["created_at"])
    return data


if __name__ == "__main__":
    create_database()
    print(f"Base prête : {get_database_path()}")
