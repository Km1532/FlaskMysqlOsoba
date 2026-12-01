import os
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
import mysql.connector
from mysql.connector import Error

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "fallback-dev-key-change-me")


def get_db_connection():
    raw_port = (os.getenv("DB_PORT") or "3306").strip()
    port = int(raw_port) if raw_port.isdigit() else 3306

    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=port,
        database=os.getenv("DB_NAME", "OsobaDB"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASS", ""),
        charset="utf8mb4",
        use_unicode=True,
    )


def empty_form_data() -> dict[str, str]:
    return {
        "id": "",
        "meno": "",
        "priezvisko": "",
        "dat_nar": "",
        "vyska": "",
        "vaha": "",
        "pohlavie": "M",
    }


def validate_and_parse_person(
    form: Any, require_id: bool = False
) -> tuple[dict[str, Any] | None, list[str], dict[str, str]]:
    errors: list[str] = []
    raw_id = (form.get("id") or "").strip()
    meno = (form.get("meno") or "").strip()
    priezvisko = (form.get("priezvisko") or "").strip()
    dat_nar_raw = (form.get("dat_nar") or "").strip()
    vyska_raw = (form.get("vyska") or "").strip()
    vaha_raw = (form.get("vaha") or "").strip()
    pohlavie_raw = (form.get("pohlavie") or "M").strip().upper()

    if pohlavie_raw not in ("M", "Z"):
        errors.append("Pohlavie musí byť 'M' alebo 'Z'.")
        pohlavie = "M"
    else:
        pohlavie = pohlavie_raw

    preserved = {
        "id": raw_id,
        "meno": meno,
        "priezvisko": priezvisko,
        "dat_nar": dat_nar_raw,
        "vyska": vyska_raw,
        "vaha": vaha_raw,
        "pohlavie": pohlavie,
    }

    parsed_id: int | None = None
    if require_id:
        try:
            parsed_id = int(raw_id)
            if parsed_id <= 0:
                errors.append("Neplatné ID záznamu.")
        except ValueError:
            errors.append("Neplatné ID záznamu.")

    if not meno or len(meno) > 100:
        errors.append("Meno je povinné a môže mať najviac 100 znakov.")

    if not priezvisko or len(priezvisko) > 100:
        errors.append("Priezvisko je povinné a môže mať najviac 100 znakov.")

    dat_nar_db: str | None = None
    if dat_nar_raw:
        try:
            dt = datetime.strptime(dat_nar_raw, "%Y-%m-%d")
            dat_nar_db = dt.strftime("%Y-%m-%d")
        except ValueError:
            errors.append("Dátum narodenia musí byť vo formáte RRRR-MM-DD.")

    vyska_db: float | None = None
    if vyska_raw:
        try:
            vyska_val = round(float(vyska_raw.replace(",", ".")), 1)
            if vyska_val <= 0 or vyska_val > 300:
                errors.append("Výška musí byť v rozsahu 0.1 až 300 cm.")
            else:
                vyska_db = vyska_val
        except ValueError:
            errors.append("Výška musí byť platné číslo.")

    vaha_db: float | None = None
    if vaha_raw:
        try:
            vaha_val = round(float(vaha_raw.replace(",", ".")), 1)
            if vaha_val <= 0 or vaha_val > 500:
                errors.append("Váha musí byť v rozsahu 0.1 až 500 kg.")
            else:
                vaha_db = vaha_val
        except ValueError:
            errors.append("Váha musí byť platné číslo.")

    if errors:
        return None, errors, preserved

    return (
        {
            "id": parsed_id,
            "meno": meno,
            "priezvisko": priezvisko,
            "dat_nar": dat_nar_db,
            "vyska": vyska_db,
            "vaha": vaha_db,
            "pohlavie": pohlavie,
        },
        [],
        preserved,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    pohlavie_filter = (request.args.get("pohlavie") or "M").strip().upper()
    if pohlavie_filter not in ("M", "Z", "ALL"):
        pohlavie_filter = "M"

    search = (request.args.get("q") or "").strip()
    form_data = empty_form_data()
    validation_errors: list[str] = []
    db_error: str | None = None
    is_editing = False

    conn = None
    try:
        conn = get_db_connection()
    except Error as err:
        app.logger.error("DB connection error: %s", err)
        db_error = "Nepodarilo sa pripojiť k databáze. Skontrolujte spustenie MySQL a súbor .env."

    if request.method == "POST" and conn is not None:
        action = (request.form.get("action") or "").strip()
        cursor = None
        try:
            cursor = conn.cursor()
            if action == "create":
                parsed, validation_errors, preserved = validate_and_parse_person(
                    request.form, require_id=False
                )
                if parsed is not None:
                    cursor.execute(
                        """
                        INSERT INTO osoba (meno, priezvisko, dat_nar, vyska, vaha, pohlavie)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            parsed["meno"],
                            parsed["priezvisko"],
                            parsed["dat_nar"],
                            parsed["vyska"],
                            parsed["vaha"],
                            parsed["pohlavie"],
                        ),
                    )
                    conn.commit()
                    flash("Osoba bola úspešne pridaná.", "success")
                    return redirect(url_for("index", pohlavie=parsed["pohlavie"], q=search))
                form_data = preserved

            elif action == "update":
                parsed, validation_errors, preserved = validate_and_parse_person(
                    request.form, require_id=True
                )
                if parsed is not None:
                    cursor.execute(
                        """
                        UPDATE osoba
                        SET meno = %s, priezvisko = %s, dat_nar = %s, vyska = %s, vaha = %s, pohlavie = %s
                        WHERE id = %s
                        """,
                        (
                            parsed["meno"],
                            parsed["priezvisko"],
                            parsed["dat_nar"],
                            parsed["vyska"],
                            parsed["vaha"],
                            parsed["pohlavie"],
                            parsed["id"],
                        ),
                    )
                    conn.commit()
                    if cursor.rowcount == 0:
                        flash("Záznam sa nenašiel alebo nebol zmenený.", "error")
                    else:
                        flash("Údaje osoby boli aktualizované.", "success")
                    return redirect(url_for("index", pohlavie=parsed["pohlavie"], q=search))
                form_data = preserved
                is_editing = True

            elif action == "delete":
                raw_id = (request.form.get("id") or "").strip()
                try:
                    rec_id = int(raw_id)
                    if rec_id <= 0:
                        raise ValueError("Invalid ID")
                    cursor.execute("DELETE FROM osoba WHERE id = %s", (rec_id,))
                    conn.commit()
                    if cursor.rowcount == 0:
                        flash("Záznam na zmazanie neexistuje.", "error")
                    else:
                        flash("Záznam bol zmazaný.", "success")
                except ValueError:
                    flash("Neplatné ID záznamu na zmazanie.", "error")
                return redirect(url_for("index", pohlavie=pohlavie_filter, q=search))

        except Error as err:
            conn.rollback()
            app.logger.error("DML error: %s", err)
            validation_errors.append("Operáciu sa nepodarilo dokončiť. Skontrolujte zadané údaje.")
        finally:
            if cursor is not None:
                cursor.close()

    edit_raw = (request.args.get("edit") or "").strip()
    if edit_raw and not validation_errors and conn is not None and db_error is None:
        cursor = None
        try:
            edit_id = int(edit_raw)
            if edit_id > 0:
                cursor = conn.cursor(dictionary=True)
                cursor.execute(
                    "SELECT id, meno, priezvisko, dat_nar, vyska, vaha, pohlavie FROM osoba WHERE id = %s",
                    (edit_id,),
                )
                row = cursor.fetchone()
                if row:
                    is_editing = True
                    dat_str = ""
                    if row["dat_nar"] is not None:
                        dat_str = (
                            row["dat_nar"].strftime("%Y-%m-%d")
                            if hasattr(row["dat_nar"], "strftime")
                            else str(row["dat_nar"])
                        )
                    form_data = {
                        "id": str(row["id"]),
                        "meno": str(row["meno"] or ""),
                        "priezvisko": str(row["priezvisko"] or ""),
                        "dat_nar": dat_str,
                        "vyska": "" if row["vyska"] is None else str(row["vyska"]),
                        "vaha": "" if row["vaha"] is None else str(row["vaha"]),
                        "pohlavie": str(row["pohlavie"] or "M"),
                    }
                else:
                    flash("Požadovaný záznam neexistuje.", "error")
        except ValueError:
            flash("Neplatný parameter úpravy.", "error")
        except Error as err:
            app.logger.error("Edit fetch error: %s", err)
            flash("Nepodarilo sa načítať záznam na úpravu.", "error")
        finally:
            if cursor is not None:
                cursor.close()
    elif form_data["id"]:
        is_editing = True

    osoby: list[dict[str, Any]] = []
    if conn is not None and db_error is None:
        cursor = None
        try:
            sql = """
                SELECT id, meno, priezvisko,
                       IF(dat_nar IS NULL, NULL, DATE_FORMAT(dat_nar, '%e.%c.%Y')) AS dat_nar_fmt,
                       vyska, vaha, pohlavie
                FROM osoba
                WHERE 1=1
            """
            params: list[Any] = []

            if pohlavie_filter != "ALL":
                sql += " AND pohlavie = %s"
                params.append(pohlavie_filter)

            if search:
                sql += " AND (meno LIKE %s OR priezvisko LIKE %s)"
                like_val = f"%{search}%"
                params.extend([like_val, like_val])

            sql += " ORDER BY priezvisko, meno"

            cursor = conn.cursor(dictionary=True)
            cursor.execute(sql, tuple(params))
            osoby = cursor.fetchall() or []
        except Error as err:
            app.logger.error("Select error: %s", err)
            db_error = "Nepodarilo sa načítať zoznam osôb."
        finally:
            if cursor is not None:
                cursor.close()

    if conn is not None and conn.is_connected():
        conn.close()

    return render_template(
        "index.html",
        osoby=osoby,
        pohlavie_filter=pohlavie_filter,
        search=search,
        form_data=form_data,
        validation_errors=validation_errors,
        db_error=db_error,
        is_editing=is_editing,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
