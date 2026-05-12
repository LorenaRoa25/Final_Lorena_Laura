CREATE OR REPLACE FUNCTION fn_actualizar_timestamp_libros()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado_en := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_actualizar_timestamp_libros ON libros;
CREATE TRIGGER trg_actualizar_timestamp_libros
BEFORE UPDATE ON libros
FOR EACH ROW
EXECUTE FUNCTION fn_actualizar_timestamp_libros();

CREATE OR REPLACE PROCEDURE sp_crear_libro(
    IN p_titulo VARCHAR,
    IN p_autor_id BIGINT,
    IN p_categoria_id BIGINT,
    IN p_editorial_id BIGINT,
    IN p_fecha_publicacion DATE
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO libros (titulo, autor_id, categoria_id, editorial_id, fecha_publicacion)
    VALUES (p_titulo, p_autor_id, p_categoria_id, p_editorial_id, p_fecha_publicacion);
END;
$$;

CREATE OR REPLACE PROCEDURE sp_actualizar_libro(
    IN p_libro_id BIGINT,
    IN p_titulo VARCHAR,
    IN p_autor_id BIGINT,
    IN p_categoria_id BIGINT,
    IN p_editorial_id BIGINT,
    IN p_fecha_publicacion DATE
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE libros
       SET titulo = p_titulo,
           autor_id = p_autor_id,
           categoria_id = p_categoria_id,
           editorial_id = p_editorial_id,
           fecha_publicacion = p_fecha_publicacion
     WHERE libro_id = p_libro_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe libro con id %', p_libro_id;
    END IF;
END;
$$;

CREATE OR REPLACE PROCEDURE sp_eliminar_libro(IN p_libro_id BIGINT)
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM libros WHERE libro_id = p_libro_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe libro con id %', p_libro_id;
    END IF;
END;
$$;

CREATE OR REPLACE VIEW vw_libros_mas_prestados AS
SELECT
    l.libro_id,
    l.titulo,
    a.nombre AS autor,
    COUNT(dp.detalle_id) AS total_prestamos,
    STRING_AGG(DISTINCT u.nombre, ', ' ORDER BY u.nombre) AS usuarios
FROM libros l
JOIN autores a ON a.autor_id = l.autor_id
LEFT JOIN detalle_prestamos dp ON dp.libro_id = l.libro_id
LEFT JOIN prestamos p ON p.prestamo_id = dp.prestamo_id
LEFT JOIN usuarios u ON u.usuario_id = p.usuario_id
GROUP BY l.libro_id, l.titulo, a.nombre
ORDER BY total_prestamos DESC, l.titulo;

CREATE OR REPLACE FUNCTION fn_calcular_multa(p_prestamo_id BIGINT)
RETURNS NUMERIC(10,2) AS $$
DECLARE
    v_fecha_salida DATE;
    v_fecha_fin DATE;
    v_dias_retraso INT;
    v_tarifa_diaria NUMERIC(10,2) := 1500;
BEGIN
    SELECT fecha_salida, COALESCE(fecha_devolucion, CURRENT_DATE)
      INTO v_fecha_salida, v_fecha_fin
      FROM prestamos
     WHERE prestamo_id = p_prestamo_id;

    IF v_fecha_salida IS NULL THEN
        RAISE EXCEPTION 'No existe prestamo con id %', p_prestamo_id;
    END IF;

    v_dias_retraso := GREATEST((v_fecha_fin - v_fecha_salida) - 15, 0);
    RETURN v_dias_retraso * v_tarifa_diaria;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE PROCEDURE sp_auditar_prestamos_activos()
LANGUAGE plpgsql
AS $$
DECLARE
    cur_prestamos CURSOR FOR
        SELECT p.prestamo_id, u.nombre, p.fecha_salida
          FROM prestamos p
          JOIN usuarios u ON u.usuario_id = p.usuario_id
         WHERE p.estado = 'ACTIVO';
    r RECORD;
BEGIN
    OPEN cur_prestamos;
    LOOP
        FETCH cur_prestamos INTO r;
        EXIT WHEN NOT FOUND;

        INSERT INTO auditoria_prestamos (prestamo_id, mensaje)
        VALUES (
            r.prestamo_id,
            'Prestamo activo del usuario ' || r.nombre || ' desde ' || r.fecha_salida
        );
    END LOOP;
    CLOSE cur_prestamos;
END;
$$;
