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

    def _build_info_header_table(self, licenciatura_info, plan_info, unidad_info, coordinador_info, periodo_info):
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
    
    def generate(self, db, pid, school_cycle_id, report_type='group'):
        """Método principal que consulta, prepara los datos y genera el PDF de horarios."""
        program = db.execute(
            'SELECT p.*, t.name as coord_name FROM programs p LEFT JOIN teachers t ON p.coordinator_id = t.id WHERE p.id = ?',
            (pid,)
        ).fetchone()
        if not program:
            return None, None, f'El programa con ID {pid} no existe.'

        school_cycle = db.execute('SELECT start_date, end_date FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
        if not school_cycle:
            return None, None, f'El ciclo escolar con ID {school_cycle_id} no existe.'

        try:
            start_date = datetime.strptime(school_cycle['start_date'], '%Y-%m-%d')
            end_date = datetime.strptime(school_cycle['end_date'], '%Y-%m-%d')
            meses = {
                "January": "ENERO", "February": "FEBRERO", "March": "MARZO",
                "April": "ABRIL", "May": "MAYO", "June": "JUNIO",
                "July": "JULIO", "August": "AGOSTO", "September": "SEPTIEMBRE",
                "October": "OCTUBRE", "November": "NOVIEMBRE", "December": "DICIEMBRE"
            }
            start_month = meses[start_date.strftime('%B')]
            end_month = meses[end_date.strftime('%B')]
            periodo_info = f"{start_month} - {end_month} {end_date.year}"
        except (ValueError, TypeError):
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
        filename = f"{filename_prefix}{program['name'].replace(' ', '_')}_{periodo_info.replace(' ', '_').replace('-', '')}.pdf"
        
        return buffer, filename, None

    def _generate_horario_pdf_doc(self, grouped_data, licenciatura_info, plan_info, unidad_info, coordinador_info, main_title, periodo_info):
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=0.4*inch, leftMargin=0.4*inch, topMargin=0.4*inch, bottomMargin=0.4*inch)
        story = []
        story.append(self._build_page_header(doc.width, main_title))
        story.append(Spacer(1, 0.2 * inch))
        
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

