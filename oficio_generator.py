import io
import os
import re
from datetime import datetime
import logging
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# --- CONFIGURACIÓN ---
PDF_CONFIG = {
    'CIUDAD': 'Teziutlán, Pue.',
    'MEMBRETE_PATH': 'IMG1.png',
    'DIRECTOR_NAME': 'LIC. YUNERI CALIXTO PÉREZ',
    'DIRECTOR_TITLE': 'ENCARGADA DEL DESPACHO DE LA DIRECCIÓN',
    'LEMA': '"EDUCAR PARA TRANSFORMAR"',
    'MAX_ROWS_PER_PAGE': 5 
}
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ==============================================================================
# --- NUEVA FUNCIÓN PARA MAESTRÍAS ---
# ==============================================================================
def generar_oficio_maestria(teacher, df_asignaciones, cycle):
    """Genera un PDF para un docente de maestría con textos específicos."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    # Se pasa 'maestria' como tipo de oficio para seleccionar los textos correctos
    _draw_oficio_multipage(c, teacher, df_asignaciones, cycle, tipo_oficio='maestria')
    c.save()
    buffer.seek(0)
    logging.info(f"Oficio de MAESTRÍA para '{teacher['name']}' generado exitosamente.")
    return buffer

# ==============================================================================
# --- FUNCIONES PÚBLICAS (MODIFICADAS) ---
# ==============================================================================
def generar_oficio_individual(teacher, df_asignaciones, cycle):
    """Genera un único archivo PDF para un docente (Licenciatura)."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    # Se pasa 'licenciatura' como tipo de oficio por defecto
    _draw_oficio_multipage(c, teacher, df_asignaciones, cycle, tipo_oficio='licenciatura')
    c.save()
    buffer.seek(0)
    logging.info(f"Oficio individual para '{teacher['name']}' generado exitosamente.")
    return buffer

