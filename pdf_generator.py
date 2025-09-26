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
# --- SECCIÓN 1: GENERACIÓN DE OFICIOS PARA LICENCIATURA ---
# ==============================================================================

def generar_oficio_licenciatura(teacher, df_asignaciones, cycle):
    """Genera un PDF para un docente de Licenciatura."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    _draw_oficio_multipage_lic(c, teacher, df_asignaciones, cycle)
    c.save()
    buffer.seek(0)
    logging.info(f"Oficio de LICENCIATURA para '{teacher['name']}' generado.")
    return buffer

def _draw_oficio_multipage_lic(c, teacher, df_asignaciones, cycle):
    """Dibuja las páginas de un oficio de Licenciatura."""
    width, height = letter
    grouped_data = _prepare_grouped_data(df_asignaciones)
    chunks = _split_list(grouped_data, PDF_CONFIG['MAX_ROWS_PER_PAGE'])
    for chunk in chunks:
        c.showPage()
        _draw_background(c, width, height)
        y_pos = height - 35 * mm
        y_pos = _draw_date_and_subject(c, width, y_pos)
        y_pos = _draw_recipient_and_intro_lic(c, y_pos, teacher, df_asignaciones, cycle)
        y_pos = _draw_assignment_table(c, y_pos, width, chunk)
        y_pos = _draw_closing_paragraph(c, y_pos - (10*mm), width)
        _draw_signature_block(c, width, y_pos - (15*mm))

def _draw_recipient_and_intro_lic(c, y_pos, teacher, df_asignaciones, cycle):
    """Dibuja el texto de introducción específico para Licenciatura."""
    MARGEN_IZQ, ancho_util = 20*mm, c._pagesize[0] - 40*mm
    is_base = teacher['category'].upper() == 'BASE'
    
    # Dibuja destinatario
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGEN_IZQ, y_pos, f"{teacher['name'].upper()}")
    y_pos -= 15
    c.setFont("Helvetica", 11)
    c.drawString(MARGEN_IZQ, y_pos, "PERSONAL ACADÉMICO DE BASE" if is_base else "PERSONAL DOCENTE INVITADO")
    y_pos -= 15
    c.drawString(MARGEN_IZQ, y_pos, "DE LA UPN-212 TEZIUTLÁN")
    y_pos -= 15
    c.drawString(MARGEN_IZQ, y_pos, "P R E S E N T E")
    y_pos -= 15

    # Párrafo de introducción para Licenciatura
    lics = df_asignaciones['licenciatura'].unique()
    texto_programa = f"en la {lics[0]}" if len(lics) == 1 else "en las licenciaturas correspondientes"
    periodo_actual = _format_periodo_es(cycle['start_date'], cycle['end_date'])
    
    texto_base = (f"En virtud de reunir características académicas y Profesionales Específicas y con base en el Reglamento Interior de Trabajo del Personal Docente de la Universidad Pedagógica Nacional, Título Octavo, Distribución de Labores, Jornada de Trabajo, Salario, Licencias y Comisiones, Capítulo I de la Distribución de Labores, Artículos 52 y 53, se le ha asignado el siguiente curso {texto_programa}, que corresponde al periodo {periodo_actual}.")
    texto_invitado = (f"En virtud de reunir características académicas y profesionales específicas; se le ha asignado el siguiente curso {texto_programa}, que corresponde al periodo {periodo_actual}.")
    texto_intro = texto_base if is_base else texto_invitado

    y_pos_final = wrap_text_justified(c, texto_intro, MARGEN_IZQ, y_pos, ancho_util, "Helvetica", 10, 13)
    return y_pos_final - (8*mm)

# ==============================================================================
# --- SECCIÓN 2: GENERACIÓN DE OFICIOS PARA MAESTRÍA (MODIFICADA) ---
# ==============================================================================

def generar_oficio_maestria(teacher, df_asignaciones, cycle):
    """Genera un PDF para un docente de Maestría."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    _draw_oficio_multipage_mae(c, teacher, df_asignaciones, cycle)
    c.save()
    buffer.seek(0)
    logging.info(f"Oficio de MAESTRÍA para '{teacher['name']}' generado.")
    return buffer

