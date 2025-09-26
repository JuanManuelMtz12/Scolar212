# horario_generator.py

import io
import os
import pandas as pd
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, Flowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime

class VerticalText(Flowable):
    # ... (Sin cambios en esta clase) ...
    """Clase para dibujar texto verticalmente en una tabla."""
    def __init__(self, text, font_name='Helvetica-Bold', font_size=14, text_color=colors.black):
        Flowable.__init__(self)
        self.text = text
        self.font_name = font_name
        self.font_size = font_size
        self.text_color = text_color
    
    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setFont(self.font_name, self.font_size)
        canvas.setFillColor(self.text_color)
        canvas.rotate(90)
        canvas.drawString(0.2 * inch, -0.25 * inch, self.text)
        canvas.restoreState()
    
    def wrap(self, availWidth, availHeight):
        text_width = self.canv.stringWidth(self.text, self.font_name, self.font_size)
        return (self.font_size, text_width)

class PDFGenerator:
    """Clase para generar reportes de horarios en PDF."""
    def __init__(self, logo_izq_path="gobierno.png", logo_der_path="UPN.png"):
        self.logo_izq_path = logo_izq_path
        self.logo_der_path = logo_der_path
        self.styles = getSampleStyleSheet()
        self.col_widths = [0.4*inch, 2.9*inch, 0.8*inch, 2.2*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch]
        self.dark_blue_bg = colors.HexColor('#2E4B6A')
        self.light_blue_bg = colors.HexColor('#DDEBF7')
        self.light_grey_bg = colors.HexColor('#D9E1E8')

    def _build_page_header(self, doc_width, main_title):
        # ... (Sin cambios en este método) ...
        logo_height, logo_width = 0.6 * inch, 1.2 * inch
        puebla_logo = Image(self.logo_izq_path, width=logo_width, height=logo_height, kind='proportional') if os.path.exists(self.logo_izq_path) else Spacer(logo_width, logo_height)
        upn_logo = Image(self.logo_der_path, width=logo_width, height=logo_height, kind='proportional') if os.path.exists(self.logo_der_path) else Spacer(logo_width, logo_height)
        institutional_texts = [
            Paragraph('UNIVERSIDAD PEDAGÓGICA NACIONAL', ParagraphStyle('inst2', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=9)),
            Paragraph('UNIDAD 212 TEZIUTLÁN, PUE.', ParagraphStyle('inst3', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=9)),
            Paragraph('ASIGNACIÓN DE CARGAS ACADÉMICAS', ParagraphStyle('inst1', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=9)),
            Spacer(1, 6),
            Paragraph(main_title, ParagraphStyle('MainTitle', fontSize=12, alignment=TA_CENTER, fontName='Helvetica-Bold'))
        ]
        header_table = Table([[puebla_logo, institutional_texts, upn_logo]], colWidths=[2*inch, doc_width - 4*inch, 2*inch])
        header_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (0, 0), (0, 0), 'LEFT'), ('ALIGN', (1, 0), (1, 0), 'CENTER'), ('ALIGN', (2, 0), (2, 0), 'RIGHT')]))
        return header_table

    def _build_info_header_table(self, licenciatura_info, plan_info, unidad_info, coordinador_info, periodo_info): # <--- MODIFICADO: periodo_info ya no tiene valor por defecto
        # ... (Sin cambios en este método, solo se quita el valor por defecto de periodo_info) ...
        style_label = ParagraphStyle('HeaderLabel', fontName='Helvetica-Bold', fontSize=8, textColor=colors.white, alignment=TA_RIGHT, rightIndent=6)
        style_value = ParagraphStyle('HeaderValue', fontName='Helvetica-Bold', fontSize=9, textColor=colors.black, alignment=TA_CENTER)
        data = [
            [Paragraph('LICENCIATURA:', style_label), Paragraph(licenciatura_info or "N/D", style_value), Paragraph('PERIODO:', style_label), Paragraph(periodo_info or "N/D", style_value), Paragraph('PLAN:', style_label), Paragraph(plan_info or "N/D", style_value)],
            [Paragraph('UNIDAD:', style_label), Paragraph(unidad_info or "N/D", style_value), Paragraph('COORDINADOR:', style_label), Paragraph(coordinador_info or "N/A", style_value), None, None]
        ]
        col_widths_info = [1.1*inch, (self.col_widths[1] + self.col_widths[2]) - 1.1*inch, 0.8*inch, (self.col_widths[3] + self.col_widths[4] + self.col_widths[5]) - 0.8*inch, 0.5*inch, (self.col_widths[6] + self.col_widths[7] + self.col_widths[8]) - 0.5*inch]
        table = Table(data, colWidths=col_widths_info)
        table.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('GRID', (0,0), (-1,-1), 1, colors.black), ('BACKGROUND', (0,0), (0,0), self.dark_blue_bg), ('BACKGROUND', (2,0), (2,0), self.dark_blue_bg), ('BACKGROUND', (4,0), (4,0), self.dark_blue_bg), ('BACKGROUND', (1,0), (1,0), self.light_grey_bg), ('BACKGROUND', (3,0), (3,0), self.light_grey_bg), ('BACKGROUND', (5,0), (5,0), self.light_grey_bg), ('BACKGROUND', (0,1), (0,1), self.dark_blue_bg), ('BACKGROUND', (2,1), (2,1), self.dark_blue_bg), ('BACKGROUND', (1,1), (1,1), self.light_grey_bg), ('BACKGROUND', (3,1), (-1,-1), self.light_grey_bg), ('SPAN', (3,1), (5,1))]))
        return table

    def _build_schedule_table(self, group_name, df_horario, include_asesor=True):
        # ... (Sin cambios en este método) ...
        style_h = ParagraphStyle('Header', fontName='Helvetica-Bold', fontSize=7, alignment=TA_CENTER, textColor=colors.white)
        style_c = ParagraphStyle('Cell', fontSize=7, alignment=TA_CENTER, leading=8)
        dias = ['LUN', 'MAR', 'MIE', 'JUE', 'VIE', 'SAB']
        header_cols = ['ASIGNATURA', 'CLAVE']
        if include_asesor:
            header_cols.append('ASESOR')
        header_cols.extend([d for d in dias if d in df_horario.columns])
        schedule_data = [[Paragraph(col, style_h) for col in header_cols]]
        for _, row in df_horario.iterrows():
            styled_row = [Paragraph(str(row.get(col, '')).replace("\\n", "<br/>"), style_c) for col in ['Materia', 'Clave']]
            if include_asesor:
                styled_row.append(Paragraph(str(row.get('Asesor', '')).replace("\\n", "<br/>"), style_c))
            for dia in dias:
                if dia in df_horario.columns:
                    styled_row.append(Paragraph(str(row.get(dia, '')), style_c))
            schedule_data.append(styled_row)
        vertical_text = VerticalText(str(group_name), text_color=colors.white)
        final_table_data = []
        final_table_data.append([vertical_text] + schedule_data[0])
        for data_row in schedule_data[1:]:
            final_table_data.append([''] + data_row)
        col_widths_main = self.col_widths[1:] if include_asesor else [self.col_widths[1], self.col_widths[2]] + self.col_widths[4:]
        final_col_widths = [self.col_widths[0]] + col_widths_main
        final_table = Table(final_table_data, colWidths=final_col_widths, repeatRows=1)
        final_table.setStyle(TableStyle([
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('INNERGRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BACKGROUND', (1, 0), (-1, 0), self.dark_blue_bg),
            *[(('BACKGROUND', (1, i), (-1, i), self.light_blue_bg if i % 2 != 0 else colors.white)) for i in range(1, len(final_table_data))],
            ('BACKGROUND', (0, 0), (0, -1), self.dark_blue_bg),
            ('SPAN', (0, 0), (0, -1)),
        ]))
        return final_table
    
    # 1. SE ACTUALIZA LA FIRMA DE LA FUNCIÓN
    # Reemplaza tu método actual con este
    def prepare_and_generate_horario_pdf(self, db, pid, school_cycle_id, report_type='group'):
        """Método principal que consulta, prepara los datos y genera el PDF de horarios."""
        program = db.execute(
            'SELECT p.*, t.name as coord_name FROM programs p LEFT JOIN teachers t ON p.coordinator_id = t.id WHERE p.id = ?',
            (pid,)
        ).fetchone()
        if not program:
            return None, None, f'El programa con ID {pid} no existe.'

        # --- CAMBIO CLAVE: CONSULTAR FECHAS Y FORMATEARLAS ---
        # 1. Se consulta la tabla school_cycles para obtener las fechas
        school_cycle = db.execute('SELECT start_date, end_date FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
        if not school_cycle:
            return None, None, f'El ciclo escolar con ID {school_cycle_id} no existe.'

        # 2. Se convierten las fechas de texto a objetos de fecha
        try:
            start_date = datetime.strptime(school_cycle['start_date'], '%Y-%m-%d')
            end_date = datetime.strptime(school_cycle['end_date'], '%Y-%m-%d')
            
            # 3. Se formatean para obtener el nombre del mes en español
            # Se usa un diccionario para la traducción manual de los meses
            meses = {
                "January": "ENERO", "February": "FEBRERO", "March": "MARZO",
                "April": "ABRIL", "May": "MAYO", "June": "JUNIO",
                "July": "JULIO", "August": "AGOSTO", "September": "SEPTIEMBRE",
                "October": "OCTUBRE", "November": "NOVIEMBRE", "December": "DICIEMBRE"
            }
            start_month = meses[start_date.strftime('%B')]
            end_month = meses[end_date.strftime('%B')]
            
            # Se crea el texto final para el periodo
            periodo_info = f"{start_month} - {end_month} {end_date.year}"

        except (ValueError, TypeError):
            # Si las fechas no son válidas, se usa un valor por defecto
            periodo_info = "Periodo no definido"


        query = """
            SELECT g.name AS "Grupo", sb.clave AS "Clave", sb.name AS "Materia", 
                   t.name AS "Asesor", sc.day, 
                   printf('%02d:00-%02d:00', sc.start_hour, sc.end_hour) AS horario 
            FROM schedule sc 
            JOIN subjects sb ON sc.subject_id = sb.id 
            JOIN teachers t ON sc.teacher_id = t.id 
            JOIN groups g ON sc.group_id = g.id 
            WHERE sb.program_id = ? AND sc.school_cycle_id = ?
        """
        
        data = db.execute(query, (pid, school_cycle_id)).fetchall()
        if not data:
            return None, None, f'No hay asignaciones en este programa para el ciclo seleccionado.'

        df = pd.DataFrame(data, columns=['Grupo', 'Clave', 'Materia', 'Asesor', 'day', 'horario'])
        
        grouped_data = {}
        for group_name, df_group in df.groupby('Grupo'):
            index_cols = ['Materia', 'Clave', 'Asesor']
            df_horario = df_group.pivot_table(index=index_cols, columns='day', values='horario', aggfunc='first').reset_index()
            dias_semana = ['LUN', 'MAR', 'MIE', 'JUE', 'VIE', 'SAB']
            column_order = index_cols + [d for d in dias_semana if d in df_horario.columns]
            df_horario = df_horario.reindex(columns=column_order).fillna('')
            grouped_data[group_name] = df_horario.sort_values(by=index_cols)

        main_title = f"HORARIO POR GRUPO: {program['name']}"
        filename_prefix = "Horario_por_Grupo_"
        
        plan_info = program['plan'] if 'plan' in program.keys() else 'N/D'
        coordinador_info = program['coord_name'] if 'coord_name' in program.keys() and program['coord_name'] else "No asignado"

        buffer = self._generate_horario_pdf_doc(
            grouped_data, 
            program['name'], 
            plan_info, 
            "212 TEZIUTLÁN", 
            coordinador_info,
            main_title,
            periodo_info
        )
        # Se actualiza el nombre del archivo para que sea más claro
        filename = f"{filename_prefix}{program['name'].replace(' ', '_')}_{periodo_info.replace(' ', '_').replace('-', '')}.pdf"
        
        return buffer, filename, None

    # --- CAMBIO CLAVE ---
    # Reemplaza tu método de ayuda con este para que acepte el nuevo parámetro 'periodo_info'
    def _generate_horario_pdf_doc(self, grouped_data, licenciatura_info, plan_info, unidad_info, coordinador_info, main_title, periodo_info):
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=0.4*inch, leftMargin=0.4*inch, topMargin=0.4*inch, bottomMargin=0.4*inch)
        story = []
        story.append(self._build_page_header(doc.width, main_title))
        story.append(Spacer(1, 0.2 * inch))
        
        # Se pasa el periodo a la tabla de información
        info_table = self._build_info_header_table(licenciatura_info, plan_info, unidad_info, coordinador_info, periodo_info)
        story.append(info_table)
        
        story.append(Spacer(1, 0.2 * inch))
        if not grouped_data:
            story.append(Paragraph("No hay datos de horario para mostrar.", self.styles['Normal']))
        else:
            for group_name in sorted(grouped_data.keys()):
                df_group = grouped_data[group_name]
                if df_group.empty: continue
                
                schedule_table = self._build_schedule_table(group_name, df_group)
                story.append(schedule_table)
                story.append(Spacer(1, 0.2 * inch))
        doc.build(story)
        buffer.seek(0)
        return buffer

    def _draw_teacher_report(self, teacher_name, grouped_by_program_data):
        # ... (Sin cambios en este método) ...
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), topMargin=0.4*inch, bottomMargin=0.4*inch)
        story = []
        main_title = f"CARGA ACADÉMICA: {teacher_name.upper()}"
        story.append(self._build_page_header(doc.width, main_title))
        story.append(Spacer(1, 0.2 * inch))
        for program_name, groups in sorted(grouped_by_program_data.items()):
            story.append(Paragraph(f"<b>LICENCIATURA: {program_name}</b>", self.styles['h2']))
            story.append(Spacer(1, 0.1 * inch))
            for group_name, df_group in sorted(groups.items()):
                schedule_table = self._build_schedule_table(group_name, df_group, include_asesor=False)
                story.append(schedule_table)
                story.append(Spacer(1, 0.2 * inch))
        doc.build(story)
        buffer.seek(0)
        return buffer