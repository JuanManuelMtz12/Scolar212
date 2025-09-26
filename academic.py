import io
import os
from datetime import datetime
import logging
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

# --- 1. CONFIGURACIÓN CENTRALIZADA ---
PDF_CONFIG = {
    'CIUDAD': 'Teziutlán, Pue.',
    'MEMBRETE_PATH': 'IMG1.png', 
    'LOGO_IZQ_PATH': 'UPN.png',
    'LOGO_DER_PATH': 'gobierno.png',
    'DIRECTOR_NAME': 'LIC. YUNERI CALIXTO PÉREZ',
    'DIRECTOR_TITLE': 'ENCARGADA DEL DESPACHO DE LA DIRECCIÓN',
    'LEMA': '"EDUCAR PARA TRANSFORMAR"'
}

# Configuración de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# --- 2. FUNCIONES AUXILIARES (HELPERS) ---

def _draw_background(c, width, height):
    """Dibuja la imagen de la hoja membretada como fondo de página completo."""
    membrete_path = PDF_CONFIG['MEMBRETE_PATH']
    if os.path.exists(membrete_path):
        try:
            c.drawImage(membrete_path, 0, 0, width=width, height=height, preserveAspectRatio=False, mask='auto')
        except Exception as e:
            logging.error(f"No se pudo cargar la imagen de fondo '{membrete_path}': {e}")
    else:
        logging.warning(f"La imagen de fondo '{membrete_path}' no fue encontrada. El PDF se generará sin ella.")


def _draw_header(c, width, height):
    """Dibuja el encabezado común con logos y textos institucionales."""
    MARGEN_IZQ, MARGEN_DER, MARGEN_SUP = 20 * mm, 20 * mm, 20 * mm
    centro_util = width / 2
    logo_w, logo_h = 40 * mm, 16 * mm
    y_logos = height - MARGEN_SUP - logo_h + (5 * mm)

    try:
        if os.path.exists(PDF_CONFIG['LOGO_IZQ_PATH']):
            c.drawImage(PDF_CONFIG['LOGO_IZQ_PATH'], MARGEN_IZQ, y_logos, width=logo_w, height=logo_h, mask='auto', preserveAspectRatio=True)
    except Exception as e:
        logging.warning(f"No se pudo cargar el logo izquierdo: {e}")
    try:
        if os.path.exists(PDF_CONFIG['LOGO_DER_PATH']):
            c.drawImage(PDF_CONFIG['LOGO_DER_PATH'], width - MARGEN_DER - logo_w, y_logos, width=logo_w, height=logo_h, mask='auto', preserveAspectRatio=True)
    except Exception as e:
        logging.warning(f"No se pudo cargar el logo derecho: {e}")

    y_texto = y_logos + logo_h / 2
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(centro_util, y_texto, "SECRETARÍA DE EDUCACIÓN")
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(centro_util, y_texto - 13, "UNIVERSIDAD PEDAGÓGICA NACIONAL")
    c.drawCentredString(centro_util, y_texto - 26, "UNIDAD 212 TEZIUTLÁN")
    return y_logos - (10 * mm)

def _draw_date_and_subject(c, width, y_pos):
    """Dibuja la fecha y el asunto del oficio."""
    MARGEN_DER = 20 * mm
    c.setFont("Helvetica-Bold", 10)
    texto_asunto = "ASUNTO: ASIGNACIÓN DE CARGA ACADÉMICA"
    c.drawString(width - MARGEN_DER - c.stringWidth(texto_asunto, "Helvetica-Bold", 10), y_pos, texto_asunto)
    
    c.setFont("Helvetica", 9)
    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    hoy = datetime.today()
    fecha_formateada = f"{PDF_CONFIG['CIUDAD']}, {hoy.day} de {meses[hoy.month - 1]} de {hoy.year}"
    c.drawString(width - MARGEN_DER - c.stringWidth(fecha_formateada, "Helvetica", 9), y_pos - 12, fecha_formateada)
    return y_pos - (20 * mm)