def _draw_oficio_multipage_mae(c, teacher, df_asignaciones, cycle):
    """Dibuja las páginas de un oficio de Maestría."""
    width, height = letter
    grouped_data = _prepare_grouped_data(df_asignaciones)
    chunks = _split_list(grouped_data, PDF_CONFIG['MAX_ROWS_PER_PAGE'])
    for chunk in chunks:
        c.showPage()
        _draw_background(c, width, height)
        y_pos = height - 35 * mm
        y_pos = _draw_date_and_subject(c, width, y_pos)
        y_pos = _draw_recipient_and_intro_mae(c, y_pos, teacher, df_asignaciones, cycle) # Se pasa df_asignaciones
        y_pos = _draw_assignment_table(c, y_pos, width, chunk)
        y_pos = _draw_closing_paragraph(c, y_pos - (10*mm), width)
        _draw_signature_block(c, width, y_pos - (15*mm))

def _draw_recipient_and_intro_mae(c, y_pos, teacher, df_asignaciones, cycle):
    """Dibuja el texto de introducción específico para Maestría."""
    MARGEN_IZQ, ancho_util = 20*mm, c._pagesize[0] - 40*mm
    is_base = teacher['category'].upper() == 'BASE'

    # Dibuja destinatario
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGEN_IZQ, y_pos, f"{teacher['name'].upper()}")
    y_pos -= 15
    c.setFont("Helvetica", 11)
    # El cargo cambia si es visitante de maestría
    c.drawString(MARGEN_IZQ, y_pos, "ASESORA ACADÉMICA VISITANTE" if not is_base else "PERSONAL ACADÉMICO DE BASE")
    y_pos -= 15
    c.drawString(MARGEN_IZQ, y_pos, "DE LA UPN-212 TEZIUTLÁN")
    y_pos -= 15
    c.drawString(MARGEN_IZQ, y_pos, "P R E S E N T E")
    y_pos -= 15

    # --- INICIO DE CAMBIOS ---
    # Párrafo de introducción para Maestría
    # Se obtiene el nombre de la maestría dinámicamente
    maestrias = df_asignaciones['licenciatura'].unique()
    texto_maestria = maestrias[0].upper() if len(maestrias) == 1 else "LA MAESTRÍA CORRESPONDIENTE"
    
    periodo_actual = _format_periodo_es(cycle['start_date'], cycle['end_date'])
    
    # Texto para docente de BASE
    texto_base = (f"En virtud de reunir características académicas y profesionales específicas y con base en el reglamento interior de trabajo del personal docente de la Universidad Pedagógica Nacional, título octavo, distribución de labores, jornada de trabajo, salario, licencias y comisiones, capítulo I de la distribución de labores, Artículos 52 y 53, se le ha asignado el siguiente curso en la {texto_maestria}, que corresponde al periodo {periodo_actual}.")
    
    # Texto para docente INVITADO/VISITANTE
    texto_invitado = (f"En virtud de reunir características académicas y profesionales específicas; se le ha asignado el siguiente curso en la {texto_maestria}, que corresponde al periodo {periodo_actual}.")
    
    texto_intro = texto_base if is_base else texto_invitado
    # --- FIN DE CAMBIOS ---

    y_pos_final = wrap_text_justified(c, texto_intro, MARGEN_IZQ, y_pos, ancho_util, "Helvetica", 10, 13)
    return y_pos_final - (8*mm)

# ==============================================================================
# --- SECCIÓN 3: FUNCIONES AUXILIARES COMUNES ---
# ==============================================================================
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

def _format_periodo_es(start_date_str, end_date_str):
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

def _draw_background(c, width, height):
    membrete_path = PDF_CONFIG['MEMBRETE_PATH']
    if os.path.exists(membrete_path):
        c.drawImage(membrete_path, 0, 0, width=width, height=height, preserveAspectRatio=False, mask='auto')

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
    styles = getSampleStyleSheet()
    style = ParagraphStyle(name='Justify', parent=styles['Normal'], fontName=fontname, fontSize=fontsize, leading=leading, alignment=4) # 4 = Justify
    p = Paragraph(text.replace('\n', '<br/>'), style)
    p_width, p_height = p.wrapOn(c, width, y)
    p.drawOn(c, x, y - p_height)
    return y - p_height
