# db.py

import sqlite3
import click
from flask import current_app, g

def get_db():
    """
    Conecta a la base de datos si no hay una conexión existente.
    Reutiliza la conexión si ya existe en el mismo request.
    """
    if 'db' not in g:
        g.db = sqlite3.connect(
            current_app.config.get('DATABASE', 'agenda.db'),
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row

    return g.db

def close_db(e=None):
    """Cierra la conexión a la base de datos."""
    db = g.pop('db', None)

    if db is not None:
        db.close()

def init_app(app):
    """Registra las funciones de la base de datos con la aplicación Flask."""
    app.teardown_appcontext(close_db)