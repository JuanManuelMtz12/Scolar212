# /views/modules.py

from flask import (
    Blueprint, flash, redirect, render_template, request, url_for
)
from db import get_db

modules_bp = Blueprint('modules', __name__, url_prefix='/modules')

@modules_bp.route('/')
def list():
    """Muestra una lista de todos los módulos, agrupados por programa."""
    # ... (el código de esta función no cambia)
    db = get_db()
    programs = db.execute(
        "SELECT * FROM programs WHERE type = 'MAE' OR name LIKE '%Innovación Pedagógica%'"
    ).fetchall()
    modules_by_program = {p['id']: [] for p in programs}
    modules_raw = db.execute(
        'SELECT * FROM modules ORDER BY program_id, order_num'
    ).fetchall()
    for module in modules_raw:
        if module['program_id'] in modules_by_program:
            modules_by_program[module['program_id']].append(module)
    return render_template('modules/list.html', programs=programs, modules_by_program=modules_by_program)


# --- CAMBIO CLAVE AQUÍ ---
# Se renombra la función de 'form' a 'module_form'
@modules_bp.route('/new/<int:pid>', methods=('GET', 'POST'))
@modules_bp.route('/edit/<int:id>', methods=('GET', 'POST'))
def module_form(id=None, pid=None):
    """Muestra el formulario para crear o editar un módulo."""
    db = get_db()
    module_to_edit = None
    program = None

    if id:
        module_to_edit = db.execute('SELECT * FROM modules WHERE id = ?', (id,)).fetchone()
        program = db.execute('SELECT * FROM programs WHERE id = ?', (module_to_edit['program_id'],)).fetchone()
    elif pid:
        program = db.execute('SELECT * FROM programs WHERE id = ?', (pid,)).fetchone()

    if request.method == 'POST':
        name = request.form['name'].strip()
        order_num = request.form.get('order_num', type=int)
        program_id = program['id']

        if not name:
            flash('El nombre del módulo es obligatorio.', 'danger')
        else:
            if module_to_edit:
                db.execute('UPDATE modules SET name=?, order_num=? WHERE id=?', (name, order_num, id))
                flash('Módulo actualizado.', 'success')
            else:
                db.execute('INSERT INTO modules (program_id, name, order_num) VALUES (?, ?, ?)',
                           (program_id, name, order_num))
                flash('Módulo creado.', 'success')
            db.commit()
            # Se actualiza la redirección para que coincida con el nuevo nombre
            return redirect(url_for('modules.list'))

    return render_template('modules/form.html', module=module_to_edit, program=program)