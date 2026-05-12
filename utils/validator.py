import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from utils.db import fetch_all


EMAIL_REGEX = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$", re.IGNORECASE)


def validate_sql_script(sql_path: str | Path, config: dict[str, Any], logger) -> dict[str, int]:
    sql_text = Path(sql_path).read_text(encoding="utf-8").upper()
    rules = config.get("sql_quality", {})
    findings = 0

    for data_type in rules.get("forbidden_data_types", []):
        count = sql_text.count(data_type.upper())
        if count:
            findings += count
            logger.warning("SQL usa tipo prohibido %s %s vez/veces", data_type, count)

    if rules.get("date_columns_should_not_be_varchar") and "FECHA_PUBLICACION VARCHAR" in sql_text:
        findings += 1
        logger.warning("fecha_publicacion esta definida como VARCHAR y deberia ser DATE")

    for pattern in rules.get("forbidden_column_patterns", []):
        if pattern.upper() in sql_text:
            findings += 1
            logger.warning("Se detecto patron sospechoso de diseno: %s", pattern)

    return {"sql_findings": findings}


def validate_legacy_data(connection, config: dict[str, Any], logger) -> dict[str, int]:
    total_errors = 0
    total_rows = 0

    for table, table_rules in config["tables"].items():
        rows = fetch_all(connection, f"SELECT * FROM {_table_identifier(table)}")
        total_rows += len(rows)

        for row_number, row in enumerate(rows, start=1):
            for field, field_rules in table_rules["fields"].items():
                value = row.get(field)
                errors = _validate_field(value, field_rules)
                for error in errors:
                    total_errors += 1
                    logger.error("%s fila %s campo %s: %s. Valor=%r", table, row_number, field, error, value)

    logger.info("Validacion finalizada: %s filas revisadas, %s errores encontrados", total_rows, total_errors)
    return {"rows_checked": total_rows, "errors": total_errors}


def _validate_field(value, rules: dict[str, Any]) -> list[str]:
    errors = []

    if rules.get("required") and (value is None or str(value).strip() == ""):
        return ["campo obligatorio vacio"]

    if value is None or str(value).strip() == "":
        return errors

    field_type = rules.get("type")

    if field_type == "email" and not EMAIL_REGEX.match(str(value)):
        errors.append("correo invalido")

    if field_type == "integer":
        try:
            number = int(value)
        except (TypeError, ValueError):
            errors.append("no es entero")
        else:
            if "min" in rules and number < rules["min"]:
                errors.append(f"menor que minimo permitido {rules['min']}")
            if "max" in rules and number > rules["max"]:
                errors.append(f"mayor que maximo permitido {rules['max']}")

    if field_type == "date" and not _is_valid_date(value, rules.get("formats", [])):
        errors.append("fecha invalida")

    if field_type == "enum" and str(value) not in rules.get("allowed", []):
        errors.append(f"valor fuera de catalogo {rules.get('allowed', [])}")

    if field_type == "string":
        if "max_length" in rules and len(str(value)) > rules["max_length"]:
            errors.append(f"supera longitud maxima {rules['max_length']}")
        if rules.get("forbid_comma_list") and "," in str(value):
            errors.append("contiene lista separada por comas; viola 1FN")

    return errors


def _table_identifier(table: str) -> str:
    if table == "Reseñas_Usuarios":
        return '"Reseñas_Usuarios"'
    return table


def _is_valid_date(value, formats: list[str]) -> bool:
    if isinstance(value, (date, datetime)):
        return True
    for date_format in formats:
        try:
            datetime.strptime(str(value), date_format)
            return True
        except ValueError:
            continue
    return False
