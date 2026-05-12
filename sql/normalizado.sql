DROP VIEW IF EXISTS vw_libros_mas_prestados;
DROP PROCEDURE IF EXISTS sp_crear_libro(VARCHAR, BIGINT, BIGINT, BIGINT, DATE);
DROP PROCEDURE IF EXISTS sp_actualizar_libro(BIGINT, VARCHAR, BIGINT, BIGINT, BIGINT, DATE);
DROP PROCEDURE IF EXISTS sp_eliminar_libro(BIGINT);
DROP PROCEDURE IF EXISTS sp_auditar_prestamos_activos();
DROP FUNCTION IF EXISTS fn_calcular_multa(BIGINT);
DROP TRIGGER IF EXISTS trg_actualizar_timestamp_libros ON libros;
DROP FUNCTION IF EXISTS fn_actualizar_timestamp_libros();

DROP TABLE IF EXISTS auditoria_prestamos;
DROP TABLE IF EXISTS resenas;
DROP TABLE IF EXISTS inventario;
DROP TABLE IF EXISTS detalle_prestamos;
DROP TABLE IF EXISTS prestamos;
DROP TABLE IF EXISTS usuarios;
DROP TABLE IF EXISTS libros;
DROP TABLE IF EXISTS sedes;
DROP TABLE IF EXISTS editoriales;
DROP TABLE IF EXISTS categorias;
DROP TABLE IF EXISTS autores;

CREATE TABLE autores (
    autor_id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(160) NOT NULL UNIQUE
);

CREATE TABLE categorias (
    categoria_id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    descripcion VARCHAR(500)
);

CREATE TABLE editoriales (
    editorial_id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(160) NOT NULL UNIQUE,
    ciudad VARCHAR(120)
);

CREATE TABLE libros (
    libro_id BIGSERIAL PRIMARY KEY,
    titulo VARCHAR(255) NOT NULL,
    autor_id BIGINT NOT NULL REFERENCES autores(autor_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    categoria_id BIGINT NOT NULL REFERENCES categorias(categoria_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    editorial_id BIGINT NOT NULL REFERENCES editoriales(editorial_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    fecha_publicacion DATE NOT NULL,
    creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_libro_autor UNIQUE (titulo, autor_id),
    CONSTRAINT chk_fecha_publicacion CHECK (fecha_publicacion BETWEEN DATE '1450-01-01' AND CURRENT_DATE)
);

CREATE TABLE usuarios (
    usuario_id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(160) NOT NULL,
    correo VARCHAR(180) NOT NULL UNIQUE,
    creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_correo_usuario CHECK (correo ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$')
);

CREATE TABLE prestamos (
    prestamo_id BIGSERIAL PRIMARY KEY,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(usuario_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    fecha_salida DATE NOT NULL,
    fecha_devolucion DATE,
    estado VARCHAR(20) NOT NULL DEFAULT 'ACTIVO',
    CONSTRAINT chk_estado_prestamo CHECK (estado IN ('ACTIVO', 'DEVUELTO', 'VENCIDO')),
    CONSTRAINT chk_fechas_prestamo CHECK (fecha_devolucion IS NULL OR fecha_devolucion >= fecha_salida)
);

CREATE TABLE detalle_prestamos (
    detalle_id BIGSERIAL PRIMARY KEY,
    prestamo_id BIGINT NOT NULL REFERENCES prestamos(prestamo_id) ON UPDATE CASCADE ON DELETE CASCADE,
    libro_id BIGINT NOT NULL REFERENCES libros(libro_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    cantidad SMALLINT NOT NULL DEFAULT 1,
    CONSTRAINT chk_cantidad_detalle CHECK (cantidad > 0),
    CONSTRAINT uq_prestamo_libro UNIQUE (prestamo_id, libro_id)
);

CREATE TABLE sedes (
    sede_id BIGSERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    ubicacion VARCHAR(255) NOT NULL
);

CREATE TABLE inventario (
    inventario_id BIGSERIAL PRIMARY KEY,
    sede_id BIGINT NOT NULL REFERENCES sedes(sede_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    libro_id BIGINT NOT NULL REFERENCES libros(libro_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    cantidad_total INT NOT NULL DEFAULT 0,
    CONSTRAINT chk_cantidad_inventario CHECK (cantidad_total >= 0),
    CONSTRAINT uq_inventario_sede_libro UNIQUE (sede_id, libro_id)
);

CREATE TABLE resenas (
    resena_id BIGSERIAL PRIMARY KEY,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(usuario_id) ON UPDATE CASCADE ON DELETE CASCADE,
    libro_id BIGINT NOT NULL REFERENCES libros(libro_id) ON UPDATE CASCADE ON DELETE CASCADE,
    comentario VARCHAR(1000),
    calificacion SMALLINT NOT NULL,
    fecha_resena TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_calificacion CHECK (calificacion BETWEEN 1 AND 5),
    CONSTRAINT uq_resena_usuario_libro UNIQUE (usuario_id, libro_id)
);

CREATE TABLE auditoria_prestamos (
    auditoria_id BIGSERIAL PRIMARY KEY,
    prestamo_id BIGINT NOT NULL REFERENCES prestamos(prestamo_id) ON UPDATE CASCADE ON DELETE CASCADE,
    mensaje VARCHAR(500) NOT NULL,
    fecha_auditoria TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_libros_titulo ON libros(titulo);
CREATE INDEX idx_usuarios_correo ON usuarios(correo);
CREATE INDEX idx_prestamos_estado ON prestamos(estado);
