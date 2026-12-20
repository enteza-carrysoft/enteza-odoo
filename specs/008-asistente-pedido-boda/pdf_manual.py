"""Genera el manual del asistente de boda (configuración y uso) en PDF.

Uso:  python pdf_manual.py nombres.txt salida.pdf
  nombres.txt: «codigo|nombre» de los artículos de la semilla (consulta a la base de pruebas).
Las tablas de configuración se leen de enteza_asistente_boda/data/semilla.py.
"""
import importlib.util
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

sys.stdout.reconfigure(encoding='utf-8')
RAIZ = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    'semilla', RAIZ / 'enteza_asistente_boda' / 'data' / 'semilla.py')
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

NOMBRES = {}
for fila in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines():
    if '|' in fila:
        codigo, nombre = fila.split('|', 1)
        NOMBRES[codigo.strip()] = nombre.strip()

FUENTES = 'C:/Windows/Fonts/'
pdfmetrics.registerFont(TTFont('Arial', FUENTES + 'arial.ttf'))
pdfmetrics.registerFont(TTFont('Arial-B', FUENTES + 'arialbd.ttf'))
pdfmetrics.registerFont(TTFont('Arial-I', FUENTES + 'ariali.ttf'))
pdfmetrics.registerFont(TTFont('Arial-BI', FUENTES + 'arialbi.ttf'))
pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='Arial-B', italic='Arial-I',
                              boldItalic='Arial-BI')

AZUL = colors.HexColor('#1F3A5F')
GRIS = colors.HexColor('#F2F4F7')
LINEA = colors.HexColor('#C9D1DB')
AVISO = colors.HexColor('#FFF4E0')
NOTA = colors.HexColor('#E8F1FB')

st = {
    'p': ParagraphStyle('p', fontName='Arial', fontSize=9.5, leading=13.5, spaceAfter=5),
    'b': ParagraphStyle('b', fontName='Arial', fontSize=9.5, leading=13.5, leftIndent=14,
                        bulletIndent=4, spaceAfter=2),
    'b2': ParagraphStyle('b2', fontName='Arial', fontSize=9.5, leading=13.5, leftIndent=28,
                         bulletIndent=18, spaceAfter=2),
    'h1': ParagraphStyle('h1', fontName='Arial-B', fontSize=17, leading=21, textColor=AZUL,
                         spaceBefore=4, spaceAfter=10),
    'h2': ParagraphStyle('h2', fontName='Arial-B', fontSize=12.5, leading=16, textColor=AZUL,
                         spaceBefore=12, spaceAfter=5),
    'h3': ParagraphStyle('h3', fontName='Arial-B', fontSize=10.5, leading=14, spaceBefore=8,
                         spaceAfter=3),
    'parte': ParagraphStyle('parte', fontName='Arial-B', fontSize=24, leading=30,
                            textColor=AZUL, alignment=TA_CENTER, spaceBefore=200),
    'cel': ParagraphStyle('cel', fontName='Arial', fontSize=8, leading=10),
    'celb': ParagraphStyle('celb', fontName='Arial-B', fontSize=8, leading=10,
                           textColor=colors.white),
    'tit': ParagraphStyle('tit', fontName='Arial-B', fontSize=28, leading=34, textColor=AZUL,
                          alignment=TA_CENTER),
    'sub': ParagraphStyle('sub', fontName='Arial', fontSize=13, leading=18, alignment=TA_CENTER),
    'caja': ParagraphStyle('caja', fontName='Arial', fontSize=9, leading=12.5),
    'toc1': ParagraphStyle('toc1', fontName='Arial-B', fontSize=10, leading=15, leftIndent=0),
    'toc2': ParagraphStyle('toc2', fontName='Arial', fontSize=9, leading=13, leftIndent=16),
}

historia = []


class Doc(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ('h1', 'h2'):
            nivel = 0 if flowable.style.name == 'h1' else 1
            texto = flowable.getPlainText()
            clave = 'h%s' % id(flowable)
            self.canv.bookmarkPage(clave)
            self.canv.addOutlineEntry(texto, clave, level=nivel)
            self.notify('TOCEntry', (nivel, texto, self.page, clave))


def pie(canvas, doc):
    canvas.saveState()
    canvas.setFont('Arial', 7.5)
    canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.2 * cm, 'Asistente de boda · Guía de configuración y manual de uso')
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, 'Página %d' % doc.page)
    canvas.restoreState()


def P(texto):
    historia.append(Paragraph(texto, st['p']))


def H1(texto):
    historia.append(PageBreak())
    historia.append(Paragraph(texto, st['h1']))


def H2(texto):
    historia.append(Paragraph(texto, st['h2']))


def H3(texto):
    historia.append(Paragraph(texto, st['h3']))


def B(*textos, nivel=1):
    for texto in textos:
        historia.append(Paragraph(texto, st['b' if nivel == 1 else 'b2'], bulletText='•'))


def N(*textos, nivel=1):
    for i, texto in enumerate(textos, start=1):
        historia.append(Paragraph(texto, st['b'], bulletText='%d.' % i))


def CAJA(texto, fondo=NOTA, titulo=None):
    contenido = [Paragraph('<b>%s</b>' % titulo, st['caja'])] if titulo else []
    contenido.append(Paragraph(texto, st['caja']))
    t = Table([[contenido]], colWidths=[17 * cm])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), fondo),
                           ('BOX', (0, 0), (-1, -1), 0.5, LINEA),
                           ('LEFTPADDING', (0, 0), (-1, -1), 8),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                           ('TOPPADDING', (0, 0), (-1, -1), 6),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    historia.append(Spacer(1, 3))
    historia.append(t)
    historia.append(Spacer(1, 6))


def TABLA(cabecera, filas, anchos, repetir=True, junto=None):
    datos = [[Paragraph(c, st['celb']) for c in cabecera]]
    for fila in filas:
        datos.append([c if not isinstance(c, str) else Paragraph(c, st['cel']) for c in fila])
    t = Table(datos, colWidths=[a * cm for a in anchos], repeatRows=1 if repetir else 0)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), AZUL),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, GRIS]),
        ('GRID', (0, 0), (-1, -1), 0.4, LINEA),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 4), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    if junto:
        historia.append(KeepTogether([junto, t, Spacer(1, 8)]))
        return
    historia.append(t)
    historia.append(Spacer(1, 8))


def art(codigo):
    if not codigo:
        return '—'
    return '[%s] %s' % (codigo, escape(NOMBRES.get(codigo, '(no encontrado)')))


def num(valor):
    texto = ('%.3f' % valor).rstrip('0').rstrip('.')
    return texto.replace('.', ',')


PIEZAS = {
    'presentacion': 'Plato de presentación', 'llano': 'Plato llano', 'hondo': 'Plato hondo',
    'postre': 'Plato de postre', 'pan': 'Plato de pan', 'plato_cafe': 'Plato de café',
    'taza_cafe': 'Taza de café', 'taza_te': 'Taza de té', 'tenedor_mesa': 'Tenedor de mesa',
    'cuchillo_mesa': 'Cuchillo de mesa', 'cuchara_mesa': 'Cuchara de mesa',
    'tenedor_pescado': 'Tenedor de pescado', 'pala_pescado': 'Pala de pescado',
    'tenedor_postre': 'Tenedor de postre', 'cuchara_postre': 'Cuchara de postre',
    'cuchillo_postre': 'Cuchillo de postre', 'cuchara_moka': 'Cuchara de moka',
    'copa_agua': 'Copa de agua', 'copa_tinto': 'Copa de vino tinto',
    'copa_blanco': 'Copa de vino blanco', 'copa_cava': 'Copa de cava'}