class MaestriaPDFGenerator:
    """Clase dedicada a generar el reporte de horarios para Maestrías."""
    
    def __init__(self, logo_izq_path="gobierno.png", logo_der_path="UPN.png"):
        self.logo_izq_path = logo_izq_path
        self.logo_der_path = logo_der_path
        self.styles = getSampleStyleSheet()
        self.dark_blue_bg = colors.HexColor('#2E4B6A')
        self.light_grey_bg = colors.HexColor('#D9E1E8')

    def _build_page_header(self, doc_width):
        """Construye el encabezado superior de la página."""
        logo_height, logo_width = 0.6 * inch, 1.2 * inch
        upn_logo = Image(self.logo_der_path, width=logo_width, height=logo_height, kind='proportional') if os.path.exists(self.logo_der_path) else Spacer(logo_width, logo_height)
        
        institutional_texts = [
            Paragraph('UNIVERSIDAD PEDAGÓGICA NACIONAL', ParagraphStyle('inst2', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
            Paragraph('UNIDAD 212 TEZIUTLÁN, PUE.', ParagraphStyle('inst3', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
            Paragraph('ASIGNACIÓN DE CARGAS ACADÉMICAS', ParagraphStyle('inst1', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
        ]
        
        header_table = Table([['', institutional_texts, upn_logo]], colWidths=[2*inch, doc_width - 4*inch, 2*inch])
        header_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
        return header_table

    def _build_maestria_header_table(self, maestria_info, periodo_info, coordinador_info):
        """Construye la tabla de información de la maestría."""
        style_label = ParagraphStyle('HeaderLabel', fontName='Helvetica-Bold', fontSize=9, textColor=colors.white, alignment=TA_CENTER)
        style_value = ParagraphStyle('HeaderValue', fontName='Helvetica-Bold', fontSize=9, textColor=colors.black, alignment=TA_CENTER)
        
        data = [
            [Paragraph('MAESTRIA:', style_label), Paragraph(maestria_info, style_value), Paragraph('PERIODO:', style_label), Paragraph(periodo_info, style_value)],
            [Paragraph('UNIDAD:', style_label), Paragraph("212 Teziutlán", style_value), Paragraph('COORDINADOR:', style_label), Paragraph(coordinador_info, style_value)]
        ]
        
        table = Table(data, colWidths=[1*inch, 4.5*inch, 1.5*inch, 3.3*inch])
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (0,0), self.dark_blue_bg),
            ('BACKGROUND', (2,0), (2,0), self.dark_blue_bg),
            ('BACKGROUND', (0,1), (0,1), self.dark_blue_bg),
            ('BACKGROUND', (2,1), (2,1), self.dark_blue_bg),
            ('BACKGROUND', (1,0), (1,0), self.light_grey_bg),
            ('BACKGROUND', (3,0), (3,0), self.light_grey_bg),
            ('BACKGROUND', (1,1), (1,1), self.light_grey_bg),
            ('BACKGROUND', (3,1), (3,1), self.light_grey_bg),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return table

    def _build_maestria_schedule_table(self, df_maestria):
        """Construye la tabla principal de horarios de maestría."""
        style_h = ParagraphStyle('Header', fontName='Helvetica-Bold', fontSize=8, alignment=TA_CENTER, textColor=colors.white)
        style_c = ParagraphStyle('Cell', fontSize=8, alignment=TA_CENTER, leading=9)
        style_c_left = ParagraphStyle('CellLeft', fontSize=8, alignment=TA_LEFT, leading=9, leftIndent=4)

        header = [Paragraph(h, style_h) for h in ['ESPECIALIZACIÓN', 'MÓDULO', 'ASESOR', 'HORARIO', 'SESIONES', 'INICIO', 'CIERRE']]
        
        table_data = [header]
        for _, row in df_maestria.iterrows():
            sesiones_text = str(row.get('Sesiones', '')).replace(' Y ', '<br/>Y<br/>')
            
            data_row = [
                Paragraph(str(row.get('Especializacion', '')), style_c_left),
                Paragraph(str(row.get('Modulo', '')), style_c_left),
                Paragraph(str(row.get('Asesor', '')), style_c),
                Paragraph(str(row.get('Horario', '')), style_c),
                Paragraph(sesiones_text, style_c_left),
                Paragraph(str(row.get('Inicio', '')), style_c),
                Paragraph(str(row.get('Cierre', '')), style_c),
            ]
            table_data.append(data_row)
            
        table = Table(table_data, colWidths=[2.5*inch, 2*inch, 1.5*inch, 1*inch, 2*inch, 0.65*inch, 0.65*inch], repeatRows=1)
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (-1,0), self.dark_blue_bg),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            *[(('BACKGROUND', (0, i), (-1, i), self.light_grey_bg if i % 2 == 0 else colors.white)) for i in range(1, len(table_data))],
        ]))
        return table

    def _build_signature_table(self, coordinador, subdirector, director):
        """Construye la tabla de firmas."""
        style_label = ParagraphStyle('SignLabel', fontName='Helvetica-Bold', fontSize=9, alignment=TA_CENTER)
        style_firma = ParagraphStyle('SignFirma', fontName='Helvetica', fontSize=9, alignment=TA_CENTER)
        
        data = [
            [Paragraph('COORDINADOR', style_label), Paragraph('SUBDIRECTOR ACADÉMICO', style_label), Paragraph('DIRECTOR', style_label)],
            [Paragraph(coordinador, style_firma), Paragraph(subdirector, style_firma), Paragraph(director, style_firma)],
            [Paragraph('FIRMA', style_firma), Paragraph('FIRMA', style_firma), Paragraph('FIRMA', style_firma)]
        ]
        
        table = Table(data, colWidths=[3.4*inch, 3.4*inch, 3.4*inch], rowHeights=[0.25*inch, 0.25*inch, 0.8*inch])
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('VALIGN', (0,2), (-1,2), 'BOTTOM'),
        ]))
        return table

    def generate(self, db, pid, school_cycle_id):
        """Método principal que consulta y genera el PDF de maestría."""
        
        program = db.execute(
            'SELECT p.name, t.name as coord_name FROM programs p LEFT JOIN teachers t ON p.coordinator_id = t.id WHERE p.id = ?',
            (pid,)
        ).fetchone()
        if not program:
            return None, None, f'El programa de maestría con ID {pid} no existe.'

        school_cycle = db.execute('SELECT start_date, end_date FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
        if not school_cycle:
            return None, None, f'El ciclo escolar con ID {school_cycle_id} no existe.'

        try:
            start_date = datetime.strptime(school_cycle['start_date'], '%Y-%m-%d')
            end_date = datetime.strptime(school_cycle['end_date'], '%Y-%m-%d')
            meses = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]
            periodo_info = f"{meses[start_date.month-1]} - {meses[end_date.month-1]} {end_date.year}"
        except (ValueError, TypeError):
            periodo_info = "Periodo no definido"

        query = """
            SELECT 
                g.name AS "Especializacion",
                m.name || ' (CLAVE ' || m.order_num || ')' AS "Modulo",
                t.name AS "Asesor",
                group_concat(printf('%s De %02d:00 a %02d:00', sch.day, sch.start_hour, sch.end_hour), '\n') AS "Horario",
                'SESIONES PRESENCIALES:\nAGOSTO sábados 09, 16, 23 y 30\nSEPTIEMBRE sábados 06, 13, 20 y 27\nY\nTrabajo en línea' AS "Sesiones"
            FROM schedule sch
            JOIN groups g ON sch.group_id = g.id
            JOIN modules m ON sch.subject_id = m.id
            JOIN teachers t ON sch.teacher_id = t.id
            WHERE m.program_id = ? AND sch.school_cycle_id = ?
            GROUP BY g.id, m.id
            ORDER BY g.name, m.order_num;
        """
        data = db.execute(query, (pid, school_cycle_id)).fetchall()
        if not data:
            return None, None, f'No hay asignaciones para la maestría "{program["name"]}" en el ciclo seleccionado.'

        df_maestria = pd.DataFrame(data, columns=['Especializacion', 'Modulo', 'Asesor', 'Horario', 'Sesiones'])
        
        df_maestria['Inicio'] = school_cycle['start_date']
        df_maestria['Cierre'] = school_cycle['end_date']

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=0.4*inch, leftMargin=0.4*inch, topMargin=0.2*inch, bottomMargin=0.2*inch)
        
        story = []
        story.append(self._build_page_header(doc.width))
        story.append(Spacer(1, 0.1 * inch))
        
        coordinador_info = program['coord_name'] or "Dra. Edith Lyons López"

        info_table = self._build_maestria_header_table(program['name'], periodo_info, coordinador_info)
        story.append(info_table)
        story.append(Spacer(1, 0.1 * inch))
        
        schedule_table = self._build_maestria_schedule_table(df_maestria)
        story.append(schedule_table)
        story.append(Spacer(1, 0.2 * inch))
        
        signature_table = self._build_signature_table(
            coordinador="DRA. EDITH LYONS LÓPEZ",
            subdirector="DR. JOSÉ FERMÍN OSORIO SANTOS",
            director="LIC. YUNERI CALIXTO PÉREZ"
        )
        story.append(signature_table)

        doc.build(story)
        buffer.seek(0)
        
        filename = f"Horario_Maestria_{program['name'].replace(' ', '_')}_{periodo_info.replace(' ', '_')}.pdf"
        
        return buffer, filename, None
