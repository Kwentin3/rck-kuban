from pathlib import Path
import argparse

import fitz
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, default=Path('KADO-RCK.pdf'))
parser.add_argument('--render-dir', type=Path)
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)

pdfmetrics.registerFont(TTFont('Noto', '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'))
pdfmetrics.registerFont(TTFont('NotoBold', '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'))
pdfmetrics.registerFontFamily('Noto', normal='Noto', bold='NotoBold')

W, H = A4
INK = '#20382F'
GREEN = '#2B654E'
MUTED = '#52665C'
PAPER = '#F7F6EF'
PALE = '#E7EEE4'
LIME = '#DCE9A8'
WHITE = '#FFFFFF'
SRC_RCK = 'https://rcckk.ru/media/novosti/shest-let-v-dvizhenii-kak-komanda-rtsk-menyaet-kulturu-proizvoditelnosti-na-kubani/'
SRC_YUGSNAB = 'https://rcckk.ru/luchshie-praktiki/yugsnab/'
SRC_JKH = 'https://rcckk.ru/media/novosti/obshchiy-ekonomicheskiy-effekt-ot-optimizatsii-raboty-predpriyatiy-zhkkh-kubani-prevysil-56-mln-rubl/'
SRC_SOCHI = 'https://rcckk.ru/luchshie-praktiki/sochi-park-otel-tipovye-resheniya-dlya-povysheniya-proizvoditelnosti-uborki-nomerov-za-schet-optimiz/'
MAIL = 'mailto:kwentin3@mail.ru'
TG = 'https://t.me/kado_agi'

c = canvas.Canvas(str(args.output), pagesize=A4)
c.setTitle('КАДО для РЦК Краснодарского края — работающие улучшения')
c.setAuthor('КАДО')
c.setSubject('Предложение к обсуждению')


def box(x, y, width, height, color):
    assert 0 <= x and x + width <= W and 0 <= y and y + height <= H
    c.setFillColor(HexColor(color))
    c.rect(x, H-y-height, width, height, stroke=0, fill=1)


def para(value, x, y, width, size=12, color=INK, bold=False, leading=None, bottom=775):
    assert x >= 0 and x + width <= W-20, (x, width)
    style = ParagraphStyle(
        'p', fontName='NotoBold' if bold else 'Noto', fontSize=size,
        leading=leading or size*1.35, textColor=HexColor(color),
    )
    paragraph = Paragraph(value, style)
    _, height = paragraph.wrap(width, H)
    assert y+height <= bottom, (value[:65], y, height, bottom)
    paragraph.drawOn(c, x, H-y-height)
    return y+height


def rule(y, x1=39, x2=None, color='#CBD6CB'):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(.7)
    c.line(x1, H-y, x2 or W-39, H-y)


def link(label, url, x, y, max_width, size=9.3, color=GREEN, bottom=775):
    end = para(label, x, y, max_width, size, color, bottom=bottom)
    actual = pdfmetrics.stringWidth(label, 'Noto', size)
    assert actual <= max_width, (label, actual, max_width)
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(.6)
    c.line(x, H-end+1, x+actual, H-end+1)
    c.linkURL(url, (x, H-end-2, x+actual, H-y+2), relative=0, thickness=0)
    return end


def frame(page):
    box(0, 0, W, H, PAPER)
    para('КАДО', 39, 25, 104, 13, INK, True, bottom=60)
    para('Для РЦК Краснодарского края', 181, 27, 210, 9.5, INK, bottom=60)
    para('Предложение к обсуждению', 410, 27, 146, 9, MUTED, bottom=60)
    rule(58)
    rule(778)
    para('9 декабря 2026', 39, 790, 95, 8, MUTED, bottom=832)
    para('Роман Разумный, КАДО · автоматизация процессов', 145, 790, 315, 8, MUTED, bottom=832)
    para(f'{page:02d} / 03', 502, 790, 55, 8, MUTED, bottom=832)
    link('kwentin3@mail.ru', MAIL, 39, 809, 135, 8.7, bottom=832)
    link('t.me/kado_agi', TG, 194, 809, 118, 8.7, bottom=832)