MOMENTOS = {'coctel': 'Cóctel', 'banquete': 'Banquete', 'barra': 'Barra libre', 'cafe': 'Café',
            'sala': 'Servicio de sala'}
CONDICIONES = {
    'siempre': 'Siempre', 'cuchara': 'Con entrante de cuchara', 'pescado': 'Con pescado',
    'postre': 'Con postre emplatado', 'pan': 'Con pan', 'te': 'Con té',
    'copa_agua': 'Copa de agua marcada', 'copa_tinto': 'Copa de vino tinto marcada',
    'copa_blanco': 'Copa de vino blanco marcada', 'copa_cava': 'Copa de cava marcada',
    'ceniceros': 'Con ceniceros', 'veladores': 'Con veladores'}
BASES = {'plaza': 'Por plaza', 'plato': 'Por plato principal', 'cada_n': '1 por cada N plazas',
         'camarero': 'Por camarero', 'fija': 'Fija'}
USOS = {'banquete': 'Banquete', 'coctel': 'Cóctel (mesa alta)', 'velador': 'Velador'}
TIPOS = {'vajilla': 'Vajilla', 'cuberteria': 'Cubertería', 'cristaleria': 'Cristalería'}


# =============================================================================== portada
historia += [Spacer(1, 150), Paragraph('Asistente de boda', st['tit']), Spacer(1, 14),
             Paragraph('Guía de configuración y manual de uso', st['sub']), Spacer(1, 8),
             Paragraph('Pedidos de alquiler de Vimaple y Stileum en Odoo 19', st['sub']),
             Spacer(1, 120)]
portada = [
    ['Módulo', 'enteza_asistente_boda, versión 19.0.1.3.0'],
    ['Fecha del documento', '20 de diciembre de 2026'],
    ['Estado', 'Instalado solo en la copia de pruebas. Producción todavía no lo tiene.'],
    ['Destinatarios', 'Responsable de ventas (configuración) y comerciales (uso diario)'],
]
t = Table([[Paragraph('<b>%s</b>' % a, st['cel']), Paragraph(b, st['cel'])] for a, b in portada],
          colWidths=[4.5 * cm, 11 * cm])
t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.4, LINEA),
                       ('BACKGROUND', (0, 0), (0, -1), GRIS),
                       ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
historia.append(t)

historia.append(PageBreak())
historia.append(Paragraph('Índice', ParagraphStyle('ind', parent=st['h1'])))
toc = TableOfContents()
toc.levelStyles = [st['toc1'], st['toc2']]
historia.append(toc)

# =============================================================================== 1
H1('1. Qué es el asistente de boda')
P('El asistente de boda es una ventana de preguntas encadenadas que se abre desde un '
  'presupuesto de alquiler. El comercial contesta, pantalla a pantalla, cómo es la boda: '
  'plazas, momentos, mesas, sillas, mantelería, menú, vajilla, barra, café y servicio de sala. '
  'Con esas respuestas el asistente propone todo el material, con las cantidades calculadas y '
  'la disponibilidad para las fechas del alquiler. El comercial revisa la propuesta, la corrige '
  'si hace falta y la añade al pedido de una vez.')
H2('1.1 Lo que hace')
B('Propone el material de cada momento de la boda con reglas que define el responsable de ventas.',
  'Calcula las cantidades por plaza, por plato, por mesa o por camarero, suma el margen de '
  'reposición y redondea al envase completo.',
  'Consulta la disponibilidad de cada artículo para las fechas y el almacén del pedido, y '
  'muestra en rojo lo que falta y lo que podría prestar la otra sociedad.',
  'Añade las líneas al pedido ordenadas en una sección por momento, y deja en el pedido un '
  'mensaje con todas las respuestas.',
  'Admite dos formas de cobrar: por artículo (cada línea con su precio) o por plaza (el '
  'material a coste cero y una sola línea con el precio por plaza).',
  'Puede partir de una boda anterior del mismo cliente y escalarla a las plazas nuevas.')
H2('1.2 Lo que no hace')
B('No confirma el pedido: lo deja en presupuesto.',
  'No cambia artículos, clientes ni precios de tarifa. Solo escribe en el pedido en el que se usa.',
  'No borra ni duplica líneas puestas a mano por el comercial. Si un artículo ya estaba, '
  'pregunta qué hacer con él.',
  'No se usa en pedidos confirmados ni en pedidos de ampliación.')
H2('1.3 Conceptos que se repiten en el manual')
TABLA(['Concepto', 'Significado'], [
    ['Plazas', 'Número de invitados de la boda. Es la base de casi todos los cálculos. Se guarda '
     'también en el campo «plazas» del pedido.'],
    ['Momento', 'Cada parte de la boda: <b>cóctel</b>, <b>banquete</b>, <b>barra libre</b>, '
     '<b>café</b> y <b>servicio de sala</b>. Cada momento es una sección del pedido.'],
    ['Formato de mesa', 'Una mesa del catálogo preparada para el asistente: cuántos comensales '
     'caben, qué medidas de mantel le valen, qué muletones lleva y qué piezas la acompañan.'],
    ['Colección', 'Una familia de vajilla, cubertería o cristalería. Dice qué artículo hace de '
     'cada pieza (plato llano, tenedor de pescado, copa de cava…).'],
    ['Regla', 'Una instrucción del tipo «en el banquete, si hay pescado, pon una pala de pescado '
     'de la cubertería elegida por cada plaza».'],
    ['Margen de reposición', 'Porcentaje extra (0, 5, 10 o 15 %) para cubrir roturas y cambios '
     'durante el servicio. Solo se aplica donde la configuración lo indica.'],
    ['Envase', 'Unidad de embalaje del artículo (por ejemplo, cajas de 25 platos). Las '
     'cantidades se redondean hacia arriba al envase completo.'],
    ['Cobro por plaza', 'El material va al 100 % de descuento y una línea del artículo '
     '[3542] PRECIO POR PLAZA lleva cantidad = plazas y el precio acordado.'],
    ['Disponible / Prestable / Falta', 'Lo que hay libre en el almacén para esas fechas, lo que '
     'podría prestar la otra sociedad y lo que no se puede cubrir.'],
], [4, 13])

H2('1.4 Quién puede hacer qué')
TABLA(['Acción', 'Comercial', 'Responsable de ventas'], [
    ['Usar el asistente en sus pedidos', 'Sí', 'Sí'],
    ['Usar el asistente en pedidos de otros comerciales', 'Solo si tiene permiso para ver todos '
     'los pedidos', 'Sí'],
    ['Ver la configuración (formatos, sillas, colecciones, reglas, ajustes)', 'Solo la lee el '
     'asistente; no ve el menú', 'Sí'],
    ['Cambiar la configuración', 'No', 'Sí'],
    ['Ver y cambiar el precio por plaza acordado en la ficha del cliente', 'No (el asistente sí '
     'se lo propone)', 'Sí'],
    ['Ver la lista de bodas anteriores del cliente, aunque las llevara otro comercial', 'Sí '
     '(nombre, fecha y plazas)', 'Sí'],
    ['Abrir esos pedidos anteriores de otros comerciales', 'No', 'Sí'],
], [8, 4.5, 4.5])
P('Cada usuario solo ve y usa la configuración común y la de las compañías a las que tiene '
  'acceso. Los asistentes de un pedido los ve quien puede ver ese pedido.')

