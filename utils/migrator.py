from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from utils.db import fetch_all


def migrate_to_mongo(pg_connection, mongo_client, mapping: dict[str, Any], logger) -> dict[str, int]:
    database = mongo_client[mapping["database"]]
    stats = {}

    for collection_config in mapping["collections"]:
        collection = database[collection_config["name"]]
        collection.delete_many({})

        rows = fetch_all(pg_connection, collection_config["query"])
        documents = _build_documents(rows, collection_config)

        if documents:
            collection.insert_many(documents)

        inserted = collection.count_documents({})
        stats[collection_config["name"]] = inserted
        logger.info("Coleccion %s migrada: %s documentos", collection_config["name"], inserted)

    return stats


def _build_documents(rows: list[dict], config: dict[str, Any]) -> list[dict]:
    if "group_by" not in config:
        return [_map_row(row, config["fields"]) for row in rows]

    grouped = defaultdict(list)
    for row in rows:
        grouped[row[config["group_by"]]].append(row)

    documents = []
    for group_rows in grouped.values():
        document = _map_row(group_rows[0], config["fields"])
        array_config = config["array"]
        document[array_config["name"]] = [_map_row(row, array_config["fields"]) for row in group_rows]
        documents.append(document)
    return documents


def _map_row(row: dict, fields: dict[str, str]) -> dict:
    document = {}
    for source, target in fields.items():
        _set_nested(document, target, _json_safe(row.get(source)))
    return document


def _set_nested(document: dict, dotted_key: str, value) -> None:
    keys = dotted_key.split(".")
    current = document
    for key in keys[:-1]:
        current = current.setdefault(key, {})
    current[keys[-1]] = value


def _json_safe(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value