frame(1)
para('Улучшения работают дальше', 39, 88, 520, 29, INK, True, 37, bottom=145)
para(
    'Поможем РЦК закреплять изменения в ежедневной работе предприятий и переносить полезные решения в следующие проекты.',
    39, 146, 510, 14, INK, leading=21, bottom=205,
)
rule(212)
para('Что мы узнали о работе РЦК', 39, 230, 510, 15, GREEN, True, bottom=260)
para(
    'По данным центра, его эксперты работали вместе с 336 предприятиями. РЦК расширяет практику в туризме и социальной сфере: всё важнее передавать методику и опыт между разными площадками.',
    39, 263, 516, 12, INK, leading=17, bottom=329,
)
para(
    'На SIFT ваши коллеги рассказали, что ведут проекты в Excel, отметили сложности сопровождения и интерес к ИИ. Хотим проверить на одном проекте, сколько времени уходит на повторную сверку материалов и где теряется переход от плана к действию сотрудника.',
    39, 336, 516, 12, INK, leading=17, bottom=406,
)
link('Источник: обзор РЦК от 06.10.2026, rcckk.ru', SRC_RCK, 39, 418, 425, 9.2, bottom=437)
rule(441)
para('Одна цель — доводить улучшение до результата', 39, 458, 516, 15, GREEN, True, bottom=489)

cards = [
    (39, 'Внедрить', 'Согласованное изменение становится частью ежедневной работы сотрудника.'),
    (215, 'Проверить', 'Замеры показывают, что время процесса или выработка изменились.'),
    (391, 'Повторить', 'Опыт можно применить в следующем проекте с учётом условий площадки.'),
]
for x, title, body in cards:
    box(x, 503, 164, 148, PALE)
    para(title, x+13, 520, 138, 14, INK, True, bottom=551)
    para(body, x+13, 555, 138, 11, INK, leading=16, bottom=643)

box(39, 660, W-78, 87, INK)
para('Работающий результат виден после внедрения', 55, 676, W-110, 13.8, LIME, True, bottom=705)
para('Технический инструмент полезен, если помогает сохранять новый порядок и подтверждать эффект.', 55, 705, W-110, 10.8, WHITE, leading=15, bottom=741)
c.showPage()


frame(2)
para('Цифровой шаг закрепляет улучшение', 39, 87, 517, 25, INK, True, 32, bottom=145)
para('Два ваших кейса показывают, как новый порядок входит в повседневную работу.', 39, 140, 515, 11.5, MUTED, bottom=177)

box(39, 181, 250, 189, PALE)
box(306, 181, 250, 189, PALE)
para('ЮГСНАБ · склад', 54, 197, 220, 14, INK, True, bottom=226)
para(
    'После зонирования маршрутная ведомость автоматически ведёт комплектовщика по расположению товаров. Это помогает следовать новому порядку при каждой сборке.',
    54, 234, 218, 11, INK, leading=15.5, bottom=337,
)
link('Кейс РЦК: ЮГСНАБ, rcckk.ru', SRC_YUGSNAB, 54, 346, 220, 9, bottom=365)
para('ЖКХ · диспетчерская', 321, 197, 220, 14, INK, True, bottom=226)
para(
    'В Мостовском районе электронный журнал заменил прежний учёт заявок. Общий список помогает сотрудникам видеть ход обращений. Результат опубликован по проекту в целом.',
    321, 234, 218, 11, INK, leading=15.5, bottom=337,
)
link('Кейс РЦК: ЖКХ, rcckk.ru', SRC_JKH, 321, 346, 220, 9, bottom=365)

para('Что это значит для РЦК', 39, 386, 515, 13.8, GREEN, True, bottom=414)
para(
    'Маршрутная ведомость помогает следовать новому порядку, а журнал сохраняет ход заявок. Для каждого проекта отдельно выбираем, что измерять и как подтверждать результат.',
    39, 413, 516, 11.2, INK, leading=16, bottom=466,
)

box(39, 474, W-78, 270, INK)
para('Пример для гостиничного потока', 55, 489, 485, 16, LIME, True, bottom=518)
para('Возможный сценарий по опубликованному кейсу уборки номера', 55, 514, 485, 9.5, PAPER, bottom=535)
steps = [
    (541, 'Вход', 'Согласованный стандарт комплектования тележки и ежедневные отметки о недостаче.'),
    (582, 'КАДО', 'Настраиваем журнал отметок и сводку повторных отклонений в доступном инструменте.'),
    (623, 'Отель', 'Старшая горничная подтверждает записи и организует пополнение.'),
    (664, 'РЦК', 'Эксперт сравнивает повторный замер с исходным и проверяет, сохраняется ли новый порядок.'),
]
for y, title, body in steps:
    para(title, 55, y, 58, 10.5, LIME, True, bottom=y+36)
    para(body, 116, y, 421, 10.5, PAPER, leading=14, bottom=y+39)