# =============================================================================== parte I
historia.append(PageBreak())
historia.append(Paragraph('Parte I<br/>Guía de configuración', st['parte']))
historia.append(Spacer(1, 12))
historia.append(Paragraph('Para el responsable de ventas', st['sub']))

H1('2. Dónde se configura')
P('Menú <b>Alquiler → Configuración → Asistente de boda</b>. Solo aparece para el grupo '
  '«Ventas: Administrador» (responsable de ventas). Tiene cinco apartados:')
TABLA(['Apartado', 'Para qué sirve', 'Capítulo'], [
    ['Formatos de mesa', 'Las mesas que se pueden elegir y todo lo que lleva cada una '
     '(manteles, muletones, piezas por mesa).', '4'],
    ['Sillas y cojines', 'Las sillas que se pueden elegir y sus cojines compatibles, por orden.',
     '5'],
    ['Colecciones', 'Vajillas, cuberterías y cristalerías, pieza a pieza.', '6'],
    ['Reglas', 'Todo el material que se calcula por proporciones: vajilla, cubertería, '
     'cristalería, barra, café, sala, ceniceros…', '7'],
    ['Ajustes', 'Valores generales de cada compañía: servilletas, precio por plaza, margen, '
     'duración de la barra, plazas por camarero y colores.', '3'],
], [3.5, 11.5, 2])
H2('2.1 Configuración común y por compañía')
P('Formatos, sillas, colecciones y reglas tienen un campo <b>Compañía</b>:')
B('<b>Vacío</b>: el registro vale para Vimaple y para Stileum. Es lo normal, porque el catálogo '
  'de artículos es común.',
  '<b>Con una compañía</b>: el registro solo se usa en los pedidos de esa compañía. Sirve, por '
  'ejemplo, para una regla que solo aplica Stileum.')
P('Los <b>Ajustes</b> son siempre por compañía: hay exactamente un registro para Vimaple y otro '
  'para Stileum. Una compañía sin ajustes no puede usar el asistente (el botón no aparece).')
H2('2.2 Artículos que se pueden usar')
P('En todos los apartados solo se pueden elegir artículos que cumplan a la vez:')
B('activos (no archivados);', 'marcados como «se puede alquilar»;', 'de tipo físico (bienes);',
  'con unidad de medida «Unidades»;',
  'sin compañía o de la compañía del pedido.')
CAJA('Si un artículo usado en la configuración se archiva, el asistente no lo propone y lo '
     'menciona en las notas del resumen («no es material de alquiler activo en Unidades: se '
     'omite»). No hace falta borrar la regla de inmediato, pero conviene sustituir el artículo.',
     titulo='Artículos archivados')
H2('2.3 Archivar en lugar de borrar')
P('Todos los registros de configuración tienen la casilla <b>Activo</b>. Para dejar de usar un '
  'formato, una silla, una colección o una regla, lo recomendable es archivarlo: deja de '
  'proponerse y se puede recuperar. El campo <b>Secuencia</b> (el asa de arrastre de las listas) '
  'decide el orden en que aparecen las opciones.')

# =============================================================================== 3 ajustes
H1('3. Ajustes de cada compañía')
P('Alquiler → Configuración → Asistente de boda → <b>Ajustes</b>. Un registro por compañía.')
a = S.AJUSTES
TABLA(['Campo', 'Qué hace', 'Valor inicial'], [
    ['Compañía', 'A qué compañía pertenecen estos ajustes. Única: no puede haber dos.',
     'Vimaple y Stileum'],
    ['Servilleta por defecto', 'Servilleta del banquete que se propone cuando el mantel elegido '
     'no tiene servilleta a juego (capítulo 8).', art(a['servilleta_defecto'])],
    ['Servilleta de cóctel', 'Servilleta pequeña de aperitivo que se añade al cóctel.',
     art(a['servilleta_coctel'])],
    ['Servilletas de cóctel por plaza', 'Cuántas servilletas de aperitivo por invitado.',
     num(a['servilleta_coctel_factor'])],
    ['Artículo de precio por plaza', 'Servicio que lleva el precio en el cobro por plaza.',
     art(a['producto_plaza'])],
    ['Margen por defecto', 'Margen de reposición que aparece marcado en la última pregunta.',
     '%s %%' % a['margen_defecto']],
    ['Factor de barra corta', 'Multiplica las reglas de barra marcadas «según la duración» '
     'cuando la barra es corta.', num(a['duracion_corta'])],
    ['Factor de barra larga', 'Igual, cuando la barra es larga. Con barra normal el factor es 1.',
     num(a['duracion_larga'])],
    ['Plazas por camarero', 'Se usa para proponer el número de camareros: plazas ÷ este valor, '
     'redondeado hacia arriba.', str(a['plazas_por_camarero'])],
    ['Colores', 'Palabras de color separadas por comas. Sirven para distinguir el color de la '
     'colección en los nombres de manteles y servilletas (capítulo 8).',
     '%d colores (BEIGE, BLANCO, GRIS, MARFIL…)' % len(a['colores'].split(','))],
], [4, 8.5, 4.5])
CAJA('Factores, servilletas por plaza y plazas por camarero tienen que ser mayores que cero; '
     'Odoo no deja guardar un cero.', titulo='Validación')

# =============================================================================== 4 formatos
H1('4. Formatos de mesa')
P('Alquiler → Configuración → Asistente de boda → <b>Formatos de mesa</b>. Un formato es una '
  'mesa del catálogo tal como la usa el asistente. De él salen las mesas, los manteles, los '
  'muletones y las piezas que acompañan a cada mesa.')
H2('4.1 Campos')
TABLA(['Campo', 'Qué hace'], [
    ['Nombre', 'Lo que ve el comercial en la lista (por ejemplo, «Redonda 180Ø»).'],
    ['Mesa', 'El artículo de la mesa que se añade al pedido.'],
    ['Uso', '<b>Banquete</b>: aparece en las filas de mesas del banquete. <b>Cóctel</b>: aparece '
     'como mesa alta del cóctel. <b>Velador</b>: se usa cuando se marcan veladores en el cóctel '
     '(se toma el primer formato de uso velador).'],
    ['Comensales', 'En banquete, personas por mesa: mesas = plazas de la fila ÷ comensales, '
     'redondeado hacia arriba. En cóctel y velador significa «1 mesa por cada N plazas».'],
    ['Sin mantel', 'Mesa que se sirve sin mantel (tableros vintage, mesa de bambú). Se salta la '
     'elección de mantel y muletón.'],
    ['Medidas de mantel', 'Lista de medidas que le valen a la mesa, cada una con «manteles por '
     'mesa». El asistente solo ofrece manteles cuyo nombre lleve una de estas medidas.'],
    ['Muletones', 'Muletones compatibles por orden de preferencia: el primero es el que se '
     'propone. Se pone un muletón por mesa.'],
    ['Piezas por mesa', 'Artículos que acompañan a cada mesa, con la cantidad por mesa (por '
     'ejemplo, 4 patas por tablero vintage).'],
    ['Compañía / Activo / Secuencia', 'Ver capítulo 2.'],
], [4, 13])
H2('4.2 Cómo se escriben las medidas')
P('La medida se escribe <b>normalizada</b>, igual que la calcula el asistente a partir del '
  'nombre del mantel:')
