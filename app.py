import sqlite3
import logging
import io
import pandas as pd
from collections import defaultdict
from flask import (
    Flask, render_template, request, redirect, url_for, flash, g, Response, session
)
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from collections import defaultdict
from datetime import time

from maestria_generator import PDFGenerator, MaestriaPDFGenerator, LeipPDFGenerator, MaestriaMediaSuperiorPDFGenerator
from oficio_generator import generar_oficio_maestria

# --- Módulos Personalizados (Simulados para evitar errores de importación) ---
try:
    from academic import generar_oficio_base
    from oficio_docx import generar_oficios_word_para_todos
    from oficio_generator import generar_oficio_individual, generar_reporte_todos_oficios
    from horario_generator import PDFGenerator
    from maestria_generator import PDFGenerator 
except ImportError:
    logging.warning("No se encontraron los módulos de generación de reportes. Se usarán funciones simuladas.")
    def generar_oficio_individual(teacher, df_asignaciones): return io.BytesIO(b"PDF simulado")
    def generar_oficios_word_para_todos(data): return io.BytesIO(b"DOCX simulado")
    class PDFGenerator:
        def prepare_and_generate_horario_pdf(self, db, pid, report_type, cycle_id):
            return io.BytesIO(b"Reporte PDF simulado."), "reporte.pdf", None

# --- Configuración de la Aplicación ---
app = Flask(__name__)
app.secret_key = 'CAMBIA_ESTA_CLAVE_POR_ALGO_SEGURO'
DB = 'agenda.db'
PER_PAGE = 10 

# ==============================================================================
# 2. GESTIÓN DE LA BASE DE DATOS Y AUTENTICACIÓN
# ==============================================================================