def _draw_signature_block(c, width, y_pos):
    """Dibuja el bloque de firma completo."""
    centro_util = width / 2
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(centro_util, y_pos, "ATENTAMENTE")
    c.setFont("Helvetica", 10)
    c.drawCentredString(centro_util, y_pos - (4*mm), PDF_CONFIG['LEMA'])
    
    y_nombre_firma = y_pos - (20 * mm) 
    c.setFont("Helvetica", 9)
    c.drawCentredString(centro_util, y_nombre_firma, PDF_CONFIG['DIRECTOR_NAME'])
    c.drawCentredString(centro_util, y_nombre_firma - (3*mm), PDF_CONFIG['DIRECTOR_TITLE'])
    c.drawCentredString(centro_util, y_nombre_firma - (6*mm), "DE LA UNIVERSIDAD PEDAGÓGICA NACIONAL")
    c.drawCentredString(centro_util, y_nombre_firma - (9*mm), "UNIDAD 212 TEZIUTLÁN")

def wrap_text_justified(c, text, x, y, width, fontname, fontsize, leading=14):
    """Escribe texto justificado en el PDF."""
    lines = simpleSplit(text, fontname, fontsize, width)
    for line in lines:
        words = line.split()
        if not words: 
            y -= leading
            continue
        
        if len(words) == 1 or line == lines[-1]: 
            c.drawString(x, y, line)
        else:
            total_word_width = sum(c.stringWidth(w, fontname, fontsize) for w in words)
            space_width = (width - total_word_width) / (len(words) - 1)
            x_cursor = x
            for word in words:
                c.drawString(x_cursor, y, word)
                x_cursor += c.stringWidth(word, fontname, fontsize) + space_width
        y -= leading
    return y

def _draw_assignment_table(c, y_pos, width, df_asignaciones):
    """Dibuja la tabla de asignaciones y devuelve la nueva posición Y."""
    MARGEN_IZQ = 20 * mm
    ancho_util = width - (2 * MARGEN_IZQ)
    
    data_tabla = [['CLAVE','ASIGNATURA', 'HORARIO Y DÍA', 'SEM']]
    for _, row in df_asignaciones.iterrows():
        data_tabla.append([
            str(row.get('clave', '')), 
            str(row.get('subject', '')),
            f"{row.get('day','')} {row.get('start','')}-{row.get('end','')}",
            str(row.get('semestre',''))
        ])
    
    table = Table(data_tabla, colWidths=[ancho_util * p for p in [0.15, 0.40, 0.30, 0.15]])
    table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.darkgrey), 
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#E0E0E0")), 
        ('ALIGN', (0,0), (-1,-1), 'CENTER'), 
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    
    table_width, table_height = table.wrapOn(c, ancho_util, y_pos)
    y_tabla_draw = y_pos - table_height
    table.drawOn(c, MARGEN_IZQ, y_tabla_draw)
    return y_tabla_draw

