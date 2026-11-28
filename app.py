import os
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from flask import Flask, render_template
import gspread
import google.auth.exceptions
import pandas as pd


load_dotenv()

REQUIRED_COLUMNS = ("Fecha", "Categoria", "Producto", "Cantidad", "Precio_Unitario")


class SheetConfigurationError(Exception):
    """Raised when the Google Sheet connection is not configured correctly."""


class SheetAccessError(Exception):
    """Raised when the configured Google Sheet cannot be read."""


class SheetDataError(Exception):
    """Raised when the sheet does not contain the expected data."""


def load_sheet_records() -> list[dict]:
    spreadsheet_id = os.getenv("GOOGLE_SHEET_ID", "").strip()
    if not spreadsheet_id:
        raise SheetConfigurationError(
            "Falta GOOGLE_SHEET_ID. Configura el ID de tu hoja en el entorno."
        )

    credentials_file = Path(
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "credentials.json")
    )
    if not credentials_file.is_file():
        raise SheetConfigurationError(
            "No se encontró el archivo de credenciales de Google. "
            "Configura GOOGLE_APPLICATION_CREDENTIALS."
        )

    try:
        client = gspread.service_account(filename=str(credentials_file))
        worksheet = client.open_by_key(spreadsheet_id).sheet1
        return worksheet.get_all_records()
    except (
        gspread.exceptions.GSpreadException,
        google.auth.exceptions.GoogleAuthError,
        OSError,
        ValueError,
    ) as exc:
        raise SheetAccessError(
            "No se pudo leer Google Sheets. Verifica el ID, las APIs habilitadas "
            "y que la hoja esté compartida con la cuenta de servicio."
        ) from exc


def analyze_records(records: list[dict]) -> dict:
    if not records:
        return {"records": [], "total": 0, "stats": {}, "categories": []}

    frame = pd.DataFrame.from_records(records)
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame]
    if missing_columns:
        raise SheetDataError(
            "Faltan encabezados requeridos en la fila 1: "
            + ", ".join(missing_columns)
        )

    for column in ("Cantidad", "Precio_Unitario"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if frame[column].isna().any():
            raise SheetDataError(
                f"La columna {column} debe contener únicamente números."
            )

    frame["Importe"] = frame["Cantidad"] * frame["Precio_Unitario"]
    categories = (
        frame.groupby("Categoria", dropna=False)
        .agg(
            Importe=("Importe", "sum"),
            Promedio=("Importe", "mean"),
            Maximo=("Importe", "max"),
            Minimo=("Importe", "min"),
        )
        .reset_index()
        .to_dict(orient="records")
    )
    return {
        "records": frame.to_dict(orient="records"),
        "total": len(frame),
        "stats": {
            "importe_total": frame["Importe"].sum(),
            "importe_promedio": frame["Importe"].mean(),
            "importe_maximo": frame["Importe"].max(),
            "importe_minimo": frame["Importe"].min(),
        },
        "categories": categories,
    }


def create_app(record_loader: Callable[[], list[dict]] | None = None) -> Flask:
    app = Flask(__name__)
    get_records = record_loader or load_sheet_records

    @app.get("/")
    def index():
        try:
            data = analyze_records(get_records())
        except (SheetConfigurationError, SheetAccessError, SheetDataError) as exc:
            return render_template("index.html", error=str(exc)), 503
        return render_template("index.html", error=None, **data)

    return app


app = create_app()