para('Отметки и расчёты можно вести обычной формой. ИИ пригодится для разбора свободных заметок и поиска похожих случаев.', 55, 710, 485, 9.2, LIME, leading=12, bottom=740)
link('Основа примера: «Сочи Парк Отель», rcckk.ru', SRC_SOCHI, 55, 749, 380, 8.8, bottom=764)
c.showPage()


frame(3)
para('КАДО берёт техническую часть', 39, 87, 517, 26, INK, True, 33, bottom=142)
para(
    'Мы настраиваем рабочие инструменты, обучаем сотрудников и сопровождаем их работу. Предлагаем разделить роли: РЦК ведёт методику, предприятие меняет процесс, мы берём техническую часть.',
    39, 143, 517, 11.7, INK, leading=17, bottom=211,
)

trust = [
    (219, '01', 'Понимаем задачу', 'Проследили путь от наблюдения и замера до плана и повторной проверки. В действующем корпоративном портале настроили подготовку документов; в другой рабочей среде проверили подключения к 1С и Битрикс24.'),
    (322, '02', 'Начинаем без доступов', 'Начать можно с открытого кейса или обезличенной выгрузки, без интеграций и доступа к системам. Правила обработки согласуем заранее; данные и история работы остаются у команды.'),
    (425, '03', 'Передаём работу команде', 'Настраиваем выбранный шаг и проверяем его с сотрудниками. Инструкции, навыки помощника и база знаний остаются у команды; модель можно менять. Учим применять их в следующих проектах.'),
]
for y, num, title, body in trust:
    rule(y-12)
    para(num, 39, y, 43, 16, GREEN, True, bottom=y+34)
    para(title, 88, y, 468, 13.7, INK, True, bottom=y+28)
    para(body, 88, y+29, 466, 10.8, INK, leading=15.2, bottom=y+96)

box(39, 526, W-78, 112, PALE)
para('Как проверим пользу', 55, 540, 485, 14, GREEN, True, bottom=568)
para(
    '<b>До предложения:</b> на открытом кейсе покажем, какие данные и действия нужны; на согласованной выгрузке оценим полноту сводки и время её подготовки.',
    55, 569, 485, 10.5, INK, leading=14.5, bottom=605,
)
para(
    '<b>На реальном цикле:</b> сравним время процесса и повторные отклонения до и после внедрения; проверим, сохраняется ли новый порядок.',
    55, 603, 485, 10.5, INK, leading=14.5, bottom=637,
)

box(39, 653, W-78, 100, INK)
para('Разговор на 15–20 минут', 55, 667, 485, 14, LIME, True, bottom=694)
para('Разберём один недавний поток и наметим карту: данные → действие сотрудника → показатель → ответственный. Это даст основу для следующего шага.', 55, 697, 485, 11, WHITE, leading=16, bottom=749)
c.showPage()
c.save()

reader = PdfReader(args.output)
assert len(reader.pages) == 3
assert all(abs(float(page.mediabox.width)-A4[0]) < .1 and abs(float(page.mediabox.height)-A4[1]) < .1 for page in reader.pages)
all_text = '\n'.join(page.extract_text() for page in reader.pages)
assert 'ЮГСНАБ' in all_text and '15–20 минут' in all_text and 'Роман Разумный' in all_text
links = [ann.get_object()['/A']['/URI'] for page in reader.pages for ann in page.get('/Annots', []) if '/A' in ann.get_object()]
assert set(links) == {SRC_RCK, SRC_YUGSNAB, SRC_JKH, SRC_SOCHI, MAIL, TG}
assert not any('github' in url.lower() for url in links)
if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    pdf = fitz.open(args.output)
    for i, page in enumerate(pdf):
        page.get_pixmap(matrix=fitz.Matrix(1.45, 1.45)).save(args.render_dir/f'page-{i+1}.png')
print(f'{len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, ссылки проверены')