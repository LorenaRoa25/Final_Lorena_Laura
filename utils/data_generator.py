import random
from datetime import date

from faker import Faker
from psycopg2.extras import execute_batch


fake = Faker("es_CO")

CATEGORIES = [
    ("Ingenieria", "Libros tecnicos de software, redes y sistemas"),
    ("Literatura", "Novelas, cuentos y poesia"),
    ("Ciencias", "Biologia, fisica, quimica y matematica"),
    ("Historia", "Historia universal y latinoamericana"),
    ("Administracion", "Gestion, contabilidad y liderazgo"),
]

LOAN_STATES = ["ACTIVO", "DEVUELTO", "VENCIDO", "perdido", ""]


def populate_legacy(connection, total: int = 250) -> None:
    books = []
    titles = []

    for i in range(total):
        title = f"{fake.catch_phrase()} {i + 1}"
        titles.append(title)
        category, description = random.choice(CATEGORIES)
        publication = fake.date_between_dates(date(1960, 1, 1), date(2025, 12, 31))
        publication_value = publication.isoformat() if i % 13 != 0 else "fecha-invalida"

        books.append(
            (
                title,
                fake.name(),
                f"{category} - {description}",
                f"Editorial {fake.company()}; {fake.city()}",
                publication_value,
            )
        )

    users = [(fake.name(), fake.email()) for _ in range(total)]
    loans = []
    inventory = []
    reviews = []

    for i in range(total):
        name, email = users[i]
        if i % 17 == 0:
            email = email.replace("@", "_sin_arroba_")

        selected_books = random.sample(titles, k=random.randint(1, 3))
        loans.append(
            (
                i + 1,
                name,
                email,
                ", ".join(selected_books),
                fake.date_between(start_date="-90d", end_date="today"),
                random.choice(LOAN_STATES),
            )
        )

        inventory.append(
            (
                random.choice(["Sede Central", "Sede Norte", "Sede Posgrados"]),
                fake.address().replace("\n", " "),
                random.choice(titles),
                random.randint(-2, 60) if i % 29 == 0 else random.randint(0, 60),
            )
        )

        reviews.append(
            (
                i + 1,
                random.choice(titles),
                fake.sentence(nb_words=12),
                str(random.choice([1, 2, 3, 4, 5, "excelente", "6", ""])),
            )
        )

    with connection.cursor() as cursor:
        execute_batch(
            cursor,
            """
            INSERT INTO Biblioteca_Data
            (titulo_libro, autor_nombre, categoria_y_descripcion, editorial_info, fecha_publicacion)
            VALUES (%s, %s, %s, %s, %s)
            """,
            books,
        )
        execute_batch(
            cursor,
            """
            INSERT INTO Prestamos_Crudos
            (id_prestamo, nombre_usuario, correo_usuario, libros_prestados, fecha_salida, estado_prestamo)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            loans,
        )
        execute_batch(
            cursor,
            """
            INSERT INTO Inventario_Sedes
            (sede_nombre, ubicacion_sede, libro_asociado, cantidad_total)
            VALUES (%s, %s, %s, %s)
            """,
            inventory,
        )
        execute_batch(
            cursor,
            """
            INSERT INTO "Reseñas_Usuarios"
            (usuario_id, libro_titulo, comentario, calificacion)
            VALUES (%s, %s, %s, %s)
            """,
            reviews,
        )
    connection.commit()