TABLA(['En el nombre del mantel', 'Medida normalizada', 'Ejemplo'], [
    ['Largo X ancho, en cm o en metros', '360X360', '«MANTEL … 3,60X3,60» → 360X360'],
    ['Diámetro con Ø', '180Ø', '«MANTEL PARIS 180Ø» → 180Ø'],
    ['Medida «nn-120» (fundas de mesa alta)', '80-120', '«… 80-120» → 80-120'],
], [6, 4, 7])
P('Los decimales se entienden como metros (3,60 = 360 cm). Las letras van en mayúsculas y sin '
  'espacios: <b>360X360</b>, no «360 x 360».')
H2('4.3 Manteles por mesa')
P('Con una medida que cubre la mesa entera el factor es 1. Si una mesa necesita varios manteles '
  'de esa medida, se pone el número (por ejemplo, 1,5 para la imperial con mantel de 360X360). '
  'Manteles = mesas × factor, redondeado al envase.')
H2('4.4 Formatos de la configuración inicial')
filas = []
for f in S.FORMATOS_MESA:
    medidas = ', '.join('%s (×%s)' % (m, num(x)) for m, x in f['medidas']) or '—'
    muletones = '<br/>'.join('%d. %s' % (i, art(c)) for i, c in enumerate(f['muletones'], 1)) \
        or '—'
    extras = '<br/>'.join('%s × %s' % (num(n), art(c)) for c, n in f['extras']) or '—'
    filas.append(['<b>%s</b><br/>%s' % (escape(f['name']), art(f['producto'])), USOS[f['uso']],
                  str(f['comensales']), 'Sí' if f['sin_mantel'] else 'No', medidas, muletones,
                  extras])
TABLA(['Formato y mesa', 'Uso', 'Com.', 'Sin mantel', 'Medidas (manteles por mesa)',
       'Muletones', 'Piezas por mesa'], filas, [3.6, 1.8, 1, 1.2, 3.2, 3.4, 2.8])

# =============================================================================== 5 sillas
H1('5. Sillas y cojines')
P('Alquiler → Configuración → Asistente de boda → <b>Sillas y cojines</b>. Cada registro es '
  'una silla del catálogo con la lista de cojines que le van, por orden de preferencia.')
B('El comercial elige la silla en la pantalla «Silla» del banquete.',
  'Si la silla tiene cojines, aparece la pantalla «Cojín» con el primero de la lista ya elegido. '
  'Se puede cambiar por otro de la lista o marcar «Sin cojín».',
  'Si la silla no tiene cojines, la pantalla «Cojín» no aparece.',
  'Se pone una silla y un cojín por plaza.',
  'Para cambiar el cojín propuesto, se arrastra el preferido al primer lugar de la lista.')
filas = [[art(silla), '<br/>'.join('%d. %s' % (i, art(c)) for i, c in enumerate(cojines, 1))
          or '<i>Sin cojín</i>'] for silla, cojines in S.SILLAS]
TABLA(['Silla', 'Cojines (por orden de preferencia)'], filas, [7, 10])

# =============================================================================== 6 colecciones
H1('6. Colecciones')
P('Alquiler → Configuración → Asistente de boda → <b>Colecciones</b>. Una colección agrupa las '
  'piezas de una misma familia. Tiene un <b>Nombre</b>, un <b>Tipo</b> (vajilla, cubertería o '
  'cristalería) y una lista de <b>Piezas</b>: para cada pieza, el artículo que la hace.')
B('Cada pieza solo puede estar una vez en la colección.',
  'Solo se admiten piezas de su tipo: una vajilla no puede tener un tenedor.',
  'No hace falta que una colección tenga todas las piezas. Si una regla pide una pieza que la '
  'colección elegida no tiene, se usa el artículo de reserva de la regla o, si no lo hay, la '
  'línea se omite y se avisa en el resumen.')
H2('6.1 Piezas posibles por tipo')
TABLA(['Tipo', 'Piezas'], [
    ['Vajilla', 'Plato de presentación, plato llano, plato hondo, plato de postre, plato de pan, '
     'plato de café, taza de café, taza de té'],
    ['Cubertería', 'Tenedor de mesa, cuchillo de mesa, cuchara de mesa, tenedor de pescado, pala '
     'de pescado, tenedor de postre, cuchara de postre, cuchillo de postre, cuchara de moka'],
    ['Cristalería', 'Copa de agua, copa de vino tinto, copa de vino blanco, copa de cava'],
], [3, 14])
H2('6.2 Colecciones de la configuración inicial')
for c in S.COLECCIONES:
    filas = [[PIEZAS[p], art(cod)] for p, cod in c['piezas'].items()]
    TABLA(['Pieza', 'Artículo'], filas, [5, 12], junto=Paragraph(
        '%s · %s' % (escape(c['name']), TIPOS[c['tipo']]), st['h3']))
CAJA('La vajilla «Liso» no tiene plato llano ni de presentación en el catálogo. Si se elige, '
     'esas dos líneas no se proponen y el resumen pide añadirlas a mano.', fondo=AVISO,
     titulo='Ojo')

# =============================================================================== 7 reglas
H1('7. Reglas')
P('Alquiler → Configuración → Asistente de boda → <b>Reglas</b>. Las reglas calculan todo el '
  'material que no sale de mesas, sillas y mantelería. Una regla se lee así: <i>en el momento '
  '<b>M</b>, si se cumple <b>C</b>, pon el artículo <b>A</b> en la cantidad <b>base × factor</b>'
  '</i>.')
H2('7.1 Campos')
TABLA(['Campo', 'Qué hace'], [
    ['Momento', 'Cóctel, banquete, barra libre, café o servicio de sala. La regla solo se aplica '
     'si ese momento está marcado en la boda.'],
    ['Condición', 'Cuándo se aplica (tabla 7.2). «Siempre» se aplica en cuanto el momento está '
     'marcado.'],
    ['Destino', '<b>Artículo fijo</b>: siempre el mismo artículo (campo Artículo). <b>Pieza de la '
     'colección elegida</b>: el artículo depende de la colección que elija el comercial (campo '
     'Pieza).'],
    ['Artículo', 'Obligatorio con destino «artículo fijo».'],
    ['Pieza', 'Obligatoria con destino «pieza». Su tipo decide qué colección se mira (vajilla, '
     'cubertería o cristalería).'],
    ['Base y Factor', 'Cómo se calcula la cantidad (tabla 7.3). El factor tiene que ser mayor '
     'que cero; admite tres decimales.'],
    ['Aplica margen', 'Suma el margen de reposición elegido en la boda.'],
    ['Según la duración', 'Multiplica por el factor de duración de la barra (corta, normal = 1, '
     'larga).'],
    ['Artículo de reserva', 'Solo con destino «pieza»: se usa si la colección elegida no tiene '
     'esa pieza. Vacío: la línea se omite y se anota en el resumen.'],
    ['Compañía / Activo / Secuencia', 'Ver capítulo 2.'],
], [4, 13])
H2('7.2 Condiciones')
TABLA(['Condición', 'Se cumple cuando el comercial…'], [
    ['Siempre', '— (se aplica siempre que el momento esté marcado)'],
    ['Con entrante de cuchara', 'marca «Entrante de cuchara» en Menú'],
    ['Con pescado', 'marca «Pescado» en Menú'],
    ['Con postre emplatado', 'marca «Postre emplatado» en Menú'],
    ['Con pan', 'marca «Pan» en Menú'],
    ['Copa de agua / tinto / blanco / cava', 'marca esa copa en Cristalería'],
    ['Con té', 'marca «Té» en Café'],
    ['Con ceniceros', 'marca «Ceniceros» en Cóctel'],
    ['Con veladores', 'marca «Veladores» en Cóctel'],
], [5, 12])
H2('7.3 Bases de cálculo')
TABLA(['Base', 'Cantidad', 'Ejemplo con 200 plazas'], [
    ['Por plaza', 'plazas × factor', 'factor 0,88 → 176'],
    ['Por plato principal', 'plazas × nº de platos principales × factor',
     '2 platos, factor 1 → 400'],
    ['1 por cada N plazas', 'plazas ÷ factor, redondeado hacia arriba', 'factor 21 → 10'],
    ['Por camarero', 'camareros × factor', '20 camareros, factor 1,07 → 21,4'],
    ['Fija', 'el factor tal cual', 'factor 3 → 3'],
], [4, 6.5, 6.5])
H2('7.4 Orden de los cálculos')
N('Cantidad base según la tabla 7.3.',
  'Si la regla es «según la duración», se multiplica por el factor de la barra.',
  'Si la regla «aplica margen», se multiplica por (1 + margen ÷ 100).',
  'Se suman las cantidades del mismo artículo en el mismo momento.',
  'Se redondea hacia arriba al envase del artículo (si no tiene envase, a la unidad).')