def get_db():
    if 'db' not in g:
        conn = sqlite3.connect(DB, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db

@app.teardown_appcontext
def close_db(exc):
    db = g.pop('db', None)
    if db:
        db.close()

# --- DECORADORES DE AUTENTICACIÓN ---

def login_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash("Por favor, inicie sesión para acceder a esta página.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapped

# --- NUEVO DECORADOR AÑADIDO ---
def admin_required(f):
    """
    Decorador que verifica si el usuario en sesión tiene el rol de 'admin'.
    Si no, lo redirige al dashboard con un mensaje de error.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('No tienes los permisos necesarios para realizar esta acción.', 'danger')
            return redirect(url_for('dashboard')) # O a la página principal que prefieras
        return f(*args, **kwargs)
    return decorated_function
# --- FIN DE LA MODIFICACIÓN ---

@app.route('/register', methods=('GET', 'POST'))
@login_required  # Requiere que el usuario esté logueado
@admin_required  # Y que además sea administrador
def register():
    """Permite a un administrador crear un nuevo usuario y asignarle un rol."""
    if request.method == 'POST':
        user = request.form['username'].strip()
        pwd = request.form['password']
        pwd_confirm = request.form['password_confirm']
        # Obtenemos el nuevo campo 'role' del formulario
        role = request.form.get('role')
        error = None
        if not user or not pwd:
            error = 'Usuario y contraseña son obligatorios.'
        elif pwd != pwd_confirm:
            error = 'Las contraseñas no coinciden.'
        elif role not in ['admin', 'visitante']:
            error = 'El rol seleccionado no es válido.'
        if error is None:
            db = get_db()
            try:
                # Se incluye el 'role' en la consulta SQL
                db.execute(
                    'INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
                    (user, generate_password_hash(pwd), role)
                )
                db.commit()
                flash(f'Usuario "{user}" creado exitosamente con el rol de {role}.', 'success')
                # Redirige a la gestión de usuarios para ver el resultado
                return redirect(url_for('manage_users'))
            except sqlite3.IntegrityError:
                error = f'El usuario "{user}" ya existe.'
        flash(error, 'danger')
    # Siempre se renderiza la plantilla, incluso si hay un error para que se muestre el flash.
    return render_template('register.html')

@app.route('/login', methods=('GET','POST'))
def login():
    if request.method == 'POST':
        user = request.form['username'].strip()
        pwd  = request.form['password']
        db = get_db()
        # --- MODIFICADO: Se pide explícitamente el rol ---
        row = db.execute('SELECT id, username, password, role FROM users WHERE username=?', (user,)).fetchone()
        
        if row is None or not check_password_hash(row['password'], pwd):
            flash('Credenciales inválidas.','danger')
        else:
            session.clear()
            session['user_id']   = row['id']
            session['username']  = row['username']
            # --- MODIFICADO: Se guarda el rol en la sesión ---
            session['role'] = row['role']
            return redirect(url_for('dashboard'))
            
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    session.clear()
    flash("Has cerrado sesión exitosamente.", "info")
    return redirect(url_for('login'))

# ==============================================================================
# 3. RUTAS PRINCIPALES Y CRUDs
# ==============================================================================

@app.route('/')
@login_required
def dashboard():
    """
    Esta es ahora la página de inicio.
    Carga y muestra directamente la plantilla del escritorio.
    """
    return render_template('dashboard.html')

    
@app.route('/users')
@login_required
@admin_required
def manage_users():
    """Muestra una lista de todos los usuarios para que el admin pueda gestionar sus roles."""
    db = get_db()
    # Obtenemos todos los usuarios excepto el admin actual (para no cambiarse el rol a sí mismo)
    users = db.execute(
        'SELECT id, username, role FROM users WHERE id != ? ORDER BY username',
        (session['user_id'],)
    ).fetchall()
    return render_template('manage_users.html', users=users)


@app.route('/users/edit_role/<int:id>', methods=('POST',))
@login_required
@admin_required
def edit_user_role(id):
    """Actualiza el rol de un usuario específico."""
    new_role = request.form.get('role')
    
    if new_role not in ['admin', 'visitante']:
        flash('Rol no válido.', 'danger')
    else:
        db = get_db()
        db.execute('UPDATE users SET role = ? WHERE id = ?', (new_role, id))
        db.commit()
        flash('Rol del usuario actualizado correctamente.', 'success')
        
    return redirect(url_for('manage_users'))

# --- CRUD para Ciclos Escolares ---
@app.route('/school_cycles')
@login_required
def school_cycles():
    db = get_db()
    cycles = db.execute('SELECT * FROM school_cycles ORDER BY cycle_type, start_date DESC').fetchall()
    active_cycles = db.execute('SELECT * FROM school_cycles WHERE is_active = 1').fetchall()

    # --- INICIO DE LA MODIFICACIÓN ---
    # Se define una lista de tipos de programa para usarla en el formulario.
    # Esto permite distinguir entre las diferentes maestrías.
    program_types = [
        {'value': 'LIC', 'name': 'Licenciatura (General)'},
        {'value': 'LEIP', 'name': 'LEIP'},
        {'value': 'MAE-MS', 'name': 'Maestría en Educación Media Superior'},
        {'value': 'MAE-B', 'name': 'Maestría en Educación Básica'}
    ]
    # --- FIN DE LA MODIFICACIÓN ---

    return render_template('school_cycles.html', 
                           cycles=cycles, 
                           active_cycles=active_cycles,
                           program_types=program_types) # Se pasa la lista a la plantilla


@app.route('/school_cycles/add', methods=['POST'])
@login_required
def add_school_cycle():
    db = get_db()
    name = request.form.get('name', '').strip()
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    cycle_type = request.form.get('cycle_type') # Ahora recibirá 'MAE-MS' o 'MAE-B'

    if not all([name, start_date, end_date, cycle_type]):
        flash('Todos los campos, incluido el tipo de ciclo, son obligatorios.', 'danger')
    else:
        try:
            db.execute(
                'INSERT INTO school_cycles (name, start_date, end_date, cycle_type) VALUES (?, ?, ?, ?)',
                (name, start_date, end_date, cycle_type)
            )
            db.commit()
            flash(f'Ciclo escolar "{name}" creado correctamente.', 'success')
        except db.IntegrityError:
            flash(f'Error: Ya existe un ciclo con características similares.', 'danger')
            
    return redirect(url_for('school_cycles'))

@app.route('/school_cycles/edit/<int:id>', methods=['POST'])
@login_required
def edit_school_cycle(id):
    db = get_db()
    name = request.form.get('name', '').strip()
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    cycle_type = request.form.get('cycle_type') # También recibirá los tipos específicos

    if not all([name, start_date, end_date, cycle_type]):
        flash('Todos los campos son obligatorios para editar.', 'danger')
    else:
        try:
            db.execute(
                'UPDATE school_cycles SET name = ?, start_date = ?, end_date = ?, cycle_type = ? WHERE id = ?',
                (name, start_date, end_date, cycle_type, id)
            )
            db.commit()
            flash('Ciclo escolar actualizado correctamente.', 'success')
        except db.Error as e:
            flash(f'Ocurrió un error al actualizar la base de datos: {e}', 'danger')

    return redirect(url_for('school_cycles'))

@app.route('/school_cycles/activate', methods=['POST'])
@login_required
def activate_school_cycle():
    db = get_db()
    cycle_id = request.form.get('cycle_id', type=int)
    
    cycle_to_activate = db.execute('SELECT cycle_type FROM school_cycles WHERE id = ?', (cycle_id,)).fetchone()

    if cycle_to_activate:
        cycle_type = cycle_to_activate['cycle_type']
        
        # Esta lógica ahora funciona perfectamente porque desactivará solo los ciclos
        # del mismo tipo específico (ej. 'MAE-MS') sin afectar a los otros ('MAE-B').
        db.execute('UPDATE school_cycles SET is_active = 0 WHERE cycle_type = ?', (cycle_type,))
        db.execute('UPDATE school_cycles SET is_active = 1 WHERE id = ?', (cycle_id,))
        
        db.commit()
        flash(f'Ciclo escolar activado para el tipo: {cycle_type}.', 'success')
    else:
        flash('Error: No se encontró el ciclo escolar a activar.', 'danger')
        
    return redirect(url_for('school_cycles'))

# Las rutas de eliminar y desactivar no necesitan cambios
@app.route('/school_cycles/delete', methods=['POST'])
@login_required
def delete_school_cycle():
    db = get_db()
    cycle_id = request.form.get('cycle_id', type=int)
    schedules = db.execute('SELECT 1 FROM schedule WHERE school_cycle_id = ? LIMIT 1', (cycle_id,)).fetchone()
    if schedules:
        flash('No se puede borrar el ciclo escolar porque tiene horarios asignados.', 'danger')
    else:
        cycle = db.execute('SELECT name FROM school_cycles WHERE id = ?', (cycle_id,)).fetchone()
        if cycle:
            db.execute('DELETE FROM school_cycles WHERE id = ?', (cycle_id,))
            db.commit()
            flash(f'Ciclo escolar "{cycle["name"]}" borrado correctamente.', 'success')
    return redirect(url_for('school_cycles'))

@app.route('/school_cycles/deactivate', methods=['POST'])
@login_required
def deactivate_school_cycle():
    db = get_db()
    cycle_id = request.form.get('cycle_id', type=int)
    db.execute('UPDATE school_cycles SET is_active = 0 WHERE id = ?', (cycle_id,))
    db.commit()
    flash('Ciclo escolar desactivado.', 'info')
    return redirect(url_for('school_cycles'))


# --- CRUD Programas ---# 

@app.route('/programs', methods=['GET'])
@login_required
def programs():
    db = get_db()

    # 1. Obtener los ciclos activos para mostrarlos en la cabecera de la página.
    active_cycles_raw = db.execute('SELECT * FROM school_cycles WHERE is_active = 1').fetchall()
    active_cycles = {cycle['cycle_type']: cycle for cycle in active_cycles_raw}

    # 2. --- CONSULTA ÚNICA Y OPTIMIZADA ---
    # Esta consulta obtiene todos los programas con todos sus datos y conteos de una sola vez.
    # Incluye un JOIN con la tabla 'sedes' para obtener el nombre de la sede.
    programs_with_counts = db.execute('''
        SELECT
            p.id, p.name, p.type, p.especialidad,
            s.name AS sede_name,      -- Obtiene el nombre de la sede desde la tabla 'sedes'
            coord.name AS coordinator,
            COUNT(DISTINCT tp.teacher_id) AS n_teachers,
            (
                (SELECT COUNT(id) FROM subjects WHERE program_id = p.id) +
                (SELECT COUNT(id) FROM modules WHERE program_id = p.id)
            ) AS n_subjects,
            COUNT(DISTINCT sc.id) AS n_schedules
        FROM
            programs p
        LEFT JOIN
            sedes s ON p.sede_id = s.id -- JOIN para obtener el nombre de la sede
        LEFT JOIN
            teachers coord ON p.coordinator_id = coord.id
        LEFT JOIN
            teacher_program tp ON p.id = tp.program_id
        LEFT JOIN (
            -- Une subjects y modules para poder contar los horarios de ambos
            SELECT id, program_id FROM subjects
            UNION ALL
            SELECT id, program_id FROM modules
        ) AS schedulable_items ON p.id = schedulable_items.program_id
        LEFT JOIN
            schedule sc ON schedulable_items.id = sc.subject_id
        GROUP BY
            p.id
        ORDER BY
            p.type, p.name
    ''').fetchall()

    # 3. Pasa la lista procesada y los ciclos activos a la plantilla.
    return render_template('programs.html', programs=programs_with_counts, active_cycles=active_cycles)

@app.route('/programs/new', methods=('GET','POST'))
@app.route('/programs/edit/<int:id>', methods=('GET','POST'))
@login_required
def program_form(id=None):
    db = get_db()
    prog = None
    if id:
        prog = db.execute('SELECT * FROM programs WHERE id=?', (id,)).fetchone()

    if request.method=='POST':
        name  = request.form['name'].strip()
        ptype = request.form['type']
        
        # --- INICIO DE LA CORRECCIÓN EN EL MANEJO DEL FORMULARIO ---
        # 1. Se leen los IDs del formulario de forma segura, evitando errores si están vacíos.
        coord_id = request.form.get('coordinator_id', type=int) if request.form.get('coordinator_id') else None
        
        # 2. Se define explícitamente qué campos se aplican a cada tipo de programa.
        #    Ahora la sede es válida para LIC, LEIP y MAE.
        if ptype in ['LIC', 'LEIP', 'MAE']:
            sede_id = request.form.get('sede_id', type=int) if request.form.get('sede_id') else None
        else:
            sede_id = None

        if ptype == 'MAE':
            especialidad = request.form.get('especialidad', '').strip()
        else:
            especialidad = None
        # --- FIN DE LA CORRECCIÓN ---

        if not name:
            flash('El nombre es obligatorio.','danger')
        else:
            try:
                if prog:
                    # Se actualizan las columnas correctas
                    db.execute('UPDATE programs SET name=?, type=?, coordinator_id=?, sede_id=?, especialidad=? WHERE id=?',
                               (name, ptype, coord_id, sede_id, especialidad, id))
                else:
                    # Se insertan los datos en las columnas correctas
                    db.execute('INSERT INTO programs(name, type, coordinator_id, sede_id, especialidad) VALUES (?,?,?,?,?)',
                               (name, ptype, coord_id, sede_id, especialidad))
                db.commit()
                flash(f'Programa "{name}" guardado correctamente.', 'success')
                return redirect(url_for('programs'))
            except db.IntegrityError:
                flash(f'Error: El programa "{name}" ya existe.', 'danger')

    # --- INICIO DE LA CORRECCIÓN EN LA CARGA DE DATOS ---
    # 4. Se obtienen los datos de las sedes para llenar el menú desplegable
    teachers = db.execute('SELECT id, name FROM teachers ORDER BY name').fetchall()
    sedes = db.execute('SELECT id, name FROM sedes ORDER BY name').fetchall()
    # --- FIN DE LA CORRECCIÓN ---

    return render_template(
        'program_form.html', 
        program=prog, 
        teachers=teachers, 
        sedes=sedes  # 5. Se pasa la lista de sedes a la plantilla
    )
    
    ###### ----PARTE UNO ---- ####

@app.route('/programs/delete', methods=['POST'])
@login_required
def delete_program():
    db = get_db()
    program_id = request.form.get('program_id', type=int)
    if not program_id:
        flash("ID de programa no proporcionado.", "danger")
        return redirect(url_for('programs'))
    
    prog = db.execute('SELECT * FROM programs WHERE id = ?', (program_id,)).fetchone()
    if prog is None:
        flash(f"Programa con id={program_id} no existe.", "danger")
        return redirect(url_for('programs'))

    # Aquí podrías añadir validaciones (ej. no borrar si tiene materias)
    
    db.execute('DELETE FROM programs WHERE id = ?', (program_id,))
    db.commit()
    flash(f'Programa "{prog["name"]}" borrado correctamente.', "success")
    return redirect(url_for('programs'))

# <<< FIN: RUTAS REINTEGRADAS >>>

# --- CRUD Docentes ---

@app.route('/teachers', methods=('GET', 'POST'))
@login_required
def teachers():
    """
    Maneja la visualización (GET) y creación (POST) de docentes.
    """
    db = get_db()

    # Lógica para crear un nuevo docente (método POST)
    if request.method == 'POST':
        name = request.form['name'].strip()
        category_id = request.form.get('category_id', type=int)
        error = None

        if not name:
            error = 'El nombre es obligatorio.'
        elif not category_id:
            error = 'La categoría es obligatoria.'

        if error is None:
            try:
                # Verificar si el docente ya existe para evitar duplicados
                existing_teacher = db.execute(
                    'SELECT id FROM teachers WHERE UPPER(name) = ?', (name.upper(),)
                ).fetchone()

                if existing_teacher:
                    flash(f"El docente '{name}' ya existe.", 'danger')
                else:
                    db.execute(
                        'INSERT INTO teachers (name, category_id) VALUES (?, ?)',
                        (name, category_id)
                    )
                    db.commit()
                    flash('Docente creado exitosamente.', 'success')
            except db.Error as e:
                flash(f'Ocurrió un error en la base de datos: {e}', 'danger')
            # Redirigir para evitar reenvíos del formulario, manteniendo los filtros
            return redirect(url_for('teachers', q=request.args.get('q',''), page=request.args.get('page',1)))
        
        flash(error, 'danger')

    # Lógica para mostrar la lista de docentes (método GET)
    active_cycle = db.execute('SELECT * FROM school_cycles WHERE is_active = 1').fetchone()
    active_cycle_id = active_cycle['id'] if active_cycle else -1
    
    q = request.args.get('q', '', type=str).strip()
    page = request.args.get('page', 1, type=int)
    
    where = ''
    params = []
    if q:
        # La búsqueda ahora incluye nombre del docente o categoría
        where = 'WHERE UPPER(t.name) LIKE ? OR UPPER(c.category) LIKE ?'
        search_term = f'%{q.upper()}%'
        params.extend([search_term, search_term])

    count_query = f"SELECT COUNT(t.id) FROM teachers t JOIN categories c ON t.category_id = c.id {where}"
    total = db.execute(count_query, params).fetchone()[0]
    pages = (total + PER_PAGE - 1) // PER_PAGE if total > 0 else 1
    offset = (page - 1) * PER_PAGE

    # Consulta actualizada para obtener todos los campos necesarios para la plantilla
    teachers_query = f"""
        SELECT t.id, t.name, t.category_id, c.category, c.subcategory, c.max_hours_week
        FROM teachers t JOIN categories c ON t.category_id = c.id 
        {where} 
        ORDER BY t.name LIMIT ? OFFSET ?
    """
    teachers_rows = db.execute(teachers_query, params + [PER_PAGE, offset]).fetchall()

    teachers_with_assignments = []
    for teacher in teachers_rows:
        # Obtener los programas asignados al docente en el ciclo activo
        assignments = db.execute("""
            SELECT p.id as program_id, p.name as program_name FROM schedule sc
            JOIN subjects sb ON sc.subject_id = sb.id
            JOIN programs p ON sb.program_id = p.id
            WHERE sc.teacher_id = ? AND sc.school_cycle_id = ?
            GROUP BY p.id, p.name ORDER BY p.name
        """, (teacher['id'], active_cycle_id)).fetchall()
        
        # Construir el diccionario con todos los datos para la plantilla
        teachers_with_assignments.append({
            'id': teacher['id'], 
            'name': teacher['name'],
            'category_id': teacher['category_id'], # Necesario para el modal de edición
            'category': teacher['category'], 
            'subcategory': teacher['subcategory'],
            'max_hours_week': teacher['max_hours_week'], # Nuevo campo para la tabla
            'assignments': assignments
        })

    # Consulta de categorías actualizada para los modales
    categories = db.execute('SELECT id, category, subcategory FROM categories ORDER BY category, subcategory').fetchall()
    
    return render_template(
        'teachers.html', 
        items=teachers_with_assignments, 
        categories=categories, 
        q=q, 
        page=page, 
        pages=pages, 
        active_cycle=active_cycle
    )

@app.route('/teachers/edit/<int:id>', methods=('POST',))
@login_required
def edit_teacher(id):
    """
    Maneja la edición de un docente existente.
    """
    db = get_db()
    name = request.form['name'].strip()
    category_id = request.form.get('category_id', type=int)
    
    if not name or not category_id:
        flash('Nombre y categoría son obligatorios.', 'danger')
    else:
        db.execute('UPDATE teachers SET name=?, category_id=? WHERE id=?', (name, category_id, id))
        db.commit()
        flash('Docente actualizado exitosamente.', 'success')
        
    # Mantener los parámetros de búsqueda y paginación al redirigir
    return redirect(url_for('teachers', q=request.args.get('q',''), page=request.args.get('page',1)))

@app.route('/teachers/delete/<int:id>', methods=('POST',))
@login_required
def delete_teacher(id):
    """
    Maneja la eliminación de un docente.
    """
    db = get_db()
    # Validar si el docente tiene asignaciones antes de eliminar
    schedules = db.execute('SELECT 1 FROM schedule WHERE teacher_id = ? LIMIT 1', (id,)).fetchone()
    
    if schedules:
        flash('No se puede eliminar el docente porque tiene horarios asignados.', 'danger')
    else:
        db.execute('DELETE FROM teachers WHERE id=?', (id,))
        db.commit()
        flash('Docente eliminado.', 'info')
        
    # Mantener los parámetros de búsqueda y paginación al redirigir
    return redirect(url_for('teachers', q=request.args.get('q',''), page=request.args.get('page',1)))

## REPORTES GENERALES HORARIOS DE CLASES ##
@app.route('/program/<int:pid>/school_cycle/<int:school_cycle_id>/report')
@login_required
def generar_reporte_unificado(pid, school_cycle_id):
    """
    Genera el reporte de horario para cualquier programa (Licenciatura, LEIP o Maestría).
    Selecciona dinámicamente el generador de PDF correcto según el tipo de programa.
    """
    db = get_db()
    
    # 1. Obtener la información del programa para decidir qué generador usar
    program = db.execute('SELECT type, especialidad FROM programs WHERE id = ?', (pid,)).fetchone()
    if not program:
        flash("Programa no encontrado.", "danger")
        return redirect(url_for('index'))

    # 2. Lógica de "despacho": seleccionar la clase generadora correcta
    generator_class = None
    program_type = program['type']
    
    if program_type == 'LEIP':
        generator_class = LeipPDFGenerator
    elif program_type == 'MAE':
        if program['especialidad'] == 'Media Superior':
            generator_class = MaestriaMediaSuperiorPDFGenerator
        else: # Asumimos que el resto son 'Básica' u otra maestría general
            generator_class = MaestriaPDFGenerator
    else: # Por defecto, para cualquier otra Licenciatura ('LIC')
        generator_class = PDFGenerator

    # 3. Crear una instancia y generar el PDF
    # (Asegúrate de haber renombrado el método principal a "generate" en tus clases)
    generator = generator_class()
    buffer, filename, error = generator.generate(db, pid, school_cycle_id)
    
    # 4. Manejar errores y devolver la respuesta
    if error:
        flash(error, 'warning')
        return redirect(url_for('calendar', pid=pid, school_cycle_id=school_cycle_id))

    return Response(
        buffer,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment;filename="{filename}"'}
    )

#################################################################################
# — Asignar Docentes a Programas ——————————————————————
# — Asignar varios docentes con checkbox y buscador ————————

@app.route('/program/<int:pid>/teachers/assign', methods=('GET','POST'))
@login_required
def assign_teachers(pid):
    db = get_db()

    # POST: recibimos una lista de teacher_ids a asignar
    if request.method == 'POST':
        sel = request.form.getlist('teacher_ids')
        if not sel:
            flash('Selecciona al menos un docente.', 'warning')
        else:
            count = 0
            for tid in sel:
                try:
                    db.execute(
                      'INSERT OR IGNORE INTO teacher_program(teacher_id,program_id) VALUES (?,?)',
                      (int(tid), pid)
                    )
                    count += 1
                except:
                    pass
            db.commit()
            flash(f'{count} docente(s) asignado(s).', 'success')
        return redirect(url_for('assign_teachers', pid=pid))

    # GET: mostrarmos un listado paginado y filtrable de docentes NO aún asignados
    q    = request.args.get('q','').strip()
    page = request.args.get('page',1,type=int)
    per_page = 10
    params = [pid]
    where = 'WHERE t.id NOT IN (SELECT teacher_id FROM teacher_program WHERE program_id=?)'
    if q:
        where += ' AND t.name LIKE ?'
        params.append(f'%{q}%')

    total = db.execute(
        f'SELECT COUNT(*) FROM teachers t {where}',
        params
    ).fetchone()[0]
    pages = (total + per_page - 1)//per_page
    offset = (page-1)*per_page

    teachers = db.execute(f'''
      SELECT t.id, t.name
      FROM teachers t
      {where}
      ORDER BY t.name
      LIMIT ? OFFSET ?
    ''', params + [per_page, offset]).fetchall()

    prog = db.execute('SELECT name FROM programs WHERE id=?',(pid,)).fetchone()
    return render_template('teacher_assign.html',
                           program=prog['name'],
                           teachers=teachers,
                           q=q, page=page, pages=pages)


# — Ver y quitar docentes asignados ————————————————————
@app.route('/program/<int:pid>/teachers', methods=('GET',))
@login_required
def list_teachers(pid):
    db = get_db()
    prog = db.execute('SELECT name FROM programs WHERE id=?',(pid,)).fetchone()
    docs = db.execute('''
      SELECT t.id, t.name
      FROM teachers t
      JOIN teacher_program tp ON tp.teacher_id=t.id
      WHERE tp.program_id=?
      ORDER BY t.name
    ''',(pid,)).fetchall()
    return render_template('teacher_list.html',
                           program=prog['name'],
                           teachers=docs)


@app.route('/program/<int:pid>/teachers/delete/<int:tid>', methods=('POST',))
@login_required
def delete_teacher_program(pid, tid):
    db = get_db()
    db.execute('DELETE FROM teacher_program WHERE program_id=? AND teacher_id=?',
               (pid, tid))
    db.commit()
    flash('Docente removido de este programa.', 'info')
    return redirect(url_for('list_teachers', pid=pid))

# -- ASIGNACIÓN DE OFICIOS Y DESCARGA DE CARGAS ACADEMICAS -- ACTUALIZACION 
@app.route('/program/<int:pid>/teacher/<int:tid>/school_cycle/<int:school_cycle_id>/oficio')
@login_required
def generar_oficio_pdf(pid, tid, school_cycle_id): # <-- 1. Se añade school_cycle_id
    db = get_db()

    cycle = db.execute('SELECT * FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
    if not cycle:
        flash("Ciclo escolar no encontrado.", "danger")
        return redirect(url_for('calendar', pid=pid))

    teacher = db.execute(
        'SELECT t.id, t.name, c.category FROM teachers t JOIN categories c ON t.category_id = c.id WHERE t.id = ?', 
        (tid,)
    ).fetchone()
    if not teacher:
        flash('Docente no encontrado.', 'danger')
        return redirect(url_for('calendar', pid=pid))

    assignments_query = """
        SELECT sb.clave, sb.name AS subject, sc.day,
               printf('%02d:00', sc.start_hour) AS start, printf('%02d:00', sc.end_hour) AS end,
               g.name AS semestre, p.name AS licenciatura
        FROM schedule sc
        JOIN subjects sb ON sc.subject_id = sb.id JOIN groups g ON sc.group_id = g.id 
        JOIN programs p ON sb.program_id = p.id
        WHERE sc.teacher_id = ? AND sb.program_id = ? AND sc.school_cycle_id = ?
        ORDER BY sc.day, sc.start_hour
    """
    # 3. Se usa el parámetro de la función en la consulta
    asignaciones = db.execute(assignments_query, (tid, pid, school_cycle_id)).fetchall()

    if not asignaciones:
        flash(f'El docente {teacher["name"]} no tiene asignaciones en este programa para el ciclo seleccionado.', 'warning')
        return redirect(url_for('calendar', pid=pid, school_cycle_id=school_cycle_id))

    df_asignaciones = pd.DataFrame(asignaciones, columns=['clave', 'subject', 'day', 'start', 'end', 'semestre', 'licenciatura'])
    
    # Asegúrate de que tu función generadora de oficios acepte el objeto 'cycle'
    pdf_buffer = generar_oficio_individual(teacher, df_asignaciones, cycle)
    
    filename = f"Oficio_{teacher['name'].replace(' ', '_')}_{cycle['name']}.pdf"
    
    return Response(
        pdf_buffer, 
        mimetype='application/pdf', 
        headers={'Content-Disposition': f'attachment;filename="{filename}"'}
    )

###### MAESTRIA  BASICA ####
@app.route('/program/maestria/<int:pid>/teacher/<int:tid>/school_cycle/<int:school_cycle_id>/oficio')
@login_required
def generar_oficio_maestria_pdf(pid, tid, school_cycle_id):
    """
    Genera el OFICIO DE ASIGNACIÓN para un docente de maestría en un ciclo específico.
    """
    db = get_db()
    
    # 1. Obtiene el ciclo escolar (sin cambios)
    cycle = db.execute('SELECT * FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
    if not cycle:
        flash("Ciclo escolar no encontrado.", "danger")
        return redirect(url_for('calendar', pid=pid))

    # 2. Obtiene los datos del docente (sin cambios)
    teacher = db.execute(
        'SELECT t.id, t.name, c.category FROM teachers t JOIN categories c ON t.category_id = c.id WHERE t.id = ?', 
        (tid,)
    ).fetchone()
    if not teacher:
        flash('Docente no encontrado.', 'danger')
        return redirect(url_for('calendar', pid=pid))

    # --- INICIA LA CORRECCIÓN EN LA CONSULTA SQL ---
    # 3. Obtiene las asignaciones del docente para ese programa y ciclo
    assignments_query = """
        SELECT m.order_num AS clave, m.name AS subject, sc.day,
               printf('%02d:00', sc.start_hour) AS start, printf('%02d:00', sc.end_hour) AS end,
               g.name AS semestre, p.name AS licenciatura
        FROM schedule sc
        JOIN modules m ON sc.subject_id = m.id
        JOIN groups g ON sc.group_id = g.id 
        JOIN programs p ON m.program_id = p.id -- Se une a través de modules
        WHERE sc.teacher_id = ? AND m.program_id = ? AND sc.school_cycle_id = ? -- Se filtra por modules
        ORDER BY sc.day, sc.start_hour
    """
    asignaciones = db.execute(assignments_query, (tid, pid, school_cycle_id)).fetchall()
    # --- TERMINA LA CORRECCIÓN EN LA CONSULTA SQL ---

    if not asignaciones:
        flash(f'El docente {teacher["name"]} no tiene asignaciones en esta maestría para el ciclo seleccionado.', 'warning')
        return redirect(url_for('calendar', pid=pid, school_cycle_id=school_cycle_id))

    df_asignaciones = pd.DataFrame(asignaciones, columns=['clave', 'subject', 'day', 'start', 'end', 'semestre', 'licenciatura'])
    
    # 4. Llama a la función específica para generar oficios de MAESTRÍA (sin cambios)
    pdf_buffer = generar_oficio_maestria(teacher, df_asignaciones, cycle)
    
    filename = f"Oficio_Maestria_{teacher['name'].replace(' ', '_')}_{cycle['name']}.pdf"
    
    # 5. Envía el archivo PDF generado (sin cambios)
    return Response(
        pdf_buffer, 
        mimetype='application/pdf', 
        headers={'Content-Disposition': f'attachment;filename="{filename}"'}
    )
###### MAESTRIA  SUPERIOR ####
@app.route('/program/maestria_media_superior/<int:pid>/teacher/<int:tid>/school_cycle/<int:school_cycle_id>/oficio')
@login_required
def generar_oficio_maestria_media_superior_pdf(pid, tid, school_cycle_id):
    """
    Genera el OFICIO DE ASIGNACIÓN para un docente de Maestría en Educación Media Superior.
    """
    db = get_db()
    
    cycle = db.execute('SELECT * FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
    if not cycle:
        flash("Ciclo escolar no encontrado.", "danger")
        return redirect(url_for('calendar', pid=pid))

    teacher = db.execute(
        'SELECT t.id, t.name, c.category FROM teachers t JOIN categories c ON t.category_id = c.id WHERE t.id = ?', 
        (tid,)
    ).fetchone()
    if not teacher:
        flash('Docente no encontrado.', 'danger')
        return redirect(url_for('calendar', pid=pid))

    assignments_query = """
        SELECT m.order_num AS clave, m.name AS subject, sc.day,
               printf('%02d:00', sc.start_hour) AS start, printf('%02d:00', sc.end_hour) AS end,
               g.name AS semestre, p.name AS licenciatura
        FROM schedule sc
        JOIN modules m ON sc.subject_id = m.id
        JOIN groups g ON sc.group_id = g.id 
        JOIN programs p ON m.program_id = p.id
        WHERE sc.teacher_id = ? AND m.program_id = ? AND sc.school_cycle_id = ?
        ORDER BY sc.day, sc.start_hour
    """
    asignaciones = db.execute(assignments_query, (tid, pid, school_cycle_id)).fetchall()

    if not asignaciones:
        flash(f'El docente {teacher["name"]} no tiene asignaciones en esta maestría para el ciclo seleccionado.', 'warning')
        return redirect(url_for('calendar', pid=pid, school_cycle_id=school_cycle_id))

    df_asignaciones = pd.DataFrame(asignaciones)
    
    flash('La función para generar el oficio de Media Superior aún no está implementada.', 'info')
    return redirect(url_for('calendar', pid=pid, school_cycle_id=school_cycle_id))

@app.route('/program/<int:pid>/all_oficios_report')
@login_required
def download_all_oficios_by_program(pid):
    db = get_db()
    cycle_id = request.args.get('cycle_id', type=int)
    if not cycle_id:
        flash("Se requiere un ciclo escolar para generar el reporte.", "danger")
        return redirect(url_for('calendar', pid=pid))

    cycle = db.execute('SELECT * FROM school_cycles WHERE id = ?', (cycle_id,)).fetchone()
    if not cycle:
        flash("Ciclo escolar no encontrado.", "danger")
        return redirect(url_for('calendar', pid=pid))

    program = db.execute('SELECT name FROM programs WHERE id = ?', (pid,)).fetchone()
    if not program:
        return "Programa no encontrado", 404

    unique_teachers_query = """
        SELECT DISTINCT t.id, t.name, c.category FROM teachers t
        JOIN categories c ON t.category_id = c.id JOIN schedule sc ON t.id = sc.teacher_id
        JOIN subjects sb ON sc.subject_id = sb.id
        WHERE sb.program_id = ? AND sc.school_cycle_id = ? ORDER BY t.name
    """
    teachers_list = db.execute(unique_teachers_query, (pid, cycle_id)).fetchall()

    if not teachers_list:
        flash(f'No hay docentes con asignaciones en {program["name"]} para este ciclo escolar.', 'warning')
        return redirect(url_for('calendar', pid=pid, cycle_id=cycle_id))

    data_para_reporte = []
    column_names = ['clave', 'subject', 'day', 'start', 'end', 'semestre', 'licenciatura']

    for teacher in teachers_list:
        assignments_query = """
            SELECT sb.clave, sb.name AS subject, sc.day,
                   printf('%02d:00', sc.start_hour) AS start, printf('%02d:00', sc.end_hour) AS end,
                   g.name AS semestre, p.name AS licenciatura
            FROM schedule sc
            JOIN subjects sb ON sc.subject_id = sb.id JOIN groups g ON sc.group_id = g.id JOIN programs p ON sb.program_id = p.id
            WHERE sc.teacher_id = ? AND sb.program_id = ? AND sc.school_cycle_id = ?
            ORDER BY sc.day, sc.start_hour
        """
        asignaciones = db.execute(assignments_query, (teacher['id'], pid, cycle_id)).fetchall()
        
        if asignaciones:
            df_asignaciones = pd.DataFrame(asignaciones, columns=column_names)
            data_para_reporte.append( (teacher, df_asignaciones) )

    if not data_para_reporte:
        flash(f'No se pudo generar el reporte para {program["name"]}.', 'warning')
        return redirect(url_for('calendar', pid=pid, cycle_id=cycle_id))
    
    pdf_buffer = generar_reporte_todos_oficios(data_para_reporte, cycle)
    filename = f"Oficios_{program['name'].replace(' ', '_')}_{cycle['name']}.pdf"
    return Response(pdf_buffer, mimetype='application/pdf', headers={'Content-Disposition': f'attachment;filename={filename}'})

@app.route('/program/leip/<int:pid>/teacher/<int:tid>/school_cycle/<int:school_cycle_id>/oficio')
@login_required
def generar_oficio_leip_pdf(pid, tid, school_cycle_id):
    """
    Genera el OFICIO DE ASIGNACIÓN para un docente de LEIP en un ciclo específico.
    """
    db = get_db()
    
    # 1. Obtiene el ciclo escolar
    cycle = db.execute('SELECT * FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
    if not cycle:
        flash("Ciclo escolar no encontrado.", "danger")
        return redirect(url_for('calendar', pid=pid))

    # 2. Obtiene los datos del docente
    teacher = db.execute(
        'SELECT t.id, t.name, c.category FROM teachers t JOIN categories c ON t.category_id = c.id WHERE t.id = ?', 
        (tid,)
    ).fetchone()
    if not teacher:
        flash('Docente no encontrado.', 'danger')
        return redirect(url_for('calendar', pid=pid))

    # 3. Obtiene las asignaciones del docente (consulta a la tabla 'subjects')
    assignments_query = """
        SELECT sb.clave, sb.name AS subject, sc.day,
               printf('%02d:00', sc.start_hour) AS start, printf('%02d:00', sc.end_hour) AS end,
               g.name AS semestre, p.name AS licenciatura
        FROM schedule sc
        JOIN subjects sb ON sc.subject_id = sb.id
        JOIN groups g ON sc.group_id = g.id 
        JOIN programs p ON sb.program_id = p.id
        WHERE sc.teacher_id = ? AND sb.program_id = ? AND sc.school_cycle_id = ?
        ORDER BY sc.day, sc.start_hour
    """
    asignaciones = db.execute(assignments_query, (tid, pid, school_cycle_id)).fetchall()

    if not asignaciones:
        flash(f'El docente {teacher["name"]} no tiene asignaciones en este programa LEIP para el ciclo seleccionado.', 'warning')
        return redirect(url_for('calendar', pid=pid, school_cycle_id=school_cycle_id))

    df_asignaciones = pd.DataFrame(asignaciones, columns=['clave', 'subject', 'day', 'start', 'end', 'semestre', 'licenciatura'])
    
    # 4. Llama a una función generadora de oficios. 
    #    Asegúrate de tener una función como 'generar_oficio_individual' o una específica para LEIP.
    pdf_buffer = generar_oficio_individual(teacher, df_asignaciones, cycle)
    
    filename = f"Oficio_LEIP_{teacher['name'].replace(' ', '_')}_{cycle['name']}.pdf"
    
    # 5. Envía el archivo PDF generado para su descarga
    return Response(
        pdf_buffer, 
        mimetype='application/pdf', 
        headers={'Content-Disposition': f'attachment;filename="{filename}"'}
    )

# — CRUD Asignaturas ——————————————————————————————
# — CRUD Asignaturas con búsqueda, paginación y modales —————————

@app.route('/subjects', methods=('GET','POST'))
@login_required
def subjects():
    db = get_db()

    # --- 1) Alta de asignatura ---
    if request.method == 'POST' and request.form.get('action')=='create':
        prog_id = request.form.get('program_id', type=int)
        clave   = request.form['clave'].strip()
        name    = request.form['name'].strip()
        creds   = request.form.get('credits', type=int)

        if not prog_id or not clave or not name:
            flash('Programa, clave y nombre son obligatorios.', 'danger')
        else:
            # Evitar duplicados: misma clave en el mismo programa
            exists = db.execute(
                'SELECT 1 FROM subjects WHERE program_id=? AND clave=?',
                (prog_id, clave)
            ).fetchone()
            if exists:
                flash('Ya existe una asignatura con esa clave en el programa.', 'warning')
            else:
                db.execute(
                  'INSERT INTO subjects(program_id,clave,name,credits) VALUES (?,?,?,?)',
                  (prog_id, clave, name, creds)
                )
                db.commit()
                flash('Asignatura creada.', 'success')
                return redirect(url_for('subjects', **request.args))

    # Parámetros de búsqueda y paginación
    q      = request.args.get('q', '', type=str).strip()
    page   = request.args.get('page', 1, type=int)
    per_pg = 10
    where  = ''
    params = []

    if q:
        where   = 'WHERE (p.name LIKE ? OR s.clave LIKE ? OR s.name LIKE ?)'
        like_q  = f'%{q}%'
        params += [like_q, like_q, like_q]

    # Total registros
    total = db.execute(
        f'SELECT COUNT(*) FROM subjects s JOIN programs p ON p.id=s.program_id {where}',
        params
    ).fetchone()[0]
    pages  = (total + per_pg - 1)//per_pg
    offset = (page - 1)*per_pg

    # --- 2) Listado paginado ---
    items = db.execute(f'''
        SELECT s.id, s.clave, s.name AS subj_name, s.credits, p.id AS prog_id, p.name AS prog_name
        FROM subjects s
        JOIN programs p ON p.id = s.program_id
        {where}
        ORDER BY p.name, s.clave
        LIMIT ? OFFSET ?
    ''', params + [per_pg, offset]).fetchall()

    # --- 3) Catálogo de programas para los modales ---
    programs = db.execute('SELECT id,name FROM programs ORDER BY name').fetchall()

    return render_template('subjects.html',
                           items=items,
                           programs=programs,
                           q=q, page=page, pages=pages)


@app.route('/subjects/edit/<int:id>', methods=('POST',))
@login_required
def edit_subject(id):
    db = get_db()
    prog_id = request.form.get('program_id', type=int)
    clave   = request.form['clave'].strip()
    name    = request.form['name'].strip()
    creds   = request.form.get('credits', type=int)

    if not prog_id or not clave or not name:
        flash('Programa, clave y nombre son obligatorios.', 'danger')
    else:
        exists = db.execute(
            'SELECT 1 FROM subjects WHERE program_id=? AND clave=? AND id<>?',
            (prog_id, clave, id)
        ).fetchone()
        if exists:
            flash('Ya existe una asignatura con esa clave en el programa.', 'warning')
        else:
            db.execute('''
              UPDATE subjects
              SET program_id=?, clave=?, name=?, credits=?
              WHERE id=?
            ''', (prog_id, clave, name, creds, id))
            db.commit()
            flash('Asignatura actualizada.', 'success')

        return redirect(url_for('subjects', q=request.args.get('q',''), page=request.args.get('page',1)))


@app.route('/subjects/delete/<int:id>', methods=('POST',))
@login_required
def delete_subject(id):
    db = get_db()
    db.execute('DELETE FROM subjects WHERE id=?', (id,))
    db.commit()
    flash('Asignatura eliminada.', 'info')
    return redirect(url_for('subjects', q=request.args.get('q',''), page=request.args.get('page',1)))

# — CRUD Grupos ——————————————————————————————
@app.route('/groups', methods=['GET', 'POST'])
@login_required
def groups():
    db = get_db()
    
    # Lógica para CREAR un nuevo grupo (cuando el formulario envía por POST)
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            flash('El nombre del grupo es obligatorio.', 'warning')
        else:
            exists = db.execute('SELECT id FROM groups WHERE name = ?', (name,)).fetchone()
            if exists:
                flash(f'El grupo "{name}" ya existe.', 'danger')
            else:
                db.execute('INSERT INTO groups (name) VALUES (?)', (name,))
                db.commit()
                flash(f'Grupo "{name}" creado exitosamente.', 'success')
        return redirect(url_for('groups'))

    # Lógica para MOSTRAR la lista (cuando se accede por GET)
    q = request.args.get('q', '', type=str).strip()
    page = request.args.get('page', 1, type=int)
    
    params = []
    where_clause = ''
    if q:
        where_clause = 'WHERE name LIKE ?'
        params.append(f'%{q}%')

    total_query = f'SELECT COUNT(id) FROM groups {where_clause}'
    total = db.execute(total_query, params).fetchone()[0]

    pages = (total + PER_PAGE - 1) // PER_PAGE if total > 0 else 1
    if page > pages: page = pages
    if page < 1: page = 1
    offset = (page - 1) * PER_PAGE

    query = f'SELECT id, name FROM groups {where_clause} ORDER BY name LIMIT ? OFFSET ?'
    items = db.execute(query, params + [PER_PAGE, offset]).fetchall()

    return render_template('groups.html', items=items, q=q, page=page, pages=pages)


# --- RUTA PARA EDITAR UN GRUPO ---
# PUNTO CLAVE: Asegúrate de que esta función se llame exactamente 'edit_group'.
@app.route('/groups/edit/<int:id>', methods=['POST'])
@login_required
def edit_group(id):
    name = request.form.get('name', '').strip()
    if not name:
        flash('El nombre no puede estar vacío.', 'warning')
    else:
        db = get_db()
        exists = db.execute('SELECT id FROM groups WHERE name = ? AND id != ?', (name, id)).fetchone()
        if exists:
            flash(f'El nombre de grupo "{name}" ya está en uso.', 'danger')
        else:
            db.execute('UPDATE groups SET name = ? WHERE id = ?', (name, id))
            db.commit()
            flash('Grupo actualizado correctamente.', 'success')

    q = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    return redirect(url_for('groups', q=q, page=page))


# --- RUTA PARA ELIMINAR UN GRUPO ---
@app.route('/groups/delete/<int:id>', methods=['POST'])
@login_required
def delete_group(id):
    db = get_db()
    db.execute('DELETE FROM groups WHERE id = ?', (id,))
    db.commit()
    flash('Grupo eliminado.', 'success')
    
    q = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    return redirect(url_for('groups', q=q, page=page))

# — CRUD Disponibilidad de Docentes (búsqueda, paginación y modales) ———
@app.route('/availability', methods=('GET','POST'))
@login_required
def availability():
    db = get_db()

    # --- 1) Crear disponibilidad ---
    if request.method == 'POST' and request.form.get('action')=='create':
        teacher_id = request.form.get('teacher_id', type=int)
        day        = request.form['day']
        start_hr   = request.form.get('start_hour', type=int)
        end_hr     = request.form.get('end_hour',   type=int)

        # Validaciones
        if not teacher_id or not day or start_hr is None or end_hr is None:
            flash('Todos los campos son obligatorios.', 'danger')
        elif start_hr < 8 or end_hr > 20 or start_hr >= end_hr:
            flash('Horas válidas de 8 a 20 y inicio < fin.', 'danger')
        else:
            # Evitar duplicados idénticos
            exists = db.execute(
                '''SELECT 1 FROM availability
                   WHERE teacher_id=? AND day=? 
                     AND start_hour=? AND end_hour=?''',
                (teacher_id, day, start_hr, end_hr)
            ).fetchone()
            if exists:
                flash('Ya existe esa franja de disponibilidad.', 'warning')
            else:
                db.execute(
                    '''INSERT INTO availability
                       (teacher_id,day,start_hour,end_hour)
                       VALUES (?,?,?,?)''',
                    (teacher_id, day, start_hr, end_hr)
                )
                db.commit()
                flash('Disponibilidad agregada.', 'success')
                return redirect(url_for('availability', **request.args))

    # Parámetros de búsqueda y paginación
    q    = request.args.get('q','',type=str).strip()
    page = request.args.get('page',1,type=int)
    per_page = 10
    where = ''
    params = []

    if q:
        where = 'WHERE t.name LIKE ? OR a.day LIKE ?'
        likeq = f'%{q}%'
        params += [likeq, likeq]

    # total registros
    total = db.execute(
        f'SELECT COUNT(*) FROM availability a JOIN teachers t ON t.id=a.teacher_id {where}',
        params
    ).fetchone()[0]
    pages = (total + per_page - 1)//per_page
    offset = (page-1)*per_page

    # --- 2) Listado paginado ---
    rows = db.execute(f'''
        SELECT a.id, t.name AS teacher, a.day,
               a.start_hour, a.end_hour
        FROM availability a
        JOIN teachers t ON t.id=a.teacher_id
        {where}
        ORDER BY t.name, a.day, a.start_hour
        LIMIT ? OFFSET ?
    ''', params + [per_page, offset]).fetchall()

    # --- 3) Catálogo de docentes para modales ---
    teachers = db.execute('SELECT id,name FROM teachers ORDER BY name').fetchall()

    return render_template('availability.html',
                           rows=rows,
                           teachers=teachers,
                           q=q, page=page, pages=pages)


@app.route('/availability/edit/<int:id>', methods=('POST',))
@login_required
def edit_availability(id):
    db = get_db()
    teacher_id = request.form.get('teacher_id', type=int)
    day        = request.form['day']
    start_hr   = request.form.get('start_hour', type=int)
    end_hr     = request.form.get('end_hour',   type=int)

    if not teacher_id or not day or start_hr is None or end_hr is None:
        flash('Todos los campos son obligatorios.', 'danger')
    elif start_hr < 8 or end_hr > 20 or start_hr >= end_hr:
        flash('Horas válidas de 8 a 20 y inicio < fin.', 'danger')
    else:
        exists = db.execute(
            '''SELECT 1 FROM availability
               WHERE teacher_id=? AND day=? 
                 AND start_hour=? AND end_hour=? AND id<>?''',
            (teacher_id, day, start_hr, end_hr, id)
        ).fetchone()
        if exists:
            flash('Ya existe esa franja de disponibilidad.', 'warning')
        else:
            db.execute('''
              UPDATE availability
              SET teacher_id=?, day=?, start_hour=?, end_hour=?
              WHERE id=?
            ''', (teacher_id, day, start_hr, end_hr, id))
            db.commit()
            flash('Disponibilidad actualizada.', 'success')

    return redirect(url_for('availability', q=request.args.get('q',''), page=request.args.get('page',1)))


@app.route('/availability/delete/<int:id>', methods=('POST',))
@login_required
def delete_availability(id):
    db = get_db()
    db.execute('DELETE FROM availability WHERE id=?', (id,))
    db.commit()
    flash('Disponibilidad eliminada.', 'info')
    return redirect(url_for('availability', q=request.args.get('q',''), page=request.args.get('page',1)))

@app.route('/program/<int:pid>/assign', methods=('GET','POST'))
@login_required
def assignment_form(pid):
    db = get_db()
    
    # NOTA: La consulta 'SELECT *' ya obtiene los nuevos campos 'sede' y 'especialidad'.
    prog = db.execute('SELECT * FROM programs WHERE id=?', (pid,)).fetchone()
    if not prog:
        flash(f"El programa con ID {pid} no fue encontrado.", "danger")
        return redirect(url_for('programs')) # Asumiendo que tienes una ruta 'programs'

    # --- LÓGICA PARA LOS DÍAS DE LA SEMANA ---
    # Esta lógica no cambia, sigue dependiendo del tipo de programa.
    if prog['type'] in ['LEIP', 'MAE']:
        days = ['SAB']
    else: # Para LIC, muestra de Lunes a Viernes.
        days = ['LUN','MAR','MIE','JUE','VIE']

    if request.method == 'POST':
        group_id = request.form.get('group_id', type=int)
        teacher_id = request.form.get('teacher_id', type=int)
        subject_id = request.form.get('subject_id', type=int)
        cycle_id = request.form.get('cycle_id', type=int)

        if not all([group_id, teacher_id, subject_id, cycle_id]):
            flash('Debes seleccionar Grupo, Docente, Materia/Módulo y Ciclo Escolar.', 'danger')
            return redirect(url_for('schedule.assignment_form', pid=pid))

        horarios_registrados = 0
        for day in days:
            start_hour_str = request.form.get(f'start_{day}')
            end_hour_str = request.form.get(f'end_{day}')

            if start_hour_str and end_hour_str:
                try:
                    start_hour = int(start_hour_str)
                    end_hour = int(end_hour_str)

                    if start_hour >= end_hour:
                        flash(f'La hora de inicio debe ser menor que la hora de fin para el día {day}.', 'warning')
                        continue

                    db.execute(
                        """
                        INSERT INTO schedule (group_id, teacher_id, subject_id, school_cycle_id, day, start_hour, end_hour)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (group_id, teacher_id, subject_id, cycle_id, day, start_hour, end_hour)
                    )
                    horarios_registrados += 1
                
                except (ValueError, TypeError):
                    flash(f'Las horas para el día {day} deben ser números válidos.', 'warning')
                    continue

        if horarios_registrados > 0:
            db.commit()
            flash('Asignación creada correctamente.', 'success')
        else:
            flash('No se especificó ningún horario para registrar.', 'info')
        
        return redirect(url_for('calendar', pid=pid, cycle_id=cycle_id))

    # --- LÓGICA PARA CARGAR LOS DATOS DEL FORMULARIO ---
    school_cycles = db.execute('SELECT * FROM school_cycles ORDER BY name DESC').fetchall()
    
    # NOTA: Esta consulta funciona perfectamente con el cambio.
    # Las materias de LEIP (sin module_id) simplemente se listarán aquí sin problemas.
    subjects_and_modules_query = """
        SELECT id, name, clave FROM subjects WHERE program_id = ?
        UNION ALL
        SELECT id, name, order_num as clave FROM modules WHERE program_id = ?
        ORDER BY name
    """
    subjects_and_modules = db.execute(subjects_and_modules_query, (pid, pid)).fetchall()

    teachers = db.execute('SELECT t.* FROM teachers t JOIN teacher_program tp ON tp.teacher_id=t.id WHERE tp.program_id=?', (pid,)).fetchall()
    
    groups = db.execute('SELECT * FROM groups').fetchall()
    
    active_cycle = db.execute('SELECT * FROM school_cycles WHERE is_active = 1 AND cycle_type = ?', (prog['type'],)).fetchone()

    return render_template(
        'assignment_form.html',
        program=prog, 
        subjects=subjects_and_modules,
        teachers=teachers,
        groups=groups, 
        days=days, 
        conflicts=[],
        school_cycles=school_cycles, 
        active_cycle=active_cycle
    )

# --- ACTUALIZAR ASIGNACIÓN (SIN CAMBIOS NECESARIOS EN LA LÓGICA) ---
@app.route('/program/<int:pid>/schedule/update', methods=['POST'])
@login_required
def update_schedule(pid):
    db = get_db()
    
    prog = db.execute('SELECT type FROM programs WHERE id = ?', (pid,)).fetchone()
    if not prog:
        flash(f'El programa con ID {pid} no fue encontrado.', 'danger')
        return redirect(url_for('programs'))

    # ... tu lógica para actualizar no necesita cambios relacionados con 'sede' o 'especialidad'
    
    db.commit()
    flash('Asignación actualizada correctamente.', 'success')
    return redirect(url_for('schedule.calendar', pid=pid, **request.args))

# --- BORRAR ASIGNACIÓN (SIN CAMBIOS NECESARIOS EN LA LÓGICA) ---
@app.route('/program/<int:pid>/schedule/delete_group', methods=('POST',))
@login_required
def delete_schedule_group(pid):
    db = get_db()
    raw = request.form.get('sched_ids', '').strip()
    if not raw:
        flash('No hay franjas seleccionadas para borrar.', 'warning')
        return redirect(url_for('schedule.calendar', pid=pid, gid=request.form.get('gid','all')))

    ids = [int(x) for x in raw.split(',') if x.isdigit()]
    if not ids:
        flash('IDs inválidos para borrar.', 'danger')
        return redirect(url_for('schedule.calendar', pid=pid, gid=request.form.get('gid','all')))

    placeholders = ','.join('?' * len(ids))
    db.execute(f'DELETE FROM schedule WHERE id IN ({placeholders})', ids)
    db.commit()

    flash('Asignación completa eliminada.', 'info')
    return redirect(url_for('schedule.calendar', pid=pid, gid=request.form.get('gid','all')))

# --- VISTA DEL CALENDARIO / HORARIO ---

@app.route('/program/<int:pid>/calendar')
@login_required
def calendar(pid):
    db = get_db()

    program = db.execute('SELECT * FROM programs WHERE id=?', (pid,)).fetchone()
    if not program:
        # Asumimos que tienes un endpoint 'programs.index' para listar programas
        flash(f'Programa con ID {pid} no encontrado.', 'danger')
        return redirect(url_for('programs.index'))

    cycle_type_to_find = 'LEIP' if 'Innovación Pedagógica' in program['name'] else program['type']
    active_cycle_for_program = db.execute(
        'SELECT * FROM school_cycles WHERE is_active = 1 AND cycle_type = ?',
        (cycle_type_to_find,)
    ).fetchone()

    selected_cycle_id = request.args.get('cycle_id', 'all')
    selected_tid = request.args.get('tid', 'all')
    selected_sid = request.args.get('sid', 'all')
    selected_gid = request.args.get('gid', 'all')

    query = """
        WITH schedulable_items AS (
            SELECT id, name, clave, program_id FROM subjects WHERE program_id = ?
            UNION ALL
            SELECT id, name, CAST(order_num AS TEXT) AS clave, program_id FROM modules WHERE program_id = ?
        )
        SELECT
            sch.id, g.id AS grp_id, g.name AS "group", t.id AS teacher_id, t.name AS teacher,
            si.id AS subject_id, si.name AS subject, si.clave AS subject_key,
            sch.day, sch.start_hour, sch.end_hour, cy.id as school_cycle_id,
            cy.name as school_cycle_name
        FROM schedule sch
        JOIN schedulable_items si ON sch.subject_id = si.id
        JOIN teachers t ON sch.teacher_id = t.id
        JOIN groups g ON sch.group_id = g.id
        LEFT JOIN school_cycles cy ON sch.school_cycle_id = cy.id
    """
    params = [pid, pid]
    
    where_clauses = []
    if selected_cycle_id and selected_cycle_id != 'all' and selected_cycle_id != 'unassigned':
        where_clauses.append('cy.id = ?'); params.append(int(selected_cycle_id))
    elif selected_cycle_id == 'unassigned':
        where_clauses.append('cy.id IS NULL')
    if selected_gid != 'all':
        where_clauses.append('g.id = ?'); params.append(int(selected_gid))
    if selected_tid != 'all':
        where_clauses.append('t.id = ?'); params.append(int(selected_tid))
    if selected_sid != 'all':
        where_clauses.append('si.id = ?'); params.append(int(selected_sid))

    final_query = query
    if where_clauses:
        final_query += " WHERE " + " AND ".join(where_clauses)
    
    final_query += " ORDER BY school_cycle_name, \"group\", teacher, subject, day, start_hour"
    entries = db.execute(final_query, params).fetchall()

    all_conflicts = set()
    if entries:
        teacher_ids = list(set(e['teacher_id'] for e in entries))
        if teacher_ids:
            conflict_params = teacher_ids[:]
            conflict_where = ['sc.teacher_id IN ({})'.format(','.join('?' for _ in teacher_ids))]
            
            if selected_cycle_id and selected_cycle_id.isdigit():
                conflict_where.append('sc.school_cycle_id = ?'); conflict_params.append(int(selected_cycle_id))
            elif selected_cycle_id == 'unassigned':
                conflict_where.append('sc.school_cycle_id IS NULL')
            
            conflict_query = f"SELECT sc.id, sc.teacher_id, sc.day, sc.start_hour, sc.end_hour FROM schedule sc WHERE {' AND '.join(conflict_where)}"
            all_schedules_for_conflict_check = db.execute(conflict_query, conflict_params).fetchall()

            by_teacher_day = defaultdict(list)
            for e in all_schedules_for_conflict_check: by_teacher_day[(e['teacher_id'], e['day'])].append(e)

            for lst in by_teacher_day.values():
                lst.sort(key=lambda x: x['start_hour'])
                for i in range(len(lst)):
                    for j in range(i + 1, len(lst)):
                        if lst[i]['end_hour'] > lst[j]['start_hour']:
                            all_conflicts.add(lst[i]['id']); all_conflicts.add(lst[j]['id'])
                        else: break

    rows, key_map = [], {}
    for e in entries:
        key = (e['grp_id'], e['teacher_id'], e['subject_id'], e['school_cycle_id'])
        if key not in key_map:
            key_map[key] = len(rows)
            rows.append({
                'grp_id': e['grp_id'], 'group': e['group'], 'teacher_id': e['teacher_id'],
                'teacher': e['teacher'], 'subject_id': e['subject_id'], 'subject': e['subject'],
                'subject_key': e['subject_key'], 'times': defaultdict(list),
                'conflict': defaultdict(bool), 'total_hours': 0, 'all_ids': [],
                'school_cycle_id': e['school_cycle_id'],
                'school_cycle_name': e['school_cycle_name']
            })
        row = rows[key_map[key]]
        row['times'][e['day']].append({'start': f"{e['start_hour']:02d}:00", 'end': f"{e['end_hour']:02d}:00"})
        row['all_ids'].append(str(e['id']))
        row['total_hours'] += (e['end_hour'] - e['start_hour'])
        if e['id'] in all_conflicts: row['conflict'][e['day']] = True
        
    report_endpoint = 'generar_reporte_unificado'
    report_name = 'Horario General'
    oficio_endpoint = 'generar_oficio_pdf'
    if program['type'] == 'MAE':
        report_name = 'Horario de Maestría'
        oficio_endpoint = 'generar_oficio_maestria_pdf'
    elif program['type'] == 'LEIP':
        report_name = 'Horario de LEIP'
        oficio_endpoint = 'generar_oficio_leip_pdf'

    school_cycles = db.execute('SELECT * FROM school_cycles ORDER BY name DESC').fetchall()
    
    groups_query = """
        SELECT DISTINCT g.id, g.name FROM groups g JOIN schedule sch ON g.id = sch.group_id
        JOIN ( SELECT id FROM subjects WHERE program_id = ? UNION SELECT id FROM modules WHERE program_id = ? ) si ON sch.subject_id = si.id
        ORDER BY g.name
    """
    groups = db.execute(groups_query, (pid, pid)).fetchall()
    
    teachers = db.execute('SELECT t.* FROM teachers t JOIN teacher_program tp ON tp.teacher_id=t.id WHERE tp.program_id=?', (pid,)).fetchall()
    subjects_and_modules = db.execute("SELECT id, name FROM subjects WHERE program_id = ? UNION ALL SELECT id, name FROM modules WHERE program_id = ? ORDER BY name", (pid, pid)).fetchall()
    days = ['LUN','MAR','MIE','JUE','VIE'] if program['type']=='LIC' else ['SAB']

    return render_template('calendar.html',
                           program=program, rows=rows, days=days,
                           groups=groups, teachers=teachers, subjects=subjects_and_modules,
                           selected_gid=selected_gid, selected_tid=selected_tid, selected_sid=selected_sid,
                           school_cycles=school_cycles, active_cycle=active_cycle_for_program,
                           selected_cycle_id=selected_cycle_id, report_endpoint=report_endpoint,
                           report_name=report_name, oficio_endpoint=oficio_endpoint)

@app.route('/modules')
@login_required
def modules_list():
    db = get_db()
    
    # La consulta ahora filtra únicamente por el tipo 'MAE'.
    programs = db.execute(
        "SELECT * FROM programs WHERE type = 'MAE' ORDER BY name"
    ).fetchall()
    
    # El resto de la función para obtener los módulos no cambia.
    program_ids = [p['id'] for p in programs]
    if not program_ids:
        modules_by_program = {}
    else:
        placeholders = ','.join('?' for _ in program_ids)
        modules_raw = db.execute(
            f'SELECT * FROM modules WHERE program_id IN ({placeholders}) ORDER BY program_id, order_num',
            program_ids
        ).fetchall()
        
        modules_by_program = {p['id']: [] for p in programs}
        for module in modules_raw:
            if module['program_id'] in modules_by_program:
                modules_by_program[module['program_id']].append(module)

    # Seguirá usando la misma plantilla 'list.html'
    return render_template('modules/list.html', programs=programs, modules_by_program=modules_by_program)


@app.route('/leip')
@login_required
def leip_view():
    db = get_db()
    
    programs = db.execute(
        "SELECT * FROM programs WHERE name = 'Licenciatura en Educación e Innovación Pedagógica'"
    ).fetchall()
    
    program_ids = [p['id'] for p in programs]
    if not program_ids:
        subjects_by_program = {}
    else:
        placeholders = ','.join('?' for _ in program_ids)
        subjects_raw = db.execute(
            f'SELECT * FROM subjects WHERE program_id IN ({placeholders}) ORDER BY program_id, name',
            program_ids
        ).fetchall()
        
        subjects_by_program = {p['id']: [] for p in programs}
        for subject in subjects_raw:
            if subject['program_id'] in subjects_by_program:
                subjects_by_program[subject['program_id']].append(subject)

    return render_template('modules/leip_list.html', programs=programs, subjects_by_program=subjects_by_program)

@app.route('/subject/new/<int:pid>', methods=('GET', 'POST'))
@app.route('/subject/edit/<int:id>', methods=('GET', 'POST'))
@login_required
def subject_form(id=None, pid=None):
    db = get_db()
    subject_to_edit = None
    if id:
        subject_to_edit = db.execute('SELECT * FROM subjects WHERE id = ?', (id,)).fetchone()
        if not subject_to_edit:
            abort(404)

    if request.method == 'POST':
        clave = request.form['clave'].strip()
        name = request.form['name'].strip()
        program_id = request.form.get('program_id', type=int)

        if not name or not program_id or not clave:
            flash('La clave, el nombre de la materia y el programa son obligatorios.', 'danger')
        else:
            if subject_to_edit:
                db.execute('UPDATE subjects SET name=?, program_id=?, clave=? WHERE id=?',
                           (name, program_id, clave, id))
                flash('Materia actualizada correctamente.', 'success')
            else:
                db.execute('INSERT INTO subjects (program_id, name, clave) VALUES (?, ?, ?)',
                           (program_id, name, clave))
                flash('Materia creada correctamente.', 'success')
            
            db.commit()
            return redirect(url_for('leip_view'))

    programs = db.execute("SELECT * FROM programs WHERE type IN ('MAE', 'LEIP', 'LIC') ORDER BY name").fetchall()
    preselected_program_id = pid if pid else (subject_to_edit['program_id'] if subject_to_edit else None)
    
    return render_template(
        'modules/subject_form.html',
        subject=subject_to_edit, 
        programs=programs,
        preselected_program_id=preselected_program_id
    )


# --- FIX START ---
# Changed the routes for module_form to be more specific ('/module/...')
# This prevents conflicts with other generic routes like '/edit/...' or '/new/...'
@app.route('/module/new/<int:pid>', methods=('GET', 'POST'))
@app.route('/module/edit/<int:id>', methods=('GET', 'POST'))
# --- FIX END ---
@login_required
def module_form(id=None, pid=None):
    db = get_db()
    module_to_edit = None
    if id:
        module_to_edit = db.execute('SELECT * FROM modules WHERE id = ?', (id,)).fetchone()
        if not module_to_edit:
            abort(404)

    if request.method == 'POST':
        name = request.form['name'].strip()
        order_num_str = request.form.get('order_num')
        program_id = request.form.get('program_id', type=int)

        if not name or not program_id:
            flash('El nombre del módulo y el programa son obligatorios.', 'danger')
        else:
            order_num = int(order_num_str) if order_num_str and order_num_str.isdigit() else None

            if module_to_edit:
                db.execute('UPDATE modules SET name=?, order_num=?, program_id=? WHERE id=?',
                           (name, order_num, program_id, id))
                flash('Módulo actualizado correctamente.', 'success')
            else:
                db.execute('INSERT INTO modules (program_id, name, order_num) VALUES (?, ?, ?)',
                           (program_id, name, order_num))
                flash('Módulo creado correctamente.', 'success')
            
            db.commit()

            program = db.execute('SELECT type, name FROM programs WHERE id = ?', (program_id,)).fetchone()
            if program:
                if 'Innovación' in program['name']:
                    # Assuming you have a 'modules.innovacion_modules_view' endpoint
                    return redirect(url_for('innovacion_modules_view'))
                elif program['type'] == 'LEIP':
                     # This might need review if LEIP uses this form, but it's unlikely
                    return redirect(url_for('leip_view'))
                else:
                    return redirect(url_for('modules_list'))
            else:
                return redirect(url_for('modules_list'))

    programs = db.execute("SELECT * FROM programs WHERE type IN ('MAE', 'LEIP', 'LIC') ORDER BY name").fetchall()
    preselected_program_id = pid if pid else (module_to_edit['program_id'] if module_to_edit else None)
    
    return render_template(
        'modules/form.html',
        module=module_to_edit, 
        programs=programs,
        preselected_program_id=preselected_program_id
    )

@app.route('/innovacion')
@login_required
def innovacion_modules_view():
    db = get_db()
    
    programs = db.execute(
        "SELECT * FROM programs WHERE name = 'Licenciatura en Educación e Innovación Pedagógica'"
    ).fetchall()
    
    program_ids = [p['id'] for p in programs]
    if not program_ids:
        modules_by_program = {}
    else:
        placeholders = ','.join('?' for _ in program_ids)
        modules_raw = db.execute(
            f"SELECT * FROM modules WHERE program_id IN ({placeholders}) ORDER BY name",
            program_ids
        ).fetchall()
        
        modules_by_program = {p['id']: [] for p in programs}
        for module in modules_raw:
            if module['program_id'] in modules_by_program:
                modules_by_program[module['program_id']].append(module)

    return render_template('modules/innovacion_list.html', programs=programs, modules_by_program=modules_by_program)


@app.route('/program/<int:pid>/assign_cycle', methods=('POST',))
@login_required
def assign_active_cycle(pid):
    db = get_db()
    
    program = db.execute('SELECT * FROM programs WHERE id = ?', (pid,)).fetchone()
    if not program:
        flash(f'Programa con ID {pid} no encontrado.', 'danger')
        return redirect(url_for('programs'))

    cycle_type_to_find = 'LEIP' if 'Innovación Pedagógica' in program['name'] else program['type']
    
    active_cycle = db.execute(
        'SELECT id FROM school_cycles WHERE is_active = 1 AND cycle_type = ?',
        (cycle_type_to_find,)
    ).fetchone()
    
    if not active_cycle:
        flash(f'No hay un ciclo escolar activo para el tipo de programa "{cycle_type_to_find}".', 'danger')
        return redirect(url_for('schedule.calendar', pid=pid))

    active_cycle_id = active_cycle['id']

    # --- INICIO DE LA CORRECCIÓN ---
    # Unificamos subjects y modules para asegurar que contamos y actualizamos ambos.
    
    # 1. CONTAR: Usamos un JOIN con la unión de subjects y modules.
    count_query = """
        SELECT COUNT(sc.id)
        FROM schedule sc
        JOIN (
            SELECT id FROM subjects WHERE program_id = ?
            UNION ALL
            SELECT id FROM modules WHERE program_id = ?
        ) AS schedulable_items ON sc.subject_id = schedulable_items.id
        WHERE sc.school_cycle_id IS NULL
    """
    count_to_update = db.execute(count_query, (pid, pid)).fetchone()[0]

    if count_to_update == 0:
        flash('No hay asignaciones sin ciclo escolar para actualizar.', 'info')
        return redirect(url_for('schedule.calendar', pid=pid))

    # 2. ACTUALIZAR: Usamos una subconsulta con la unión de subjects y modules.
    update_query = """
        UPDATE schedule
        SET school_cycle_id = ?
        WHERE school_cycle_id IS NULL AND subject_id IN (
            SELECT id FROM subjects WHERE program_id = ?
            UNION ALL
            SELECT id FROM modules WHERE program_id = ?
        )
    """
    try:
        db.execute(update_query, (active_cycle_id, pid, pid))
        db.commit()
        flash(f'Se asignó el ciclo escolar a {count_to_update} registro(s) exitosamente.', 'success')
    except db.Error as e:
        flash(f'Ocurrió un error en la base de datos: {e}', 'danger')

    # --- FIN DE LA CORRECCIÓN ---

    return redirect(url_for('schedule.calendar', pid=pid))


# Filtro Jinja para detectar empalmes en plantilla
@app.template_filter('has_conflict')
def has_conflict(times):
    return isinstance(times, list) and len(times) > 1


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)
