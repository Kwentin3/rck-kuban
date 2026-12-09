from pathlib import Path
import argparse
import html
import re

import fitz
from fontTools.ttLib import TTFont as FontToolsFont
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, default=Path('output/pdf/KADO-RCK.pdf'))
parser.add_argument('--render-dir', type=Path)
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)

FONT = '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'
BOLD = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
pdfmetrics.registerFont(TTFont('Noto', FONT))
pdfmetrics.registerFont(TTFont('NotoBold', BOLD))
pdfmetrics.registerFontFamily('Noto', normal='Noto', bold='NotoBold')
CMAP = {
    'Noto': set(FontToolsFont(FONT).getBestCmap()),
    'NotoBold': set(FontToolsFont(BOLD).getBestCmap()),
}

W, H = A4
INK = '#20382F'
GREEN = '#2B654E'
MUTED = '#52665C'
PAPER = '#F7F6EF'
PALE = '#E7EEE4'
LIME = '#DCE9A8'
WHITE = '#FFFFFF'
SRC_RCK = 'https://rcckk.ru/media/novosti/shest-let-v-dvizhenii-kak-komanda-rtsk-menyaet-kulturu-proizvoditelnosti-na-kubani/'
SRC_FCK = 'https://xn--b1aedfedwqbdfbnzkf0oe.xn--p1ai/national-project/glossary'
MAIL = 'mailto:kwentin3@mail.ru'
TG = 'https://t.me/kado_agi'

c = canvas.Canvas(str(args.output), pagesize=A4)
c.setTitle('КАДО для РЦК Краснодарского края — проект в одном окне')
c.setAuthor('КАДО')
c.setSubject('Предложение к обсуждению')


def check_glyphs(value, bold):
    visible = html.unescape(re.sub(r'<[^>]*>', '', value))
    font = 'NotoBold' if bold else 'Noto'
    missing = {ch for ch in visible if not ch.isspace() and ord(ch) not in CMAP[font]}
    if missing:
        raise ValueError(f'Отсутствующие глифы {font}: {missing} в {visible!r}')


def box(x, y, width, height, color):
    assert 0 <= x and x + width <= W and 0 <= y and y + height <= H
    c.setFillColor(HexColor(color))
    c.rect(x, H-y-height, width, height, stroke=0, fill=1)


def para(value, x, y, width, size=12, color=INK, bold=False, leading=None, bottom=775):
    assert x >= 0 and x + width <= W-20, (x, width)
    check_glyphs(value, bold)
    style = ParagraphStyle(
        'p', fontName='NotoBold' if bold else 'Noto', fontSize=size,
        leading=leading or size*1.35, textColor=HexColor(color),
    )
    paragraph = Paragraph(value, style)
    _, height = paragraph.wrap(width, H)
    assert y+height <= bottom, (value[:70], y, height, bottom)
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
para('Проект целиком, без пересборки', 39, 88, 520, 27, INK, True, 35, bottom=145)
para(
    'Поможем эксперту видеть путь от полевого замера до итоговой цифры и быстрее готовить материалы к разбору проекта.',
    39, 146, 510, 14, INK, leading=21, bottom=205,
)
rule(212)
para('Что мы узнали о работе РЦК', 39, 230, 510, 15, GREEN, True, bottom=260)
para(
    'По данным центра, его эксперты работали вместе с 336 предприятиями. РЦК расширяет практику в туризме и социальной сфере: в каждом проекте важно сохранить путь от наблюдения до результата.',
    39, 263, 516, 12, INK, leading=17, bottom=329,
)
para(
    'На SIFT ваши коллеги рассказали, что ведут проекты в Excel, отметили сложности сопровождения и интерес к ИИ. Предлагаем проверить на одном проекте, сколько времени уходит на поиск исходного замера и сверку связанных материалов.',
    39, 336, 516, 12, INK, leading=17, bottom=407,
)
link('Источник: обзор РЦК от 06.10.2026, rcckk.ru', SRC_RCK, 39, 418, 425, 9.2, bottom=437)
rule(441)
para('Одно рабочее окно эксперта', 39, 458, 516, 15, GREEN, True, bottom=489)

cards = [
    (39, 'Собрать', 'Заметки, фото, скриншоты, PDF и таблицы лежат в одном проекте.'),
    (215, 'Проверить', 'У показателя видны исходный файл, формула и статус проверки.'),
    (391, 'Показать', 'Экран проекта в браузере с актуальными цифрами; выгрузка в PDF / Excel по согласованной форме.'),
]
for x, title, body in cards:
    box(x, 503, 164, 148, PALE)
    para(title, x+13, 520, 138, 14, INK, True, bottom=551)
    para(body, x+13, 555, 138, 11, INK, leading=16, bottom=643)

box(39, 660, W-78, 87, INK)
para('Одна проверяемая версия проекта', 55, 676, W-110, 13.8, LIME, True, bottom=705)
para(
    'Если замер меняется, видно, какие расчёты и материалы надо перепроверить. Решение остаётся за экспертом.',
    55, 705, W-110, 10.8, WHITE, leading=15, bottom=741,
)
c.showPage()


frame(2)
para('Один замер — видна вся цепочка', 39, 87, 517, 25, INK, True, 32, bottom=145)
para('Возможный сценарий для внутренней работы эксперта РЦК', 39, 140, 515, 11.5, MUTED, bottom=177)

