import argparse
from pathlib import Path

from dotenv import load_dotenv

from utils.config_loader import load_json
from utils.data_generator import populate_legacy
from utils.db import execute_sql_file, fetch_all, get_mongo_client, get_postgres_connection
from utils.logger import build_logger
from utils.migrator import migrate_to_mongo
from utils.normalizer import normalize_from_legacy
from utils.validator import validate_legacy_data, validate_sql_script


SQL_DIR = Path("sql")
CONFIG_DIR = Path("config")


def setup_legacy(connection, logger) -> None:
    execute_sql_file(connection, SQL_DIR / "legacy.sql")
    logger.info("Esquema legacy creado correctamente")


def validate(connection, logger) -> None:
    config = load_json(CONFIG_DIR / "config_calidad.json")
    validate_sql_script(SQL_DIR / "legacy.sql", config, logger)
    validate_legacy_data(connection, config, logger)


def normalize(connection, logger) -> None:
    execute_sql_file(connection, SQL_DIR / "normalizado.sql")
    normalize_from_legacy(connection, logger)


def create_objects(connection, logger) -> None:
    execute_sql_file(connection, SQL_DIR / "objetos.sql")
    logger.info("Objetos avanzados creados: procedimientos, vista, funcion, cursor y trigger")


def run_database_demo(connection, logger) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT autor_id FROM autores LIMIT 1")
        author = cursor.fetchone()
        cursor.execute("SELECT categoria_id FROM categorias LIMIT 1")
        category = cursor.fetchone()
        cursor.execute("SELECT editorial_id FROM editoriales LIMIT 1")
        publisher = cursor.fetchone()

        if author and category and publisher:
            cursor.execute(
                "CALL sp_crear_libro(%s, %s, %s, %s, %s)",
                ("Libro demo CRUD", author[0], category[0], publisher[0], "2024-01-01"),
            )
            cursor.execute("SELECT libro_id FROM libros WHERE titulo = %s", ("Libro demo CRUD",))
            book_id = cursor.fetchone()[0]
            cursor.execute(
                "CALL sp_actualizar_libro(%s, %s, %s, %s, %s, %s)",
                (book_id, "Libro demo CRUD actualizado", author[0], category[0], publisher[0], "2024-02-01"),
            )
            cursor.execute("CALL sp_eliminar_libro(%s)", (book_id,))
            logger.info("Demo CRUD ejecutada correctamente mediante stored procedures")

        cursor.execute("CALL sp_auditar_prestamos_activos()")
        cursor.execute("SELECT prestamo_id FROM prestamos LIMIT 1")
        loan = cursor.fetchone()
        if loan:
            cursor.execute("SELECT fn_calcular_multa(%s)", (loan[0],))
            logger.info("Multa calculada para prestamo %s: %s", loan[0], cursor.fetchone()[0])

    connection.commit()

    top_books = fetch_all(connection, "SELECT * FROM vw_libros_mas_prestados LIMIT 10")
    logger.info("Vista vw_libros_mas_prestados consultada. Filas: %s", len(top_books))
    for row in top_books[:3]:
        logger.info("Top libro: %s | prestamos=%s", row["titulo"], row["total_prestamos"])


def migrate(connection, logger) -> None:
    mapping = load_json(CONFIG_DIR / "mapping_mongo.json")
    mongo_client = get_mongo_client()
    stats = migrate_to_mongo(connection, mongo_client, mapping, logger)
    logger.info("Migracion finalizada: %s", stats)


def main() -> None:
    load_dotenv()
    logger = build_logger()
    parser = argparse.ArgumentParser(description="Framework de Calidad, Automatizacion y Migracion de Datos")
    parser.add_argument(
        "stage",
        choices=["setup-legacy", "populate", "validate", "normalize", "objects", "demo", "migrate", "all"],
        help="Fase que desea ejecutar",
    )
    parser.add_argument("--records", type=int, default=250, help="Cantidad de registros falsos para poblar")
    args = parser.parse_args()

    with get_postgres_connection() as connection:
        if args.stage in ("setup-legacy", "all"):
            setup_legacy(connection, logger)
        if args.stage in ("populate", "all"):
            populate_legacy(connection, total=args.records)
            logger.info("Poblamiento masivo completado: %s registros por bloque legacy", args.records)
        if args.stage in ("validate", "all"):
            validate(connection, logger)
        if args.stage in ("normalize", "all"):
            normalize(connection, logger)
        if args.stage in ("objects", "all"):
            create_objects(connection, logger)
        if args.stage in ("demo", "all"):
            run_database_demo(connection, logger)
        if args.stage in ("migrate", "all"):
            migrate(connection, logger)


if __name__ == "__main__":
    main()