CAJA('Plato llano de la vajilla, base «por plato principal», factor 1, con margen. Boda de 200 '
     'plazas, 2 platos, margen 10 %: 200 × 2 × 1 = 400; × 1,10 = 440; después, redondeo al '
     'envase (si los platos van en cajas de 25, 450).',
     titulo='Ejemplo')
H2('7.5 Reglas de la configuración inicial')
for momento in ('coctel', 'banquete', 'barra', 'cafe', 'sala'):
    reglas = [r for r in S.REGLAS if r[0] == momento]
    if not reglas:
        continue
    filas = []
    for (_m, cond, destino, ref, base, factor, margen, durac, reserva) in reglas:
        que = art(ref) if destino == 'producto' else 'Pieza: <b>%s</b>' % PIEZAS[ref]
        filas.append([CONDICIONES[cond], que, '%s × %s' % (BASES[base], num(factor)),
                      'Sí' if margen else '—', 'Sí' if durac else '—', art(reserva)
                      if reserva else '—'])
    TABLA(['Condición', 'Artículo o pieza', 'Base × factor', 'Margen', 'Duración', 'Reserva'],
          filas, [3, 5, 2.8, 1.4, 1.8, 3], junto=Paragraph(MOMENTOS[momento], st['h3']))

H2('7.6 Recetas habituales')
H3('Añadir un artículo nuevo a la barra')
N('Reglas → Nuevo.', 'Momento «Barra libre», condición «Siempre», destino «Artículo fijo».',
  'Artículo: el vaso o copa nuevo. Base «Por plaza» y el factor (vasos por invitado).',
  'Marcar «Según la duración» si el consumo depende de lo que dure la barra.', 'Guardar.')
H3('Cambiar una proporción')
P('Abrir la regla y cambiar el factor. Afecta a las propuestas que se calculen a partir de '
  'ese momento; los pedidos ya hechos no cambian.')
H3('Retirar un artículo')
P('Archivar la regla (o cambiarle el artículo). Si solo se archiva el artículo en el catálogo, '
  'el asistente lo omite y lo avisa en las notas del resumen.')
H3('Una regla solo para una compañía')
P('Rellenar el campo Compañía de la regla. Si Vimaple y Stileum usan artículos distintos para '
  'lo mismo, se crean dos reglas, una con cada compañía.')

# =============================================================================== 8 catálogo
H1('8. Manteles y servilletas: lo que sale del catálogo')
P('Manteles y servilletas no se configuran uno a uno. El asistente los busca en el catálogo por '
  'su nombre, así que <b>los nombres de los artículos tienen que seguir un patrón</b>.')
H2('8.1 Manteles')
B('Es mantel todo artículo válido (capítulo 2.2) cuyo nombre empieza por «MANTEL ».',
  'De su nombre se saca la medida (capítulo 4.2). Para una mesa se ofrecen los manteles cuya '
  'medida está en las medidas de su formato.',
  'Se ordenan de más a menos alquilados en los últimos 12 meses en la compañía del pedido; a '
  'igualdad, por nombre.',
  'El comercial puede escribir un <b>color</b> en el filtro: solo se muestran los manteles que '
  'llevan esa palabra completa. «blanca» encuentra «BLANCO», pero «blanco» no encuentra '
  '«BLANCOS» ni «BLANQUECINO».')
H2('8.2 Servilletas')
B('Es servilleta del banquete todo artículo válido cuyo nombre empieza por «SERVILLETA » o '
  '«SERVILLETAS », salvo las de aperitivo (con 25X25 o APERITIVO en el nombre).',
  'Al elegir el mantel de la <b>primera fila de mesas</b>, el asistente propone la servilleta '
  '<b>a juego</b>: la que comparte con el mantel las palabras de colección (por ejemplo, '
  '«LINO NAVAL») y, si ambos tienen color, también el color.',
  'Si no hay ninguna a juego, propone la «Servilleta por defecto» de los ajustes.',
  'Las palabras de color se reconocen gracias a la lista «Colores» de los ajustes. Si sale un '
  'color nuevo en el catálogo, hay que añadirlo a esa lista para que la servilleta case bien.')
CAJA('Un mantel llamado «MANTEL LINO NAVAL BEIGE 3,60X3,60» tendría medida 360X360, colección {LINO, NAVAL}, '
     'color {BEIGE}. Servilleta propuesta: «SERVILLETA BEIGE 60X60 LINO NAVAL».',
     titulo='Ejemplo')

# =============================================================================== 9 precio plaza
H1('9. Precio por plaza acordado')
P('En la ficha de la empresa cliente, pestaña «Ventas y compras», el responsable de ventas ve '
  'el campo <b>Precio por plaza acordado</b>. Es distinto en cada compañía: el valor que se ve '
  'es el de la compañía activa en ese momento.')
P('Al abrir el asistente en un pedido, el precio por plaza se propone así:')
N('el precio acordado con la empresa cliente en la compañía del pedido, si es mayor que cero;',
  'si no, el último precio por plaza cobrado a ese cliente en esa compañía en un pedido '
  'confirmado;', 'si tampoco hay, cero.')
P('Si el precio propuesto es mayor que cero, el asistente se abre con el cobro <b>por plaza</b>; '
  'si es cero, <b>por artículo</b>. El comercial puede cambiar las dos cosas.')
P('El precio se busca siempre en la empresa principal del cliente: un contacto o dirección de '
  'la empresa usa el precio de la empresa.')

# =============================================================================== parte II
historia.append(PageBreak())
historia.append(Paragraph('Parte II<br/>Manual de uso', st['parte']))
historia.append(Spacer(1, 12))
historia.append(Paragraph('Para los comerciales', st['sub']))

H1('10. Abrir el asistente')
P('En un presupuesto de alquiler, botón <b>Asistente de boda</b> en la barra superior del '
  'pedido. El botón aparece solo si:')
B('el pedido es de alquiler;', 'está en presupuesto (borrador o enviado);',
  'no es un pedido de ampliación de otro;', 'su compañía tiene ajustes del asistente.')
P('Antes de abrirlo conviene que el pedido tenga el <b>cliente</b>, la <b>fecha del evento</b>, '
  'las fechas del alquiler y el almacén. El asistente las lee del pedido.')
P('Cada pedido tiene un solo asistente. Si ya se usó, el botón lo vuelve a abrir con las '
  'respuestas anteriores (capítulo 15).')
