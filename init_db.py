import sqlite3
import os
from werkzeug.security import generate_password_hash

def init_db():
    """
    Inicializa la base de datos 'agenda.db', creando el esquema de tablas necesario,
    incluyendo roles de usuario y campos adicionales, y pre-cargando datos iniciales.
    """
    if os.path.exists('agenda.db'):
        os.remove('agenda.db')
        print("Base de datos anterior eliminada.")

    conn = sqlite3.connect('agenda.db')
    c = conn.cursor()

    print("Creando esquema de tablas...")
    # MODIFICADO: Se añaden campos a la tabla de usuarios
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      username    TEXT    NOT NULL UNIQUE,
      password    TEXT    NOT NULL,
      first_name  TEXT    NOT NULL,
      last_name   TEXT    NOT NULL,
      program_id  INTEGER,
      role        TEXT    NOT NULL DEFAULT 'visitante',
      FOREIGN KEY (program_id) REFERENCES programs (id)
    )''')
    
    # --- El resto de las tablas sin cambios ---
    c.execute('''
    CREATE TABLE IF NOT EXISTS school_cycles (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT    NOT NULL,
        start_date  TEXT    NOT NULL,
        end_date    TEXT    NOT NULL,
        is_active   INTEGER NOT NULL DEFAULT 0,
        cycle_type  TEXT    NOT NULL DEFAULT 'LIC'
    )''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS categories (
      id             INTEGER PRIMARY KEY AUTOINCREMENT,
      category       TEXT    NOT NULL,
      subcategory    TEXT,
      max_hours_week INTEGER NOT NULL,
      UNIQUE(category,subcategory)
    )''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS sedes (
      id   INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT    NOT NULL UNIQUE
    )''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS programs (
      id             INTEGER PRIMARY KEY AUTOINCREMENT,
      name           TEXT    NOT NULL UNIQUE,
      type           TEXT    NOT NULL,
      coordinator_id INTEGER REFERENCES teachers(id),
      sede_id        INTEGER REFERENCES sedes(id),
      especialidad   TEXT
    )''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS groups (
      id   INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT    NOT NULL UNIQUE
    )''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS teachers (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      name        TEXT    NOT NULL,
      category_id INTEGER NOT NULL REFERENCES categories(id)
    )''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS teacher_program (
      teacher_id INTEGER NOT NULL REFERENCES teachers(id),
      program_id INTEGER NOT NULL REFERENCES programs(id),
      PRIMARY KEY(teacher_id,program_id)
    )''')
    
    c.execute('''
      CREATE TABLE IF NOT EXISTS modules (
          id          INTEGER PRIMARY KEY AUTOINCREMENT,
          program_id  INTEGER NOT NULL REFERENCES programs(id),
          name        TEXT    NOT NULL,
          order_num   INTEGER
      )''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS subjects (
      id         INTEGER PRIMARY KEY AUTOINCREMENT,
      program_id INTEGER NOT NULL REFERENCES programs(id),
      clave      TEXT    NOT NULL,
      name       TEXT    NOT NULL,
      credits    INTEGER,
      module_id  INTEGER REFERENCES modules(id)
    )''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS schedule (
      id              INTEGER PRIMARY KEY AUTOINCREMENT,
      teacher_id      INTEGER NOT NULL REFERENCES teachers(id),
      subject_id      INTEGER NOT NULL,
      group_id        INTEGER NOT NULL REFERENCES groups(id),
      day             TEXT    NOT NULL,
      start_hour      INTEGER NOT NULL,
      end_hour        INTEGER NOT NULL,
      school_cycle_id INTEGER REFERENCES school_cycles(id)
    )''')

    print("Insertando datos iniciales...")

    # MODIFICADO: Se actualiza la creación del usuario admin
    admin_password = generate_password_hash('admin')
    c.execute(
        "INSERT INTO users (username, password, first_name, last_name, role) VALUES (?, ?, ?, ?, ?)",
        ('admin', admin_password, 'Usuario', 'Administrador', 'admin')
    )
    print("-> Usuario 'admin' con contraseña 'admin' creado.")
    
    # --- El resto de los datos iniciales sin cambios ---
    sedes_iniciales = [('Hueyapan',), ('Victoria',), ('Ayotoxco',), ('Teziutlan',), ('Huehuetla',), ('Zapotitlan',)]
    c.executemany('INSERT INTO sedes (name) VALUES (?)', sedes_iniciales)
    print(f"-> {len(sedes_iniciales)} sedes insertadas.")

    categorias_iniciales = [('BASE', 'TC', 18), ('BASE', 'MT', 12), ('INVITADO', None, 22), ('INTERINO', 'HC', 20)]
    c.executemany('INSERT INTO categories (category, subcategory, max_hours_week) VALUES (?, ?, ?)', categorias_iniciales)
    print(f"-> {len(categorias_iniciales)} categorías insertadas.")

    programas_iniciales = [
        ('Maestría en Educación Media Superior', 'MAE', None, None, 'Media Superior'),
        ('Maestría en Educación Básica', 'MAE', None, None, 'Básica'),
        ('Licenciatura en Educación e Innovación Pedagógica', 'LEIP', None, 4, None)
    ]
    c.executemany('INSERT INTO programs (name, type, coordinator_id, sede_id, especialidad) VALUES (?, ?, ?, ?, ?)', programas_iniciales)
    print(f"-> {len(programas_iniciales)} programas de ejemplo insertados.")

    conn.commit()
    conn.close()
    print("✅ Esquema de base de datos creado y datos iniciales cargados correctamente.")

if __name__ == '__main__':
    print("Ejecutando script de inicialización de base de datos...")
    init_db()

