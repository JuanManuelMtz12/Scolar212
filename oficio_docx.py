from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from datetime import datetime
import io

def generar_oficios_word_para_todos(teachers_data_list):
    document = Document()

    PDF_CONFIG = {
    'CIUDAD': 'Teziutlán, Pue.',
    'MEMBRETE_PATH': 'IMG1.png',
    'DIRECTOR_NAME': 'LIC. YUNERI CALIXTO PÉREZ',
    'DIRECTOR_TITLE': 'ENCARGADA DEL DESPACHO DE LA DIRECCIÓN',
    'LEMA': '"EDUCAR PARA TRANSFORMAR"'
}

    # Estilo base
    style = document.styles['Normal']
    style.font.name = 'Arial'
    style.font.size = Pt(11)

    for idx, (teacher, df_asignaciones) in enumerate(teachers_data_list):
        if idx > 0:
            document.add_page_break()

        # Fecha y asunto
        fecha = datetime.now()
        meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
                 "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
        fecha_str = f"Teziutlán, Pue., {fecha.day} de {meses[fecha.month - 1]} de {fecha.year}"

        p_fecha = document.add_paragraph(fecha_str)
        p_fecha.alignment = WD_ALIGN_PARAGRAPH.RIGHT

        p_asunto = document.add_paragraph("ASUNTO: ASIGNACIÓN DE CARGA ACADÉMICA")
        p_asunto.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_asunto.runs[0].bold = True

        document.add_paragraph()

        # Datos del docente
        document.add_paragraph(teacher['name'].upper()).runs[0].bold = True
        categoria = "PERSONAL ACADÉMICO DE BASE" if teacher['category'].upper() == 'BASE' else "DOCENTE INVITADO"
        document.add_paragraph(categoria)
        document.add_paragraph("DE LA UPN-212 TEZIUTLÁN" if teacher['category'].upper() == 'BASE' else "P R E S E N T E")

        document.add_paragraph()

        # Introducción
        periodo = "12 de agosto de 2024 al 6 de diciembre de 2024"
        lics = df_asignaciones['licenciatura'].unique()
        texto_lic = f"en la LICENCIATURA EN {lics[0]}" if len(lics) == 1 else "en las LICENCIATURAS CORRESPONDIENTES"

        if teacher['category'].upper() == 'BASE':
            intro = (f"En virtud de reunir características académicas y profesionales específicas y con base en el "
                     f"Reglamento Interior de Trabajo del Personal Docente de la Universidad Pedagógica Nacional, Título Octavo, "
                     f"Distribución de Labores, Jornada de Trabajo, Salario, Licencias y Comisiones, Capítulo I de la Distribución de Labores, "
                     f"Artículos 52 y 53, se le ha asignado el siguiente curso {texto_lic}, que corresponde al periodo {periodo}.")
        else:
            intro = (f"En virtud de reunir características académicas y profesionales específicas; se le ha asignado el siguiente curso "
                     f"{texto_lic}, que corresponde al periodo {periodo}.")

        document.add_paragraph(intro)

        document.add_paragraph()

        # Tabla de asignaciones
        table = document.add_table(rows=1, cols=4)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'CLAVE'
        hdr_cells[1].text = 'ASIGNATURA'
        hdr_cells[2].text = 'HORARIO Y DÍA'
        hdr_cells[3].text = 'SEM'

        day_map = {'LUN': 'Lunes', 'MAR': 'Martes', 'MIE': 'Miércoles', 'JUE': 'Jueves', 'VIE': 'Viernes', 'SAB': 'Sábado'}
        for _, row in df_asignaciones.iterrows():
            row_cells = table.add_row().cells
            row_cells[0].text = str(row.get('clave', ''))
            row_cells[1].text = row.get('subject', '')
            dia = day_map.get(row.get('day', '').upper(), row.get('day', ''))
            row_cells[2].text = f"{dia} de {row.get('start', '')} a {row.get('end', '')}"
            row_cells[3].text = str(row.get('semestre', ''))

        document.add_paragraph()

        # Cierre
        texto_cierre = ("Deseándole el mayor de los éxitos en el desempeño de esta tarea, aprovecho la oportunidad para invitarle a que, en el ejercicio de sus funciones, "
                        "ponga lo mejor de su esfuerzo y dedicación al servicio de la Universidad Pedagógica Nacional, siguiendo las indicaciones institucionales, "
                        "estableciendo comunicación permanente con su coordinador(a) y apoyando en las diversas actividades que fortalecen la formación de nuestros alumnos, "
                        "así como la vida institucional de nuestra universidad.")
        document.add_paragraph(texto_cierre)

        document.add_paragraph()

        # Firma
        firma = document.add_paragraph("ATENTAMENTE")
        firma.alignment = WD_ALIGN_PARAGRAPH.CENTER
        firma.runs[0].bold = True

        lema = document.add_paragraph('"EDUCAR PARA TRANSFORMAR"')
        lema.alignment = WD_ALIGN_PARAGRAPH.CENTER

        document.add_paragraph()

        document.add_paragraph(PDF_CONFIG['DIRECTOR_NAME']).alignment = WD_ALIGN_PARAGRAPH.CENTER
        document.add_paragraph(PDF_CONFIG['DIRECTOR_TITLE']).alignment = WD_ALIGN_PARAGRAPH.CENTER
        document.add_paragraph("DE LA UNIVERSIDAD PEDAGÓGICA NACIONAL").alignment = WD_ALIGN_PARAGRAPH.CENTER
        document.add_paragraph("UNIDAD 212 TEZIUTLÁN").alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Guardar a memoria (o puedes usar `document.save("Oficios.docx")` directamente)
    output = io.BytesIO()
    document.save(output)
    output.seek(0)
    return output