H2('10.1 Cómo se navega')
B('Una pregunta por pantalla. En la parte superior se ve en qué paso se está.',
  '<b>Siguiente</b> comprueba la pantalla y pasa a la siguiente que toque.',
  '<b>Atrás</b> vuelve a la anterior sin borrar nada.',
  '<b>Cerrar</b> sale sin añadir nada. Las respuestas ya pasadas con «Siguiente» se conservan.',
  'Las pantallas que no tocan se saltan solas: sin cóctel no se pregunta por el cóctel; sin '
  'banquete no se pregunta por mesas, sillas, mantelería, menú ni colecciones.')

H1('11. Pantallas del asistente')
pantallas = [
    ('P1 · Plazas', 'Siempre',
     ['<b>Plazas</b>: invitados de la boda. Se lee del campo plazas del pedido; si está vacío, de '
      'la cantidad de la línea de precio por plaza; si no, 0.',
      '<b>Fecha de la boda</b>, <b>Inicio</b> y <b>Fin del alquiler</b>: del pedido. Al cambiar '
      'la fecha de la boda, el inicio pasa al día anterior y el fin al siguiente, igual que en '
      'el pedido.',
      '<b>Almacén</b>: del pedido. Solo almacenes de la compañía del pedido.',
      '<b>Punto de partida</b>: «Boda nueva» o «Partir de una boda anterior» (capítulo 16). Con '
      'la segunda se elige la boda en una lista.'],
     'Plazas mayor que cero; las dos fechas; inicio anterior al fin; almacén de la compañía del '
     'pedido; boda anterior elegida si se parte de una.'),
    ('P2 · Cobro', 'Siempre',
     ['<b>Por artículo</b>: cada línea con su precio de tarifa.',
      '<b>Por plaza</b>: aparece el <b>Precio por plaza</b>, propuesto según el capítulo 9.',
      'Si el pedido ya tiene varias líneas de precio por plaza, sale un aviso en rojo: hay que '
      'dejar una sola antes de añadir.'],
     'Con cobro por plaza, precio mayor que cero.'),
    ('P3 · Momentos', 'Siempre (salvo al partir de una boda anterior)',
     ['Casillas: <b>Cóctel de bienvenida</b>, <b>Banquete</b>, <b>Barra libre</b>, <b>Café</b> y '
      '<b>Servicio de sala</b>. Todas vienen marcadas.'],
     'Al menos un momento.'),
    ('P4 · Cóctel', 'Con cóctel',
     ['<b>Mesa alta</b>: un formato de uso cóctel, o ninguna.',
      '<b>Mantel de la mesa alta</b>: manteles que valen para ese formato (capítulo 8).',
      '<b>Veladores</b> y su <b>mantel</b>.',
      '<b>Ceniceros</b> (marcado por defecto).'], '—'),
    ('P5.1 · Mesas', 'Con banquete',
     ['Una fila por cada tipo de mesa: <b>Formato</b>, <b>Comensales</b> por mesa (del formato, '
      'se puede cambiar), <b>Plazas</b> de la fila, <b>Mesas</b> (se calcula: plazas ÷ '
      'comensales, hacia arriba; se puede corregir) y <b>Presidencial</b>.',
      'La primera vez aparece una fila con el primer formato y todas las plazas.',
      'Con una sola fila, si se cambian las plazas en P1, la fila se ajusta sola.',
      'Las filas se pueden reordenar con el asa.'],
     'Al menos una fila; cada fila con formato y plazas; la suma de plazas de las filas igual a '
     'las plazas de la boda.'),
    ('P5.2 · Silla', 'Con banquete', ['Una silla de las configuradas (capítulo 5).'],
     'Silla elegida.'),
    ('P5.3 · Cojín', 'Con banquete y si la silla tiene cojines',
     ['<b>Cojín</b>: viene el primero compatible.',
      '<b>Sin cojín</b>: quita el cojín. Si se va atrás y adelante se respeta.',
      'Si se cambia de silla, se propone el primer cojín de la nueva.'], '—'),
    ('P5.4 · Mantelería', 'Con banquete y alguna mesa con mantel',
     ['<b>Color</b>: filtro opcional de los manteles.',
      'Por cada fila: <b>Mantel</b> (solo de las medidas del formato, ordenados por uso) y '
      '<b>Muletón</b> (el primero del formato, ya puesto). En mesas sin mantel no se puede '
      'elegir.',
      '<b>Servilleta</b>: la a juego con el mantel de la primera fila, o la de los ajustes.',
      'Si se cambia el formato de una fila, el mantel se quita si su medida ya no vale.'], '—'),
    ('P5.5 · Menú', 'Con banquete',
     ['<b>Platos principales</b>: 1, 2 o 3 (por defecto 2).',
      '<b>Entrante de cuchara</b>, <b>Pescado</b>, <b>Postre emplatado</b>, <b>Pan</b>.'], '—'),
    ('P5.6–P5.8 · Vajilla, Cubertería, Cristalería', 'Con banquete',
     ['Una colección de cada tipo.',
      'En cristalería, además: <b>Copa de agua</b> y <b>de vino tinto</b> (marcadas), <b>de vino '
      'blanco</b> y <b>de cava</b>.'], '—'),
    ('P6 · Barra libre', 'Con barra', ['<b>Duración</b>: corta, normal o larga.'], '—'),
    ('P7 · Café', 'Con café', ['<b>Té</b>: añade tazas y teteras.'], '—'),
    ('P8 · Servicio de sala', 'Con sala',
     ['<b>Camareros</b>: se propone plazas ÷ plazas por camarero (ajustes), hacia arriba. Se '
      'vuelve a proponer si se cambian las plazas.'], '—'),
    ('P9 · Margen', 'Siempre (salvo al partir de una boda anterior)',
     ['<b>Margen de reposición</b>: 0, 5, 10 o 15 %. Viene el de los ajustes.'], '—'),
]
for titulo, cuando, campos, valida in pantallas:
    H2(titulo)
    P('<b>Aparece:</b> %s.' % cuando)
    B(*campos)
    if valida != '—':
        P('<b>Al pulsar Siguiente se comprueba:</b> %s' % valida)

# =============================================================================== 12 resumen
H1('12. El resumen')
P('Al llegar al resumen el asistente calcula la propuesta y consulta la disponibilidad. Muestra '
  'una línea por artículo y momento.')
H2('12.1 Columnas')
TABLA(['Columna', 'Contenido'], [
    ['Momento', 'Sección en la que irá la línea.'],
    ['Artículo', 'Se puede cambiar por otro de la misma categoría.'],
    ['Cantidad', 'Se puede editar.'],
    ['Envases', 'Cantidad ÷ unidades del envase.'],
    ['Disponible', 'Lo libre en el almacén del pedido para las fechas del alquiler.'],
    ['Prestable', 'Lo que podría prestar la otra sociedad.'],
    ['Falta', 'Lo que no se cubre.'],
    ['Si ya está en el pedido', 'Solo si el artículo ya estaba en una línea puesta a mano: '
     '<b>Dejar la del pedido</b> (por defecto), <b>Sumar</b> o <b>Sustituir</b>.'],
    ['De dónde sale (oculta)', 'Qué lo propuso: mesas, regla, boda anterior…'],
    ['Sin control de stock (oculta)', 'Artículos que no llevan existencias.'],
], [4.5, 12.5])
H2('12.2 Colores')
B('<font color="#C62828"><b>Rojo</b></font>: falta material para esas fechas.',
  '<font color="#E08A00"><b>Naranja</b></font>: la cantidad no llena envases enteros (después de '
  'editarla a mano).',
  '<font color="#888888"><b>Gris</b></font>: artículo sin control de existencias.')