def generar_reporte_todos_oficios(teachers_data_list, cycle, tipo_oficio='licenciatura'):
    """Genera un PDF con oficios de varios docentes."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    logging.info(f"Iniciando reporte para {len(teachers_data_list)} docentes en el ciclo '{cycle['name']}'.")
    for teacher, df_assignments in teachers_data_list:
        if not df_assignments.empty:
            _draw_oficio_multipage(c, teacher, df_assignments, cycle, tipo_oficio=tipo_oficio)
    c.save()
    buffer.seek(0)
    logging.info("Reporte de oficios combinado generado exitosamente.")
    return buffer

# ==============================================================================
# --- FUNCIÓN CENTRAL DE DIBUJO (MODIFICADA) ---
# ==============================================================================
def _draw_oficio_multipage(c, teacher, df_asignaciones, cycle, tipo_oficio='licenciatura'):
    """Dibuja las páginas necesarias, seleccionando el texto según el tipo de oficio."""
    logging.info(f"Dibujando oficio para '{teacher['name']}' (Ciclo: {cycle['name']}, Tipo: {tipo_oficio})")
    width, height = letter
    grouped_data_full = _prepare_grouped_data(df_asignaciones)
    chunks = _split_list(grouped_data_full, PDF_CONFIG['MAX_ROWS_PER_PAGE'])

    for data_chunk in chunks:
        c.showPage()
        _draw_background(c, width, height)
        y_pos = height - 35 * mm
        y_pos = _draw_date_and_subject(c, width, y_pos)
        # Se pasa el tipo de oficio a la función que dibuja el texto
        y_pos = _draw_recipient_and_intro(c, y_pos, teacher, df_asignaciones, cycle, tipo_oficio)
        y_pos = _draw_assignment_table(c, y_pos, width, data_chunk)
        y_pos = _draw_closing_paragraph(c, y_pos - (10*mm), width)
        _draw_signature_block(c, width, y_pos - (15*mm))

# ==============================================================================
# --- FUNCIONES AUXILIARES DE DIBUJO (MODIFICADAS) ---
# ==============================================================================

def _format_periodo_es(start_date_str, end_date_str):
    """Formatea las fechas del ciclo a un texto en español."""
    try:
        meses = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
        
        start_str = f"{start_date.day} de {meses[start_date.month - 1]} de {start_date.year}"
        end_str = f"{end_date.day} de {meses[end_date.month - 1]} de {end_date.year}"
        
        return f"del {start_str} al {end_str}"
    except (ValueError, TypeError):
        logging.error("Fechas del ciclo escolar inválidas. Usando texto por defecto.")
        return "el periodo especificado"

def _draw_recipient_and_intro(c, y_pos, teacher, df_asignaciones, cycle, tipo_oficio):
    """Dibuja el destinatario y el párrafo de introducción correcto."""
    MARGEN_IZQ, ancho_util = 20*mm, c._pagesize[0] - 40*mm
    is_base = teacher['category'].upper() == 'BASE'

    # --- Dibuja el destinatario (común para todos) ---
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGEN_IZQ, y_pos, f"{teacher['name'].upper()}")
    y_pos -= 15
    c.setFont("Helvetica", 11)
    # Texto para el cargo del docente
    if tipo_oficio == 'maestria' and not is_base:
        cargo_texto = "ASESORA ACADÉMICA VISISTANTE"
    else:
        cargo_texto = "PERSONAL ACADÉMICO DE BASE" if is_base else "PERSONAL DOCENTE INVITADO"
    c.drawString(MARGEN_IZQ, y_pos, cargo_texto)
    y_pos -= 15
    c.drawString(MARGEN_IZQ, y_pos, "DE LA UPN-212 TEZIUTLÁN")
    y_pos -= 15
    c.drawString(MARGEN_IZQ, y_pos, "P R E S E N T E")
    y_pos -= 15

    # --- Selecciona y dibuja el párrafo de introducción correcto ---
    lics = df_asignaciones['licenciatura'].unique() if 'licenciatura' in df_asignaciones.columns else ["NO ESPECIFICADA"]
    texto_programa = f"en la {lics[0]}" if len(lics) == 1 else "en los programas correspondientes"
    periodo_actual = _format_periodo_es(cycle['start_date'], cycle['end_date'])
    
    texto_intro = ""
    if tipo_oficio == 'maestria':
        # Textos específicos para MAESTRÍA
        texto_base_maestria = (f"En virtud de reunir características académicas y profesionales específicas y con base en el reglamento interior de trabajo del personal docente de la Universidad Pedagógica Nacional, título octavo, distribución de labores, jornada de trabajo, salario, licencias y comisiones, capítulo I de la distribución de labores, Artículos 52 y 53, se le ha asignado el siguiente curso en la MAESTRÍA EN EDUCACIÓN BÁSICA, que corresponde al periodo {periodo_actual}.")
        texto_invitado_maestria = (f"En virtud de reunir características académicas y profesionales específicas; se le ha asignado el siguiente curso en la MAESTRÍA EN EDUCACIÓN BÁSICA, que corresponde al periodo {periodo_actual}.")
        texto_intro = texto_base_maestria if is_base else texto_invitado_maestria
    else:
        # Textos originales para LICENCIATURA
        texto_base_lic = (f"En virtud de reunir características académicas y Profesionales Específicas y con base en el Reglamento Interior de Trabajo del Personal Docente de la Universidad Pedagógica Nacional, Título Octavo, Distribución de Labores, Jornada de Trabajo, Salario, Licencias y Comisiones, Capítulo I de la Distribución de Labores, Artículos 52 y 53, se le ha asignado el siguiente curso {texto_programa}, que corresponde al periodo {periodo_actual}.")
        texto_invitado_lic = (f"En virtud de reunir características académicas y profesionales específicas; se le ha asignado el siguiente curso {texto_programa}, que corresponde al periodo {periodo_actual}.")
        texto_intro = texto_base_lic if is_base else texto_invitado_lic

    y_pos_final = wrap_text_justified(c, texto_intro, MARGEN_IZQ, y_pos, ancho_util, "Helvetica", 10, 13)
    return y_pos_final - (8*mm)

# --- El resto de las funciones auxiliares no necesitan cambios ---
# ... (incluir _prepare_grouped_data, _split_list, _draw_background, etc.) ...
def _prepare_grouped_data(df_asignaciones):
    if df_asignaciones.empty: return []
    day_order = ['LUN', 'MAR', 'MIE', 'JUE', 'VIE', 'SAB']
    df_asignaciones['day'] = pd.Categorical(df_asignaciones['day'], categories=day_order, ordered=True)
    df_asignaciones = df_asignaciones.sort_values('day')
    day_map = {'LUN': 'Lunes', 'MAR': 'Martes', 'MIE': 'Miércoles', 'JUE': 'Jueves', 'VIE': 'Viernes', 'SAB': 'Sábado'}
    df_asignaciones['horario_str'] = df_asignaciones.apply(lambda row: f"• {day_map.get(row.get('day','').upper(), row.get('day',''))} De {row.get('start','')} a {row.get('end','')}", axis=1)
    grouped = df_asignaciones.groupby(['clave', 'subject', 'semestre', 'licenciatura']).agg(horario_str=('horario_str', '<br/>'.join)).reset_index()
    def natural_sort_key(s): return [int(text) if text.isdigit() else text.lower() for text in re.split('([0-9]+)', str(s))]
    if 'semestre' in grouped.columns: grouped = grouped.iloc[grouped['semestre'].apply(natural_sort_key).argsort()].reset_index(drop=True)
    data_list = []
    styles = getSampleStyleSheet()
    p_style = ParagraphStyle(name='pStyle', parent=styles['Normal'], fontSize=9, alignment=0, leading=11)
    for _, row in grouped.iterrows():
        data_list.append([row.get('clave', ''), Paragraph(row.get('subject', ''), p_style), Paragraph(row.get('horario_str', ''), p_style), row.get('semestre', '')])
    return data_list

def _split_list(data_list, chunk_size):
    if not data_list: return []
    return [data_list[i:i + chunk_size] for i in range(0, len(data_list), chunk_size)]

def _draw_background(c, width, height):
    membrete_path = PDF_CONFIG['MEMBRETE_PATH']
    if os.path.exists(membrete_path):
        margen_vertical = 5 * mm
        c.drawImage(membrete_path, 0, margen_vertical, width=width, height=height - (2 * margen_vertical), preserveAspectRatio=False, mask='auto')

def _draw_date_and_subject(c, width, y_pos):
    MARGEN_DER = 20 * mm
    c.setFont("Helvetica-Bold", 12)
    fecha_actual_texto = f"{PDF_CONFIG['CIUDAD']}, {datetime.now().day} de {['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'][datetime.now().month - 1]} de {datetime.now().year}"
    texto_asunto = "ASUNTO: ASIGNACIÓN DE CARGA ACADÉMICA"
    c.drawString(width - MARGEN_DER - c.stringWidth(texto_asunto, "Helvetica-Bold", 12), y_pos, texto_asunto)
    c.setFont("Helvetica", 9)
    c.drawString(width - MARGEN_DER - c.stringWidth(fecha_actual_texto, "Helvetica", 9), y_pos - 12, fecha_actual_texto)
    return y_pos - (15 * mm)

def _draw_closing_paragraph(c, y_pos, width):
    MARGEN_IZQ, ancho_util = 20*mm, width - 40*mm
    texto_cierre = ("Deseándole el mayor de los éxitos en el desempeño de esta tarea, aprovecho la oportunidad para invitarle a que, en el ejercicio de sus funciones, ponga lo mejor de su esfuerzo y dedicación al servicio de la Universidad Pedagógica Nacional Unidad 212 Teziutlán, siguiendo las indicaciones institucionales, estableciendo comunicación permanente con su coordinador(a) y apoyando en las diversas actividades que fortalecen la formación de nuestros alumnos, así como la vida institucional de nuestra universidad.")
    y_pos_final = wrap_text_justified(c, texto_cierre, MARGEN_IZQ, y_pos, ancho_util, "Helvetica", 10, 13)
    return y_pos_final

def _draw_signature_block(c, width, y_start_pos):
    y_pos = min(y_start_pos, 90 * mm)
    centro_util = width / 2
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(centro_util, y_pos, "ATENTAMENTE")
    y_pos -= (5*mm)
    c.setFont("Helvetica", 11)
    c.drawCentredString(centro_util, y_pos, PDF_CONFIG['LEMA'])
    y_pos -= (20 * mm)
    c.setFont("Helvetica", 10)
    c.drawCentredString(centro_util, y_pos, PDF_CONFIG['DIRECTOR_NAME'])
    y_pos -= (5*mm)
    c.drawCentredString(centro_util, y_pos, PDF_CONFIG['DIRECTOR_TITLE'])
    y_pos -= (5*mm)
    c.drawCentredString(centro_util, y_pos, "DE LA UNIVERSIDAD PEDAGÓGICA NACIONAL")
    y_pos -= (5*mm)
    c.drawCentredString(centro_util, y_pos, "UNIDAD 212 TEZIUTLÁN")

def _draw_assignment_table(c, y_pos, width, data_tabla_chunk):
    """Dibuja la tabla con la carga académica."""
    MARGEN_IZQ = 20 * mm
    ancho_util = width - (2 * MARGEN_IZQ)
    header = [['CLAVE','ASIGNATURA', 'HORARIO Y DÍA', 'SEM']]
    if not data_tabla_chunk: return y_pos
    
    table = Table(header + data_tabla_chunk, colWidths=[ancho_util * p for p in [0.10, 0.53, 0.27, 0.10]])
    table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.darkgrey),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#E0E0E0")),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('ALIGN', (1,1), (1,-1), 'LEFT'),
        ('ALIGN', (2,1), (2,-1), 'LEFT'),
    ]))
    
    table_width, table_height = table.wrapOn(c, ancho_util, y_pos)
    table.drawOn(c, MARGEN_IZQ, y_pos - table_height)
    return y_pos - table_height

def wrap_text_justified(c, text, x, y, width, fontname, fontsize, leading=14):
    """Ajusta y dibuja un párrafo de texto justificado."""
    styles = getSampleStyleSheet()
    style = ParagraphStyle(name='Justify', parent=styles['Normal'], fontName=fontname, fontSize=fontsize, leading=leading, alignment=4) # 4 = Justify
    p = Paragraph(text.replace('\n', '<br/>'), style)
    p_width, p_height = p.wrapOn(c, width, y)
    p.drawOn(c, x, y - p_height)
    return y - p_height
