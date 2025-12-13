from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Tuple

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ..google_sheets.client import AppScriptConfig, post_entry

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

(
    SCHEDE,
    SETTIMANA,
    GIORNO,
    DATA,
    ESERCIZIO,
    SERIE,
    RIPETIZIONI,
    PESO,
    RPE_STATE,
    NOTE,
    CONFIRM,
) = range(11)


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
        "Ciao! Usa /log per inserire un allenamento con una breve procedura guidata."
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


def prompt_day_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(str(i), callback_data=f"day:{i}") for i in range(1, 5)]
    ]
    return InlineKeyboardMarkup(buttons)


def prompt_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Conferma", callback_data="confirm:yes"),
                InlineKeyboardButton("Annulla", callback_data="confirm:no"),
            ]
        ]
    )


def reps_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton("6", callback_data="reps:6"),
            InlineKeyboardButton("8", callback_data="reps:8"),
            InlineKeyboardButton("10", callback_data="reps:10"),
            InlineKeyboardButton("12", callback_data="reps:12"),
        ]
    ]
    return InlineKeyboardMarkup(buttons)


def serie_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton("1", callback_data="serie:1"),
            InlineKeyboardButton("2", callback_data="serie:2"),
            InlineKeyboardButton("3", callback_data="serie:3"),
            InlineKeyboardButton("4", callback_data="serie:4"),
            InlineKeyboardButton("5", callback_data="serie:5"),
        ]
    ]
    return InlineKeyboardMarkup(buttons)


def rpe_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton("0", callback_data="rpe:0"),
            InlineKeyboardButton("1", callback_data="rpe:1"),
            InlineKeyboardButton("2", callback_data="rpe:2"),
            InlineKeyboardButton("3", callback_data="rpe:3"),
            InlineKeyboardButton("4", callback_data="rpe:4"),
        ]
    ]
    return InlineKeyboardMarkup(buttons)


def weight_keyboard(initial: float) -> InlineKeyboardMarkup:
    display = f"{initial:.2f}"
    buttons = [
        [
            InlineKeyboardButton("5", callback_data=f"weight:set:5.00:{display}"),
            InlineKeyboardButton("10", callback_data=f"weight:set:10.00:{display}"),
            InlineKeyboardButton("15", callback_data=f"weight:set:15.00:{display}"),
            InlineKeyboardButton("20", callback_data=f"weight:set:20.00:{display}"),
        ],
        [
            InlineKeyboardButton("-0.25", callback_data=f"weight:-0.25:{display}"),
            InlineKeyboardButton("+0.25", callback_data=f"weight:+0.25:{display}"),
        ],
        [InlineKeyboardButton("Conferma peso", callback_data=f"weight:confirm:{display}")],
    ]
    return InlineKeyboardMarkup(buttons)


def note_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Skip", callback_data="note:skip")]])


async def start_log(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["payload"] = {"RPE": "0"}  # default RPE
    await update.message.reply_text("Scheda (es. A/B/C):")
    return SCHEDE


async def handle_scheda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["payload"]["Scheda"] = update.message.text.strip()
    await update.message.reply_text(
        "Settimana (scegli 1-8):",
        reply_markup=InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(str(i), callback_data=f"week:{i}") for i in range(1, 5)],
                [InlineKeyboardButton(str(i), callback_data=f"week:{i}") for i in range(5, 9)],
            ]
        ),
    )
    return SETTIMANA