scenario = [
    (39, '01 · Добавили', 'Заметку и фото с выезда, Excel с новым замером, PDF с планом мероприятий.'),
    (215, '02 · Сверили', 'Инструмент показывает источник цифры и предлагает связанные пункты плана для проверки.'),
    (391, '03 · Подтвердили', 'Эксперт подтверждает новый замер; спорные связи с планом остаются на проверку.'),
]
for x, title, body in scenario:
    box(x, 181, 164, 151, PALE)
    para(title, x+13, 198, 138, 12.5, INK, True, bottom=226)
    para(body, x+13, 233, 138, 10.5, INK, leading=15, bottom=324)

box(39, 350, W-78, 321, INK)
para('Экран в браузере · эскиз', 55, 366, 484, 16, LIME, True, bottom=396)
para('Один вид для планёрки, проверки и передачи коллеге', 55, 397, 484, 9.5, PAPER, bottom=420)

para('Что проверяем', 55, 432, 157, 9.2, LIME, True, bottom=455)
para('Где источник', 222, 432, 163, 9.2, LIME, True, bottom=455)
para('Статус', 407, 432, 127, 9.2, LIME, True, bottom=455)
rule(453, 55, W-55, '#6C8878')
rows = [
    (468, 'Время этапа', 'Excel · лист замеров', 'подтверждено'),
    (516, 'План мероприятий', 'PDF · пункт плана', 'сверить связь'),
    (564, 'Оценка эффекта', 'согласованная формула', 'пересчитано'),
]
for y, name, source, status in rows:
    para(name, 55, y, 157, 10.4, PAPER, bottom=y+30)
    para(source, 222, y, 163, 10.2, PAPER, bottom=y+30)
    para(status, 407, y, 127, 10.2, LIME, bottom=y+30)
    rule(y+36, 55, W-55, '#6C8878')
para(
    'После подтверждения нового замера экран пересчитывает динамику по согласованным формулам. Из него выгружаются материалы в PDF и Excel.',
    55, 619, 485, 9.6, PAPER, leading=13.3, bottom=665,
)

para(
    '<b>Открытый вопрос:</b> как данные сегодня попадают в федеральную Подсистему «Совместная работа» и есть ли разрешённый штатный обмен? До ответа готовим согласованные выгрузки.',
    39, 690, 516, 10.8, INK, leading=15, bottom=749,
)
link('Справка ФЦК о Подсистеме совместной работы', SRC_FCK, 39, 750, 450, 8.8, bottom=769)
c.showPage()


frame(3)
para('КАДО отвечает за рабочую основу', 39, 87, 517, 25, INK, True, 32, bottom=143)
para(
    'В действующем корпоративном портале мы уже настраиваем работу с документами и шаблонами. Для РЦК предлагаем проверить один комплект проекта, прежде чем определять масштаб решения.',
    39, 143, 517, 11.7, INK, leading=17, bottom=211,
)

trust = [
    (219, '01', 'Цифры можно проверить', 'Расчёты идут по согласованным формулам; у показателя видны источник и статус. ИИ помогает разобрать заметку или фото, эксперт подтверждает запись и вывод.'),
    (322, '02', 'Методика у команды', 'Чек-листы, шаблоны и инструкции описаны на обычном русском; команда может их уточнять. КАДО настраивает проверки, а изменения формул, структуры данных и подключений проверяет отдельно.'),
    (425, '03', 'Начинаем без доступов', 'Достаточно открытого комплекта или обезличенной выгрузки. Размещение, права и обмен с федеральной системой согласуем с РЦК; затем обучаем команду и сопровождаем работу.'),
]
for y, num, title, body in trust:
    rule(y-12)
    para(num, 39, y, 43, 16, GREEN, True, bottom=y+34)
    para(title, 88, y, 468, 13.7, INK, True, bottom=y+28)
    para(body, 88, y+29, 466, 10.8, INK, leading=15.2, bottom=y+96)

box(39, 526, W-78, 112, PALE)
para('Как проверим пользу', 55, 540, 485, 14, GREEN, True, bottom=568)
para(
    '<b>До предложения:</b> сверим источники и расчёты на открытом комплекте, проверим выгрузку и время подготовки черновика.',
    55, 569, 485, 10.5, INK, leading=14.5, bottom=606,
)
para(
    '<b>На реальном проекте:</b> сравним время от нового замера до согласованного комплекта и число возвратов на исправление.',
    55, 603, 485, 10.5, INK, leading=14.5, bottom=637,
)

box(39, 653, W-78, 100, INK)
para('Разговор на 15–20 минут', 55, 667, 485, 14, LIME, True, bottom=694)
para(
    'Пройдём путь одного показателя в открытом или обезличенном проекте. На встрече выберем шаг для проверки и критерий пользы, без доступов к системам.',
    55, 697, 485, 11, WHITE, leading=16, bottom=749,
)
c.showPage()
c.save()

reader = PdfReader(args.output)
assert len(reader.pages) == 3
assert all(abs(float(page.mediabox.width)-A4[0]) < .1 and abs(float(page.mediabox.height)-A4[1]) < .1 for page in reader.pages)
all_text = '\n'.join(page.extract_text() for page in reader.pages)
assert '\x00' not in all_text and '\ufffd' not in all_text
assert 'Подсистему' in all_text and '15–20 минут' in all_text and 'Роман Разумный' in all_text
assert 'ЮГСНАБ' not in all_text and 'горничн' not in all_text.lower()
links = [ann.get_object()['/A']['/URI'] for page in reader.pages for ann in page.get('/Annots', []) if '/A' in ann.get_object()]
assert set(links) == {SRC_RCK, SRC_FCK, MAIL, TG}
assert not any('github' in url.lower() for url in links)
if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    pdf = fitz.open(args.output)
    for i, page in enumerate(pdf):
        page.get_pixmap(matrix=fitz.Matrix(1.45, 1.45)).save(args.render_dir/f'page-{i+1}.png')
print(f'{len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, ссылки и глифы проверены')