H2('12.3 Avisos de la parte superior')
TABLA(['Aviso', 'Cuándo sale y qué hacer'], [
    ['Línea de precio por plaza puesta a mano', 'Cobro por artículo con una línea [3542] en el '
     'pedido: se cobraría la plaza y además el material. El asistente no la borra; quitarla a '
     'mano si no corresponde.'],
    ['Líneas a mano con 100 % de descuento', 'Cobro por artículo con líneas manuales al 100 % '
     '(por ejemplo, de una pasada anterior por plaza). El asistente no las cambia; revisar su '
     'descuento.'],
    ['Líneas de la pasada anterior que han cambiado', 'Alguien cambió la cantidad, el precio o '
     'el descuento de una línea que puso el asistente. Al añadir se sustituirán por las nuevas.'],
    ['Notas (al pie)', 'Artículos omitidos (archivados o no válidos) y piezas que la colección '
     'no tiene. Hay que añadirlos a mano.'],
], [5, 12])
H2('12.4 Botones')
TABLA(['Botón', 'Qué hace'], [
    ['Añadir al pedido', 'Escribe la propuesta en el pedido (capítulo 13).'],
    ['Recalcular disponibilidad', 'Vuelve a consultar disponible, prestable y falta con las '
     'cantidades editadas.'],
    ['Rehacer la propuesta', 'Descarta las ediciones del resumen y recalcula desde las '
     'respuestas. Pide confirmación.'],
    ['Atrás', 'Vuelve a las preguntas. Al volver al resumen se recalcula y se pierden las '
     'ediciones.'],
], [4.5, 12.5])

# =============================================================================== 13 añadir
H1('13. Añadir al pedido')
P('«Añadir al pedido» hace todo en una sola operación: si algo falla, no se añade nada.')
N('Comprueba que el pedido sigue siendo un presupuesto de alquiler.',
  'Escribe en el pedido las <b>plazas</b> y, si se cambiaron en P1, la fecha de la boda, las '
  'fechas del alquiler y el almacén.',
  'Borra las líneas y secciones que puso el asistente en una pasada anterior.',
  'Aplica «sumar» o «sustituir» en las líneas puestas a mano (una sola vez por artículo, con la '
  'cantidad total de todos los momentos).',
  'Crea una <b>sección por momento</b> (Cóctel, Banquete, Barra libre, Café, Servicio de sala) '
  'al final del pedido, con sus líneas. Las líneas con cantidad 0 no se crean.',
  'Con cobro por plaza, pone el material al 100 % de descuento y crea (o actualiza) una única '
  'línea [3542] antes de la primera sección, con cantidad = plazas y el precio por plaza.',
  'Deja un mensaje en el historial del pedido: plazas, cobro, momentos, mesas, silla, cojín, '
  'colecciones, margen, líneas creadas, cambios de cabecera y notas.')
H2('13.1 El cobro por plaza en el pedido')
B('Las líneas de material quedan marcadas: conservan el 100 % de descuento aunque se pulse '
  '«Actualizar precios» o cambien las fechas.',
  'La línea de precio por plaza conserva su precio aunque cambie la cantidad o la tarifa.',
  'Si al terminar Odoo hubiera recalculado algún precio o descuento, el asistente lo deshace '
  'todo y muestra: «Odoo ha recalculado el cobro por plaza; avisa a sistemas».',
  'Al duplicar un pedido por plaza, la copia pierde esa protección: es un pedido normal.')
CAJA('Si la tarifa del pedido está en otra moneda que la compañía, el cobro por plaza no se '
     'permite: hay que usar el cobro por artículo.', fondo=AVISO, titulo='Moneda')

# =============================================================================== 14..
H1('14. Líneas que ya estaban en el pedido')
TABLA(['Opción', 'Resultado'], [
    ['Dejar la del pedido', 'La línea manual no se toca y el asistente no añade ese artículo.'],
    ['Sumar', 'A la línea manual se le suma la cantidad propuesta.'],
    ['Sustituir', 'La línea manual pasa a tener la cantidad propuesta.'],
], [4.5, 12.5])
P('Con cobro por plaza, una línea manual que se suma o sustituye pasa también al 100 % de '
  'descuento. Las que se dejan conservan su precio.')
CAJA('Pedido con 50 platos llanos puestos a mano; el asistente propone 440. Dejar → 50. '
     'Sumar → 490. Sustituir → 440.', titulo='Ejemplo')

H1('15. Volver a usar el asistente en el mismo pedido')
B('El botón reabre el mismo asistente con todas las respuestas anteriores.',
  'P1 se vuelve a leer siempre del pedido, por si se cambió algo en el pedido mientras tanto.',
  'Al añadir otra vez, lo que puso el asistente antes se <b>sustituye</b>: no se duplican '
  'líneas ni secciones. Las líneas manuales no se tocan, salvo las que se elija sumar o '
  'sustituir.',
  'Si se cambió a mano alguna línea del asistente, el resumen lo avisa antes de sustituirla.',
  'Al pasar de cobro por plaza a cobro por artículo, la línea de precio por plaza puesta por el '
  'asistente desaparece; las líneas manuales que quedaron al 100 % se avisan en rojo.')

H1('16. Partir de una boda anterior')
P('En P1, «Partir de una boda anterior» muestra los <b>10 últimos pedidos de alquiler '
  'confirmados</b> del mismo cliente en la misma compañía con plazas conocidas, como «referencia '
  '· fecha · plazas». Aparecen también los que llevó otro comercial, aunque no se puedan abrir.')
B('El asistente salta las preguntas de momentos, mesas, menú, etc., y va al cobro y al resumen.',
  'Copia el material de aquella boda multiplicado por plazas nuevas ÷ plazas de entonces, '
  '<b>sin margen</b>, y redondeado al envase.',
  'Cada línea va al momento de la sección en la que estaba (si la sección se llamaba como un '
  'momento); si no, a Banquete.',
  'Solo se copia material: servicios y notas no.')

H1('17. Cómo se calcula cada cosa')
TABLA(['Material', 'Cantidad'], [
    ['Mesas de banquete', 'Por fila: plazas de la fila ÷ comensales, hacia arriba.'],
    ['Manteles de banquete', 'Mesas de la fila × manteles por mesa de esa medida.'],
    ['Muletones', 'Uno por mesa de la fila.'],
    ['Piezas por mesa', 'Mesas × cantidad por mesa del formato.'],
    ['Sillas y cojines', 'Uno por plaza.'],
    ['Servilletas de banquete', 'Plazas + margen.'],
    ['Mesas altas y veladores', 'Plazas ÷ comensales del formato (1 por cada N), hacia arriba.'],
    ['Manteles de mesa alta y velador', 'Mesas × manteles por mesa.'],
    ['Servilletas de aperitivo', 'Plazas × servilletas de cóctel por plaza (ajustes).'],
    ['Todo lo demás', 'Reglas (capítulo 7).'],
], [5, 12])
P('Siempre al final: se suman las cantidades del mismo artículo en el mismo momento y se '
  'redondea hacia arriba al envase.')
H2('17.1 Ejemplo completo')
P('Boda de 200 plazas con banquete, cóctel y sala; 20 mesas redondas 180Ø de 10; mantel '
  '360X360; silla bambú; 2 platos; margen 10 %; 20 camareros.')
