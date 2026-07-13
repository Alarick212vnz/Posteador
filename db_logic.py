from __future__ import annotations

from typing import Any

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import SQLAlchemyError
except Exception:  # pragma: no cover - runtime dependency
    create_engine = None
    text = None
    SQLAlchemyError = Exception


def connect_db(connection_string: str) -> tuple[Any | None, str | None]:
    """Intenta establecer una conexión con la cadena SQLAlchemy dada."""
    if create_engine is None:
        return None, "SQLAlchemy no está instalado. Instala con `pip install SQLAlchemy`."

    if not connection_string.strip():
        return None, "La cadena de conexión está vacía."

    try:
        engine = create_engine(connection_string)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return engine, None
    except SQLAlchemyError as exc:
        return None, str(exc)
    except Exception as exc:
        return None, str(exc)


def execute_query(engine: Any, query: str) -> tuple[list[dict[str, Any]], str | None]:
    """Ejecuta una consulta SQL y devuelve filas como lista de diccionarios."""
    if engine is None:
        return [], "No hay conexión de base de datos válida."

    if not query.strip():
        return [], "La consulta SQL está vacía."

    if text is None:
        return [], "SQLAlchemy no está instalado. Instala con `pip install SQLAlchemy`."

    try:
        with engine.connect() as conn:
            result = conn.execute(text(query))
            rows = [dict(row._mapping) for row in result]
        return rows, None
    except SQLAlchemyError as exc:
        return [], str(exc)
    except Exception as exc:
        return [], str(exc)
