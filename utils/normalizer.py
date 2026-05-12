from datetime import date, datetime

from psycopg2.extras import RealDictCursor


def normalize_from_legacy(connection, logger) -> dict[str, int]:
    stats = {"books": 0, "users": 0, "loans": 0, "inventory": 0, "reviews": 0}

    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute("SELECT * FROM Biblioteca_Data")
        legacy_books = cursor.fetchall()

        for row in legacy_books:
            author_id = _get_or_create(cursor, "autores", "autor_id", {"nombre": row["autor_nombre"]})
            category_name, description = _split_category(row["categoria_y_descripcion"])
            category_id = _get_or_create(
                cursor,
                "categorias",
                "categoria_id",
                {"nombre": category_name},
                {"descripcion": description},
            )
            publisher_name, city = _split_publisher(row["editorial_info"])
            publisher_id = _get_or_create(
                cursor,
                "editoriales",
                "editorial_id",
                {"nombre": publisher_name},
                {"ciudad": city},
            )
            publication_date = _parse_date(row["fecha_publicacion"])
            if not publication_date:
                logger.warning("Libro omitido por fecha invalida: %s", row["titulo_libro"])
                continue

            cursor.execute(
                """
                INSERT INTO libros (titulo, autor_id, categoria_id, editorial_id, fecha_publicacion)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (titulo, autor_id) DO NOTHING
                RETURNING libro_id
                """,
                (row["titulo_libro"], author_id, category_id, publisher_id, publication_date),
            )
            if cursor.fetchone():
                stats["books"] += 1

        cursor.execute("SELECT * FROM Prestamos_Crudos")
        for row in cursor.fetchall():
            if not _valid_email(row["correo_usuario"]):
                logger.warning("Prestamo omitido por correo invalido: %s", row["correo_usuario"])
                continue
            if row["estado_prestamo"] not in ("ACTIVO", "DEVUELTO", "VENCIDO"):
                logger.warning("Prestamo omitido por estado invalido: %s", row["estado_prestamo"])
                continue

            user_id = _get_or_create(
                cursor,
                "usuarios",
                "usuario_id",
                {"correo": row["correo_usuario"]},
                {"nombre": row["nombre_usuario"]},
            )
            cursor.execute(
                """
                INSERT INTO prestamos (usuario_id, fecha_salida, estado)
                VALUES (%s, %s, %s)
                RETURNING prestamo_id
                """,
                (user_id, row["fecha_salida"], row["estado_prestamo"]),
            )
            loan_id = cursor.fetchone()["prestamo_id"]
            stats["loans"] += 1

            for title in _split_books(row["libros_prestados"]):
                cursor.execute("SELECT libro_id FROM libros WHERE titulo = %s LIMIT 1", (title,))
                book = cursor.fetchone()
                if book:
                    cursor.execute(
                        """
                        INSERT INTO detalle_prestamos (prestamo_id, libro_id)
                        VALUES (%s, %s)
                        ON CONFLICT (prestamo_id, libro_id) DO NOTHING
                        """,
                        (loan_id, book["libro_id"]),
                    )

        cursor.execute("SELECT * FROM Inventario_Sedes")
        for row in cursor.fetchall():
            if row["cantidad_total"] is None or row["cantidad_total"] < 0:
                logger.warning("Inventario omitido por cantidad invalida: %s", row)
                continue
            campus_id = _get_or_create(
                cursor,
                "sedes",
                "sede_id",
                {"nombre": row["sede_nombre"]},
                {"ubicacion": row["ubicacion_sede"]},
            )
            cursor.execute("SELECT libro_id FROM libros WHERE titulo = %s LIMIT 1", (row["libro_asociado"],))
            book = cursor.fetchone()
            if book:
                cursor.execute(
                    """
                    INSERT INTO inventario (sede_id, libro_id, cantidad_total)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (sede_id, libro_id)
                    DO UPDATE SET cantidad_total = EXCLUDED.cantidad_total
                    """,
                    (campus_id, book["libro_id"], row["cantidad_total"]),
                )
                stats["inventory"] += 1

        cursor.execute('SELECT * FROM "Reseñas_Usuarios"')
        for row in cursor.fetchall():
            try:
                rating = int(row["calificacion"])
            except (TypeError, ValueError):
                logger.warning("Resena omitida por calificacion no numerica: %s", row["calificacion"])
                continue
            if rating < 1 or rating > 5:
                logger.warning("Resena omitida por calificacion fuera de rango: %s", rating)
                continue

            cursor.execute("SELECT usuario_id FROM usuarios ORDER BY random() LIMIT 1")
            user = cursor.fetchone()
            cursor.execute("SELECT libro_id FROM libros WHERE titulo = %s LIMIT 1", (row["libro_titulo"],))
            book = cursor.fetchone()
            if user and book:
                cursor.execute(
                    """
                    INSERT INTO resenas (usuario_id, libro_id, comentario, calificacion)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (usuario_id, libro_id) DO NOTHING
                    """,
                    (user["usuario_id"], book["libro_id"], row["comentario"], rating),
                )
                stats["reviews"] += 1

    connection.commit()
    logger.info("Normalizacion completada: %s", stats)
    return stats


def _get_or_create(cursor, table: str, id_column: str, lookup: dict, extra: dict | None = None) -> int:
    where = " AND ".join(f"{column} = %s" for column in lookup)
    cursor.execute(f"SELECT {id_column} FROM {table} WHERE {where}", tuple(lookup.values()))
    found = cursor.fetchone()
    if found:
        return found[id_column]

    values = {**lookup, **(extra or {})}
    columns = ", ".join(values.keys())
    placeholders = ", ".join(["%s"] * len(values))
    cursor.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) RETURNING {id_column}",
        tuple(values.values()),
    )
    return cursor.fetchone()[id_column]


def _split_category(value: str) -> tuple[str, str]:
    parts = str(value or "Sin categoria").split(" - ", 1)
    return parts[0].strip(), parts[1].strip() if len(parts) > 1 else "Sin descripcion"


def _split_publisher(value: str) -> tuple[str, str]:
    parts = str(value or "Editorial desconocida").split(";", 1)
    return parts[0].strip(), parts[1].strip() if len(parts) > 1 else None


def _split_books(value: str) -> list[str]:
    return [title.strip() for title in str(value or "").split(",") if title.strip()]


def _parse_date(value) -> date | None:
    if isinstance(value, date):
        return value
    for date_format in ("%Y-%m-%d", "%d/%m/%Y", "%Y"):
        try:
            parsed = datetime.strptime(str(value), date_format)
            return parsed.date()
        except ValueError:
            continue
    return None


def _valid_email(value: str) -> bool:
    return "@" in str(value or "") and "." in str(value or "").split("@")[-1]