def _create_oficio_body(c, y_pos, nombre_docente, df_asignaciones, is_base=True):
    """Dibuja el cuerpo del oficio (destinatario, párrafos, tabla) y devuelve la nueva posición Y."""
    MARGEN_IZQ, ancho_util = 20*mm, c._pagesize[0] - 40*mm
    
    c.setFont("Helvetica-Bold", 10)
    
    if is_base:
        c.drawString(MARGEN_IZQ, y_pos, f"MTRO. {nombre_docente.upper()}")
        c.setFont("Helvetica", 10)
        c.drawString(MARGEN_IZQ, y_pos - 15, "PERSONAL ACADÉMICO DE BASE")
        c.drawString(MARGEN_IZQ, y_pos - 30, "DE LA UPN-212 TEZIUTLÁN")
        c.drawString(MARGEN_IZQ, y_pos - 45, "P R E S E N T E")
        y_pos -= (45 + 20) 
    else: # Docente invitado
        # Formato actualizado según la solicitud del usuario
        c.drawString(MARGEN_IZQ, y_pos, f"C. {nombre_docente.upper()}")
        c.setFont("Helvetica", 10)
        c.drawString(MARGEN_IZQ, y_pos - 15, "PERSONAL DOCENTE INVITADO")
        c.drawString(MARGEN_IZQ, y_pos - 30, "DE LA UPN-212 TEZIUTLÁN")
        c.drawString(MARGEN_IZQ, y_pos - 45, "P R E S E N T E")
        y_pos -= (45 + 20)
    
    lics = df_asignaciones['licenciatura'].unique()
    texto_lic = f"en la {lics[0]}" if len(lics) == 1 else "en las LICENCIATURAS CORRESPONDIENTES"
    if is_base:
        texto_intro = (
            "En virtud de reunir características académicas y Profesionales Específicas y con base en el Reglamento Interior de Trabajo del Personal Docente de la Universidad Pedagógica Nacional, "
            "Título Octavo, Distribución de Labores, Jornada de Trabajo, Salario, Licencias y Comisiones, Capítulo I de la Distribución de Labores, Artículos 52 y 53, "
            f"se le ha asignado el siguiente curso {texto_lic}, que corresponde al periodo del 11 de agosto al 5 de diciembre del 2025 (fecha de cierre de periodo sujeta a cambios)"
        )
    else:
        texto_intro = (
            "En virtud de reunir características académicas y profesionales específicas; se le ha asignado el siguiente, "
            f"curso {texto_lic}, que corresponde al periodo del 11 de agosto al 5 de diciembre del 2025 (fecha de cierre de periodo sujeta a cambios)"
        )
    y_pos = wrap_text_justified(c, texto_intro, MARGEN_IZQ, y_pos, ancho_util, "Helvetica", 10, 13)
    
    y_pos = _draw_assignment_table(c, y_pos - (8*mm), c._pagesize[0], df_asignaciones)

    texto_cierre = (
        "Deseándole el mayor de los éxitos en el desempeño de esta tarea, aprovecho la oportunidad para invitarle a que, en el ejercicio de sus funciones, ponga lo mejor de su esfuerzo y dedicación "
        "al servicio de la Universidad Pedagógica Nacional, siguiendo las indicaciones institucionales, estableciendo comunicación permanente con su coordinador(a) y apoyando en las diversas actividades "
        "que fortalecen la formación de nuestros alumnos, así como la vida institucional de nuestra universidad."
    )
    y_pos = wrap_text_justified(c, texto_cierre, MARGEN_IZQ, y_pos - (10*mm), ancho_util, "Helvetica", 10, 13)
    return y_pos

# --- 3. FUNCIONES PÚBLICAS (PRINCIPALES) ---
def generar_oficio_base(nombre_docente, df_asignaciones):
    """Genera el PDF del oficio completo para un docente de BASE."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    
    _draw_background(c, width, height)
    
    y_actual = _draw_header(c, width, height)
    y_actual = _draw_date_and_subject(c, width, y_actual)
    y_actual = _create_oficio_body(c, y_actual, nombre_docente, df_asignaciones, is_base=True)
    _draw_signature_block(c, width, y_actual - (8*mm))
    
    c.save()
    buffer.seek(0)
    return buffer

def generar_oficio_invitado(nombre_docente, df_asignaciones):
    """Genera el PDF del oficio completo para un docente INVITADO."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    _draw_background(c, width, height)

    y_actual = _draw_header(c, width, height)
    y_actual = _draw_date_and_subject(c, width, y_actual)
    y_actual = _create_oficio_body(c, y_actual, nombre_docente, df_asignaciones, is_base=False)
    _draw_signature_block(c, width, y_actual - (8*mm))
    
    c.save()
    buffer.seek(0)
    return buffer