TABLA(['Línea', 'Cálculo', 'Antes de redondear'], [
    ['Mesas 180Ø', '200 ÷ 10', '20'],
    ['Manteles 360X360', '20 × 1', '20'],
    ['Muletones', '20 × 1', '20'],
    ['Sillas y cojines', '200', '200 de cada'],
    ['Servilletas', '200 × 1,10', '220'],
    ['Plato llano', '200 × 2 × 1 × 1,10', '440'],
    ['Plato de presentación', '200 × 1 × 1,10', '220'],
    ['Mesas altas', '200 ÷ 21, hacia arriba', '10'],
    ['Servilletas de aperitivo', '200 × 1', '200'],
    ['Taza de café', '200 × 0,88', '176'],
    ['Primer artículo de sala', '20 × 1,07', '21,4'],
], [5, 6, 6])
P('Después cada cantidad se redondea al envase de su artículo.')

H1('18. Mensajes que puede mostrar el asistente')
TABLA(['Mensaje', 'Por qué', 'Qué hacer'], [
    ['La compañía … no tiene ajustes del asistente de boda', 'Falta el registro de ajustes de '
     'esa compañía.', 'Pedir al responsable que lo cree.'],
    ['Indica cuántas plazas tiene la boda', 'Plazas en 0.', 'Rellenar plazas.'],
    ['Faltan las fechas del alquiler / El inicio tiene que ser anterior al fin',
     'Fechas vacías o al revés.', 'Corregirlas en P1.'],
    ['El almacén tiene que ser de …', 'Almacén de la otra compañía.', 'Elegir uno de la '
     'compañía del pedido.'],
    ['Elige la boda anterior de la que partir', 'Falta elegirla.', 'Elegirla o pasar a boda '
     'nueva.'],
    ['Con el cobro por plaza hace falta un precio por plaza', 'Precio en 0.', 'Poner el precio o '
     'cambiar a por artículo.'],
    ['Marca al menos un momento de la boda', 'Ningún momento.', 'Marcar alguno.'],
    ['Las filas suman X plazas y la boda tiene Y', 'Las filas de mesas no cuadran.',
     'Ajustar las plazas de las filas.'],
    ['Elige la silla', 'Falta la silla.', 'Elegirla.'],
    ['El pedido tiene N líneas de precio por plaza', 'Más de una línea [3542].', 'Dejar una y '
     'volver a añadir.'],
    ['La tarifa del pedido está en … y el precio por plaza en …', 'Moneda distinta.', 'Cobro '
     'por artículo.'],
    ['El pedido … ya no es un presupuesto de alquiler', 'Se confirmó mientras tanto.',
     'Usar un pedido de ampliación o añadir a mano.'],
    ['Odoo ha recalculado el cobro por plaza', 'Algo cambió precios al añadir. No se añade '
     'nada.', 'Avisar a sistemas.'],
    ['Falta el artículo de precio por plaza en los ajustes', 'Ajustes incompletos.', 'Pedir al '
     'responsable que lo ponga.'],
], [5.5, 5.5, 6])

H1('19. Preguntas frecuentes')
faq = [
    ('¿Puedo cambiar cosas en el pedido después de añadir?', 'Sí, como en cualquier pedido. Si '
     'luego vuelves a usar el asistente, te avisará de las líneas suyas que cambiaste antes de '
     'sustituirlas.'),
    ('¿Qué pasa si cierro el asistente a medias?', 'Se guardan las respuestas hasta la última '
     'pantalla en la que pulsaste «Siguiente». No se añade nada al pedido.'),
    ('¿Se queda guardado para siempre?', 'Mientras el pedido esté en presupuesto, sí. Un proceso '
     'diario borra los asistentes de más de 90 días cuyo pedido ya no está en presupuesto. Las '
     'líneas del pedido no se ven afectadas.'),
    ('¿Por qué no aparece un mantel?', 'Su nombre no empieza por «MANTEL », no tiene una medida '
     'de las del formato, no es de alquiler o está archivado, o el filtro de color lo excluye.'),
    ('¿Por qué no aparece el botón?', 'El pedido no es un presupuesto de alquiler, es una '
     'ampliación o su compañía no tiene ajustes.'),
    ('¿Dos personas a la vez?', 'Hay un asistente por pedido. Si dos personas lo usan a la vez, '
     'manda el último que pulsa.'),
]
for pregunta, respuesta in faq:
    H3(pregunta)
    P(respuesta)

# =============================================================================== anexos
H1('Anexo A. Valores pendientes de validar por logística')
P('La configuración inicial se calculó con los pedidos reales (medianas por invitado de los '
  'últimos meses). Estos valores son estimaciones y están pendientes de que logística los '
  'confirme:')
TABLA(['Dónde', 'Valor', 'Por qué está pendiente'], [
    ['Ajustes', 'Servilletas de cóctel por plaza = 1', 'Sin mediana en los pedidos'],
    ['Ajustes', 'Factor de barra corta 0,7 y larga 1,3', 'Estimados'],
    ['Redonda 180Ø', 'Medida 390X390', 'Deducida del nombre (Coria), sin pedidos'],
    ['Redonda 180Ø', 'Medida 180Ø', 'Deducida del nombre (Paris 180Ø)'],
    ['Redonda 200Ø', '12 comensales', 'Estimado'],
    ['Redonda 150Ø', '8 comensales', 'Estimado'],
    ['Redonda 120Ø', '6 comensales', 'Estimado'],
    ['Imperial 183X76', '6 comensales', 'Los pedidos dan 4,2 (solo 16 pedidos)'],
    ['Imperial 183X76', '1,5 manteles 360X360 por mesa', 'Mediana de los pedidos'],
    ['Tablero 200X120', '8 comensales', 'Estimado'],
    ['Tablero vintage 180X80', '8 comensales', 'Estimado'],
    ['Tablero vintage 180X120', '10 comensales', 'Estimado'],
    ['Mesa 0,80Ø (cóctel)', '1 por cada 21 plazas', 'Se usa la de la mesa alta'],
    ['Mesa 0,80Ø (cóctel)', 'Medida 250X250', 'Deducida del nombre, sin pedidos'],
    ['Mesa alta bambú', '1 por cada 21 plazas', 'Estimado'],
    ['Cristalería', 'Copa de agua = la de más capacidad; tinto = la siguiente',
     'Criterio por confirmar'],
], [4, 6.5, 6.5])

H1('Anexo B. Estado y lo que falta')
B('Versión 19.0.1.3.0, instalada solo en la <b>copia de pruebas</b>. 91 pruebas automáticas '
  'superadas. Producción no lo tiene todavía.',
  'Pendientes las <b>pruebas en pantalla</b> P-01 a P-06. La P-03 (que el precio por plaza '
  'sobreviva al cambiar las fechas del pedido) decide si se usa el cobro por plaza.',
  'Pendiente la <b>validación de logística</b> de los valores del anexo A.',
  'Pendientes los <b>perfiles de cliente</b>: elecciones por defecto (silla, cojín, colecciones, '
  'reglas…) por cliente y por tipo de cliente, con un menú «Perfiles de cliente» para los '
  'comerciales. Cuando estén, este manual se ampliará.',
  'El despliegue en producción se hará con confirmación aparte.')

doc = Doc(sys.argv[2], pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
          bottomMargin=2 * cm, title='Asistente de boda: guía de configuración y manual de uso',
          author='Enteza')
doc.multiBuild(historia, onFirstPage=lambda c, d: None, onLaterPages=pie)
print('OK', sys.argv[2])