async def handle_settimana(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    _, val = query.data.split(":")
    context.user_data["payload"]["Settimana"] = val
    await query.edit_message_text("Giorno (scegli 1-4):", reply_markup=prompt_day_keyboard())
    return GIORNO


async def handle_giorno(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    _, val = query.data.split(":")
    context.user_data["payload"]["Giorno"] = val
    await query.edit_message_text("Data (YYYY-MM-DD, lascia vuoto per oggi):")
    return DATA


async def handle_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if not text or text.lower() == "oggi":
        text = date.today().isoformat()
    try:
        datetime.fromisoformat(text)
    except ValueError:
        await update.message.reply_text("Data non valida. Usa formato YYYY-MM-DD:")
        return DATA
    context.user_data["payload"]["Data"] = text
    await update.message.reply_text("Esercizio:")
    return ESERCIZIO


async def handle_esercizio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["payload"]["Esercizio"] = update.message.text.strip()
    await update.message.reply_text("Serie (scegli 1-5):", reply_markup=serie_keyboard())
    return SERIE


async def handle_serie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        _, val = query.data.split(":")
        context.user_data["payload"]["Serie"] = val
        await query.edit_message_text("Ripetizioni (scegli):", reply_markup=reps_keyboard())
        return RIPETIZIONI

    value = update.message.text.strip()
    try:
        if int(value) < 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Serie deve essere un intero >= 0. Riprova:")
        return SERIE
    context.user_data["payload"]["Serie"] = value
    await update.message.reply_text("Ripetizioni (scegli):", reply_markup=reps_keyboard())
    return RIPETIZIONI


async def handle_ripetizioni(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        _, val = query.data.split(":")
        context.user_data["payload"]["Ripetizioni"] = val
        await query.edit_message_text(
            "Peso: 0.00\nUsa i pulsanti per +/- 0.25 o preset, poi conferma.",
            reply_markup=weight_keyboard(initial=0.0),
        )
        return PESO
    # Fallback if user types manually
    value = update.message.text.strip()
    try:
        if int(value) < 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Ripetizioni deve essere un intero >= 0. Riprova:")
        return RIPETIZIONI
    context.user_data["payload"]["Ripetizioni"] = value
    await update.message.reply_text(
        "Peso: 0.00\nUsa i pulsanti per +/- 0.25 o preset, poi conferma.",
        reply_markup=weight_keyboard(initial=0.0),
    )
    return PESO


async def handle_peso(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    if parts[1] == "set":
        new_val = float(parts[2])
        current = float(parts[3])
        if abs(new_val - current) < 1e-9:
            await query.answer("Peso invariato.")
            return PESO
        await query.edit_message_text(
            f"Peso: {new_val:.2f}\nUsa i pulsanti per regolare e confermare.",
            reply_markup=weight_keyboard(initial=new_val),
        )
        return PESO
    if parts[1] in {"+0.25", "-0.25"}:
        delta = float(parts[1])
        current = float(parts[2])
        new_val = max(0.0, current + delta)
        if abs(new_val - current) < 1e-9:
            await query.answer("Peso invariato.")
            return PESO
        await query.edit_message_text(
            f"Peso: {new_val:.2f}\nUsa i pulsanti per regolare e confermare.",
            reply_markup=weight_keyboard(initial=new_val),
        )
        return PESO
    if parts[1] == "confirm":
        context.user_data["payload"]["Peso"] = parts[2]
        await query.edit_message_text(
            "RPE (numero, default 0 se vuoto):",
            reply_markup=rpe_keyboard(),
        )
        return RPE_STATE
    await query.edit_message_text("Peso non valido, riprova.")
    return PESO


async def handle_rpe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        _, val = query.data.split(":")
        context.user_data["payload"]["RPE"] = val
        await query.edit_message_text(
            "Note (puoi lasciare vuoto o premi Skip):",
            reply_markup=note_keyboard(),
        )
        return NOTE

    value = update.message.text.strip()
    if value:
        try:
            if float(value) < 0:
                raise ValueError
        except ValueError:
            await update.message.reply_text("RPE deve essere un numero >= 0. Riprova:")
            return RPE_STATE
        context.user_data["payload"]["RPE"] = value
    else:
        context.user_data["payload"]["RPE"] = "0"
    await update.message.reply_text("Note (puoi lasciare vuoto o premi Skip):", reply_markup=note_keyboard())
    return NOTE


def format_summary(data: Dict[str, str]) -> str:
    lines = [f"{k}: {data.get(k, '')}" for k in REQUIRED_FIELDS]
    return "Riepilogo:\n" + "\n".join(lines)


async def handle_note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        _, decision = query.data.split(":")
        if decision == "skip":
            context.user_data["payload"]["Note"] = ""
        data = context.user_data["payload"]
        await query.edit_message_text(format_summary(data), reply_markup=prompt_confirm_keyboard())
        return CONFIRM

    context.user_data["payload"]["Note"] = update.message.text.strip()
    data = context.user_data["payload"]
    await update.message.reply_text(format_summary(data), reply_markup=prompt_confirm_keyboard())
    return CONFIRM


async def handle_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    _, decision = query.data.split(":")
    if decision == "no":
        await query.edit_message_text("Annullato.")
        return ConversationHandler.END

    data = context.user_data.get("payload", {})
    settings = context.bot_data["settings"]
    app_config = AppScriptConfig(url=settings.app_script_url, key=settings.app_script_key)
    try:
        resp_text = await post_entry(app_config, data)
        await query.edit_message_text(f"Inviato. Risposta: {resp_text}")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Errore inviando a Apps Script")
        await query.edit_message_text(f"Errore inviando al foglio: {exc}")
    finally:
        context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Operazione annullata.")
    return ConversationHandler.END


def run_bot(settings: Settings) -> None:
    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .build()
    )
    application.bot_data["settings"] = settings

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("log", start_log)],
        states={
            SCHEDE: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_scheda)],
            SETTIMANA: [CallbackQueryHandler(handle_settimana)],
            GIORNO: [CallbackQueryHandler(handle_giorno)],
            DATA: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_data)],
            ESERCIZIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_esercizio)],
            SERIE: [
                CallbackQueryHandler(handle_serie),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_serie),
            ],
            RIPETIZIONI: [
                CallbackQueryHandler(handle_ripetizioni),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_ripetizioni),
            ],
            PESO: [CallbackQueryHandler(handle_peso)],
            RPE_STATE: [
                CallbackQueryHandler(handle_rpe),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_rpe),
            ],
            NOTE: [
                CallbackQueryHandler(handle_note),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_note),
            ],
            CONFIRM: [CallbackQueryHandler(handle_confirm)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(conv_handler)
    application.add_handler(MessageHandler(filters.COMMAND, echo_unknown))

    logger.info("Avvio bot in long polling...")
    # Use synchronous run_polling to let PTB manage the event loop.
    application.run_polling(allowed_updates=Update.ALL_TYPES)


def main() -> None:
    settings = load_settings()
    run_bot(settings)


if __name__ == "__main__":
    main()