class LeipPDFGenerator:
    """Clase dedicada a generar el reporte de horarios para LEIP."""
    
    def __init__(self, logo_izq_path="gobierno.png", logo_der_path="UPN.png"):
        self.logo_izq_path = logo_izq_path
        self.logo_der_path = logo_der_path
        self.styles = getSampleStyleSheet()
        self.dark_blue_bg = colors.HexColor('#2E4B6A')
        # Se añade la definición del color que faltaba
        self.light_blue_bg = colors.HexColor('#DDEBF7')

    def _build_page_header(self, doc_width):
        """Construye el encabezado superior de la página."""
        logo_height, logo_width = 0.6 * inch, 1.2 * inch
        upn_logo = Image(self.logo_der_path, width=logo_width, height=logo_height, kind='proportional') if os.path.exists(self.logo_der_path) else Spacer(logo_width, logo_height)
        
        institutional_texts = [
            Paragraph('UNIVERSIDAD PEDAGÓGICA NACIONAL', ParagraphStyle('inst2', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
            Paragraph('UNIDAD 212 TEZIUTLÁN, PUE.', ParagraphStyle('inst3', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
            Paragraph('ASIGNACIÓN DE CARGAS ACADÉMICAS', ParagraphStyle('inst1', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
        ]
        
        header_table = Table([['', institutional_texts, upn_logo]], colWidths=[2*inch, doc_width - 4*inch, 2*inch])
        header_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
        return header_table

    def _build_leip_header_table(self, licenciatura_info, periodo_info, coordinador_info):
        """Construye la tabla de información de LEIP."""
        style_label = ParagraphStyle('HeaderLabel', fontName='Helvetica-Bold', fontSize=9, textColor=colors.white, alignment=TA_CENTER)
        style_value = ParagraphStyle('HeaderValue', fontName='Helvetica', fontSize=9, textColor=colors.black, alignment=TA_CENTER)
        
        data = [
            [Paragraph('LICENCIATURA:', style_label), Paragraph(licenciatura_info, style_value), Paragraph('PLAN:', style_label), Paragraph('MODULAR', style_value), Paragraph('PERIODO:', style_label), Paragraph(periodo_info, style_value)],
            [Paragraph('UNIDAD:', style_label), Paragraph('212 TEZIUTLÁN Y SUBSEDES REGIONALES', style_value), Paragraph('COORDINADOR:', style_label), Paragraph(coordinador_info, style_value), None, None]
        ]
        
        table = Table(data, colWidths=[1.2*inch, 3.1*inch, 0.6*inch, 1.2*inch, 1.2*inch, 3*inch])
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (0,0), self.dark_blue_bg),
            ('BACKGROUND', (2,0), (2,0), self.dark_blue_bg),
            ('BACKGROUND', (4,0), (4,0), self.dark_blue_bg),
            ('BACKGROUND', (0,1), (0,1), self.dark_blue_bg),
            ('BACKGROUND', (2,1), (2,1), self.dark_blue_bg),
            ('SPAN', (3,1), (5,1)),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return table

    def _build_leip_schedule_table(self, df_leip):
        """Construye la tabla principal de horarios de LEIP."""
        style_h = ParagraphStyle('Header', fontName='Helvetica-Bold', fontSize=9, alignment=TA_CENTER, textColor=colors.white)
        style_c = ParagraphStyle('Cell', fontSize=8, alignment=TA_CENTER, leading=10)
        style_c_left = ParagraphStyle('CellLeft', fontSize=8, alignment=TA_LEFT, leading=10, leftIndent=4)

        header = [Paragraph(h, style_h) for h in ['MATERIA', 'MODULO', 'ASESOR', 'INICIO DE MODULO', 'TERMINO DE MODULO']]
        
        table_data = [header]
        for _, row in df_leip.iterrows():
            data_row = [
                Paragraph(str(row.get('Materia', '')), style_c_left),
                Paragraph(str(row.get('Modulo', '')).replace("\n", "<br/>"), style_c_left),
                Paragraph(str(row.get('Asesor', '')), style_c),
                Paragraph(str(row.get('Inicio', '')), style_c),
                Paragraph(str(row.get('Cierre', '')), style_c),
            ]
            table_data.append(data_row)
            
        table = Table(table_data, colWidths=[3.3*inch, 3*inch, 2.5*inch, 0.8*inch, 0.8*inch], repeatRows=1)
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (-1,0), self.dark_blue_bg),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            *[(('BACKGROUND', (0, i), (-1, i), self.light_blue_bg if i % 2 != 0 else colors.white)) for i in range(1, len(table_data))],
        ]))
        return table
        
    def _build_signature_section(self, coordinador_name):
        """Crea la sección de la firma del coordinador."""
        styles = getSampleStyleSheet()
        style_center = ParagraphStyle('Signature', parent=styles['Normal'], alignment=TA_CENTER)
        
        signature_elements = [
            Spacer(1, 0.5 * inch),
            Paragraph("Atentamente,", style_center),
            Spacer(1, 0.5 * inch),
            Paragraph("___________________________", style_center),
            Paragraph(f"<b>{coordinador_name.upper()}</b>", style_center),
            Paragraph("Coordinador. LEIP", style_center),
        ]
        return signature_elements

    def generate(self, db, pid, school_cycle_id):
        """Método principal que consulta y genera el PDF de LEIP."""
        
        program = db.execute(
            'SELECT p.name, se.name as sede_name, t.name as coord_name FROM programs p LEFT JOIN teachers t ON p.coordinator_id = t.id LEFT JOIN sedes se ON p.sede_id = se.id WHERE p.id = ?',
            (pid,)
        ).fetchone()
        if not program:
            return None, None, f'El programa LEIP con ID {pid} no existe.'

        school_cycle = db.execute('SELECT name, start_date, end_date FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
        if not school_cycle:
            return None, None, f'El ciclo escolar con ID {school_cycle_id} no existe.'

        periodo_info = school_cycle['name']

        query = """
            SELECT 
                s.name AS "Materia",
                'MODULO ' || COALESCE(m.order_num, 'N/A') || '\nGRUPO "' || g.name || '"\n' || COALESCE(se.name, 'N/A') AS "Modulo",
                t.name AS "Asesor",
                cy.start_date as "Inicio",
                cy.end_date as "Cierre"
            FROM schedule sch
            JOIN subjects s ON sch.subject_id = s.id
            LEFT JOIN modules m ON s.module_id = m.id
            JOIN groups g ON sch.group_id = g.id
            JOIN teachers t ON sch.teacher_id = t.id
            JOIN programs p ON s.program_id = p.id
            LEFT JOIN sedes se ON p.sede_id = se.id
            JOIN school_cycles cy ON sch.school_cycle_id = cy.id
            WHERE s.program_id = ? AND sch.school_cycle_id = ?
            ORDER BY s.name, g.name;
        """
        
        data = db.execute(query, (pid, school_cycle_id)).fetchall()
        if not data:
            return None, None, f'No hay asignaciones para LEIP en el ciclo seleccionado.'

        df_leip = pd.DataFrame(data, columns=['Materia', 'Modulo', 'Asesor', 'Inicio', 'Cierre'])

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=0.4*inch, leftMargin=0.4*inch, topMargin=0.2*inch, bottomMargin=0.2*inch)
        
        story = []
        story.append(self._build_page_header(doc.width))
        story.append(Spacer(1, 0.1 * inch))
        
        coordinador_info = program['coord_name'] or "MTRO. OLIVER MORA JUÁREZ"
        info_table = self._build_leip_header_table(program['name'], periodo_info, coordinador_info)
        story.append(info_table)
        story.append(Spacer(1, 0.1 * inch))
        
        schedule_table = self._build_leip_schedule_table(df_leip)
        story.append(schedule_table)
        
        story.extend(self._build_signature_section(coordinador_info))

        doc.build(story)
        buffer.seek(0)
        
        filename = f"Horario_LEIP_{program['name'].replace(' ', '_')}_{periodo_info.replace(' ', '_')}.pdf"
        
        return buffer, filename, None

# --- INICIO: NUEVA CLASE PARA MAESTRÍA EN EDUCACIÓN MEDIA SUPERIOR ---
class MaestriaMediaSuperiorPDFGenerator:
    """Clase dedicada a generar el reporte para Maestría en Educación Media Superior con el nuevo diseño."""
    
    def __init__(self, logo_der_path="UPN.png"):
        self.logo_der_path = logo_der_path
        self.styles = getSampleStyleSheet()
        self.dark_blue_bg = colors.HexColor('#2E4B6A')
        self.light_blue_bg = colors.HexColor('#5B9BD5')

    def _build_page_header(self, doc_width):
        logo_height, logo_width = 0.6 * inch, 0.6 * inch
        upn_logo = Image(self.logo_der_path, width=logo_width, height=logo_height, kind='proportional') if os.path.exists(self.logo_der_path) else Spacer(logo_width, logo_height)
        institutional_texts = [
            Paragraph('UNIVERSIDAD PEDAGÓGICA NACIONAL', ParagraphStyle('inst2', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
            Paragraph('UNIDAD 212 TEZIUTLÁN, PUE.', ParagraphStyle('inst3', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
            Paragraph('ASIGNACIÓN DE CARGAS ACADÉMICAS', ParagraphStyle('inst1', alignment=TA_CENTER, fontName='Helvetica-Bold', fontSize=10)),
        ]
        header_table = Table([[institutional_texts, upn_logo]], colWidths=[doc_width - logo_width - 0.1*inch, logo_width])
        header_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (1, 0), (1, 0), 'RIGHT')]))
        return header_table

    def _build_maestria_header_table(self, maestria_info, periodo_info, coordinador_info):
        style_label = ParagraphStyle('HeaderLabel', fontName='Helvetica-Bold', fontSize=9, textColor=colors.white, alignment=TA_CENTER)
        style_value = ParagraphStyle('HeaderValue', fontName='Helvetica-Bold', fontSize=9, textColor=colors.black, alignment=TA_CENTER)
        data = [
            [Paragraph('MAESTRIA:', style_label), Paragraph(maestria_info, style_value), Paragraph('PERIODO:', style_label), Paragraph(periodo_info, style_value)],
            [Paragraph('UNIDAD:', style_label), Paragraph("212 Teziutlán", style_value), Paragraph('COORDINADOR:', style_label), Paragraph(coordinador_info, style_value)]
        ]
        table = Table(data, colWidths=[1.2*inch, 4.3*inch, 1.2*inch, 3.5*inch], rowHeights=[0.3*inch, 0.3*inch])
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BACKGROUND', (0,0), (0,0), self.dark_blue_bg), ('BACKGROUND', (2,0), (2,0), self.dark_blue_bg),
            ('BACKGROUND', (0,1), (0,1), self.dark_blue_bg), ('BACKGROUND', (2,1), (2,1), self.dark_blue_bg),
            ('BACKGROUND', (1,0), (1,0), self.light_blue_bg), ('BACKGROUND', (3,0), (3,0), self.light_blue_bg),
            ('BACKGROUND', (1,1), (1,1), self.light_blue_bg), ('BACKGROUND', (3,1), (3,1), self.light_blue_bg),
        ]))
        return table

    def _build_maestria_schedule_table(self, df_maestria):
        style_h = ParagraphStyle('Header', fontName='Helvetica-Bold', fontSize=9, alignment=TA_CENTER, textColor=colors.white)
        style_c = ParagraphStyle('Cell', fontSize=8, alignment=TA_CENTER, leading=10)
        style_c_left = ParagraphStyle('CellLeft', fontSize=8, alignment=TA_LEFT, leading=10, leftIndent=4)
        header = [Paragraph(h, style_h) for h in ['ESPECIALIZACIÓN', 'MÓDULO', 'ASESOR', 'HORARIO', 'DÍA', 'PERIODO']]
        table_data = [header]
        for _, row in df_maestria.iterrows():
            data_row = [
                Paragraph(str(row.get('Especializacion', '')), style_c_left), Paragraph(str(row.get('Modulo', '')), style_c_left),
                Paragraph(str(row.get('Asesor', '')), style_c), Paragraph(str(row.get('Horario', '')), style_c),
                Paragraph(str(row.get('Dia', '')), style_c), Paragraph(str(row.get('Periodo', '')), style_c_left),
            ]
            table_data.append(data_row)
        table = Table(table_data, colWidths=[2.5*inch, 2.5*inch, 2*inch, 1*inch, 1.2*inch, 1.2*inch], repeatRows=1)
        table.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black), ('BACKGROUND', (0,0), (-1,0), colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return table

    def generate(self, db, pid, school_cycle_id):
        program = db.execute('SELECT p.name, t.name as coord_name FROM programs p LEFT JOIN teachers t ON p.coordinator_id = t.id WHERE p.id = ?', (pid,)).fetchone()
        if not program: return None, None, f'El programa de maestría con ID {pid} no existe.'
        school_cycle = db.execute('SELECT name FROM school_cycles WHERE id = ?', (school_cycle_id,)).fetchone()
        if not school_cycle: return None, None, f'El ciclo escolar con ID {school_cycle_id} no existe.'
        periodo_info = school_cycle['name'] or "No definido"
        query = """
            SELECT 
                g.name AS "Especializacion",
                'GRUPO ' || m.name || '<br/>COMPETENCIAS PARA LA DOCENCIA' AS "Modulo",
                t.name AS "Asesor",
                printf('%02d:00 - %02d:00', sch.start_hour, sch.end_hour) AS "Horario",
                'Sábados (sesión presencial)<br/>Y<br/>trabajo en línea<br/>(plataforma UPN)' AS "Dia",
                'SEP 06, 13, 20, 27<br/>OCT 04, 11, 18, 25<br/>NOV 01, 08, 15, 22, 29<br/>DIC 06<br/><br/><b>14 SESIONES</b>' AS "Periodo"
            FROM schedule sch JOIN groups g ON sch.group_id = g.id JOIN modules m ON sch.subject_id = m.id
            JOIN teachers t ON sch.teacher_id = t.id WHERE m.program_id = ? AND sch.school_cycle_id = ?
            GROUP BY g.id, m.id ORDER BY g.name, m.order_num;
        """
        data = db.execute(query, (pid, school_cycle_id)).fetchall()
        if not data: return None, None, f'No hay asignaciones para la maestría "{program["name"]}" en el ciclo seleccionado.'
        df_maestria = pd.DataFrame(data, columns=['Especializacion', 'Modulo', 'Asesor', 'Horario', 'Dia', 'Periodo'])
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=0.4*inch, leftMargin=0.4*inch, topMargin=0.2*inch, bottomMargin=0.2*inch)
        story = []
        story.append(self._build_page_header(doc.width))
        story.append(Spacer(1, 0.2 * inch))
        coordinador_info = program['coord_name'] or "MARÍA MAGDALENA TORRES VILLA"
        info_table = self._build_maestria_header_table(program['name'], periodo_info, coordinador_info)
        story.append(info_table)
        story.append(Spacer(1, 0.2 * inch))
        schedule_table = self._build_maestria_schedule_table(df_maestria)
        story.append(schedule_table)
        doc.build(story)
        buffer.seek(0)
        filename = f"Horario_Maestria_Media_Superior_{program['name'].replace(' ', '_')}_{periodo_info.replace(' ', '_')}.pdf"
        return buffer, filename, None

class MaestriaSuperiorPDFGenerator:
    """Clase dedicada a generar el reporte para Maestría en Educación Superior (plantilla vacía para futura adaptación)."""
    def __init__(self, logo_der_path="UPN.png"):
        pass
    
    def prepare_and_generate_maestria_superior_pdf(self, db, pid, school_cycle_id):
        return None, None, "El generador para Maestría en Educación Superior aún no está implementado."
