from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from google_sheets.client import AppScriptConfig, post_entry

logging.basicConfig(
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

REQUIRED_FIELDS = [
    "Scheda",
    "Settimana",
    "Giorno",
    "Data",
    "Esercizio",
    "Serie",
    "Ripetizioni",
    "Peso",
    "RPE",
    "Note",
]

NUMERIC_FIELDS = {
    "Settimana": int,
    "Serie": int,
    "Ripetizioni": int,
    "Peso": float,
    "RPE": float,
}


@dataclass
class Settings:
    telegram_bot_token: str
    app_script_url: str
    app_script_key: str
    sheet_id: str
    sheet_tab: str


def load_settings() -> Settings:
    root = Path(__file__).resolve().parents[2]
    env_path = root / "config" / ".env"
    load_dotenv(env_path)

    import os

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    app_url = os.getenv("APP_SCRIPT_URL")
    app_key = os.getenv("APP_SCRIPT_KEY")
    sheet_id = os.getenv("SHEET_ID")
    sheet_tab = os.getenv("SHEET_TAB")

    missing = [name for name, val in [
        ("TELEGRAM_BOT_TOKEN", token),
        ("APP_SCRIPT_URL", app_url),
        ("APP_SCRIPT_KEY", app_key),
        ("SHEET_ID", sheet_id),
        ("SHEET_TAB", sheet_tab),
    ] if not val]
    if missing:
        raise RuntimeError(f"Missing env vars: {', '.join(missing)} (check config/.env)")

    return Settings(
        telegram_bot_token=token,
        app_script_url=app_url,
        app_script_key=app_key,
        sheet_id=sheet_id,
        sheet_tab=sheet_tab,
    )


def parse_fields(text: str) -> Tuple[Dict[str, str], List[str]]:
    """Parse key=value pairs separated by ';' or newlines."""
    entries = re.split(r"[;\n]+", text.strip())
    data: Dict[str, str] = {}
    errors: List[str] = []
    for entry in entries:
        if not entry.strip():
            continue
        if "=" not in entry:
            errors.append(f"Formato non valido (manca '='): {entry}")
            continue
        key, value = entry.split("=", 1)
        data[key.strip()] = value.strip()
    return data, errors


def validate_payload(data: Dict[str, str]) -> List[str]:
    errs: List[str] = []
    missing = [k for k in REQUIRED_FIELDS if k not in data or not data[k]]
    if missing:
        errs.append(f"Mancano campi: {', '.join(missing)}")

    for key, caster in NUMERIC_FIELDS.items():
        if key in data:
            try:
                val = caster(data[key])
                if val < 0:
                    errs.append(f"{key} deve essere >= 0")
            except ValueError:
                errs.append(f"{key} deve essere un numero")

    if "Data" in data:
        try:
            datetime.fromisoformat(data["Data"])
        except ValueError:
            errs.append("Data deve essere in formato ISO, es: 2025-12-12")

    return errs


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = (
        "Ciao! Invia /log seguito dai campi in formato chiave=valore separati da ';'.\n"
        "Esempio:\n"
        "/log Scheda=A; Settimana=3; Giorno=Lun; Data=2025-12-12; "
        "Esercizio=Panca; Serie=3; Ripetizioni=8; Peso=70; RPE=7; Note=ok"
    )
    await update.message.reply_text(message)


async def log_entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.bot_data["settings"]
    text = update.message.text or ""
    # Remove "/log" prefix
    content = text.partition(" ")[2]
    data, parse_errors = parse_fields(content)
    validation_errors = validate_payload(data)
    if parse_errors or validation_errors:
        errs = "\n".join(parse_errors + validation_errors)
        await update.message.reply_text(f"Errori:\n{errs}")
        return

    app_config = AppScriptConfig(url=settings.app_script_url, key=settings.app_script_key)
    try:
        resp_text = await post_entry(app_config, data)
        await update.message.reply_text(f"Inviato. Risposta: {resp_text}")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Errore inviando a Apps Script")
        await update.message.reply_text(f"Errore inviando al foglio: {exc}")


async def echo_unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Comando non riconosciuto. Usa /log o /start.")


async def run_bot(settings: Settings) -> None:
    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .build()
    )
    application.bot_data["settings"] = settings
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("log", log_entry))
    application.add_handler(MessageHandler(filters.COMMAND, echo_unknown))

    logger.info("Avvio bot in long polling...")
    await application.run_polling(allowed_updates=Update.ALL_TYPES)


def main() -> None:
    settings = load_settings()
    asyncio.run(run_bot(settings))


if __name__ == "__main__":
    main()
