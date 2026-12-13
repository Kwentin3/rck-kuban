from pathlib import Path
import argparse
import html
import re

import fitz
from fontTools.ttLib import TTFont as FontToolsFont
from pypdf import PdfReader


parser = argparse.ArgumentParser()
parser.add_argument(
    '--output',
    type=Path,
    default=Path(__file__).with_name('KADO-RCK.pdf'),
)
parser.add_argument('--render-dir', type=Path)
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)


def resolve_fonts():
    candidates = [
        (
            Path('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'),
            Path('/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'),
        ),
        (
            Path('C:/Windows/Fonts/segoeui.ttf'),
            Path('C:/Windows/Fonts/segoeuib.ttf'),
        ),
        (
            Path('C:/Windows/Fonts/arial.ttf'),
            Path('C:/Windows/Fonts/arialbd.ttf'),
        ),
    ]
    for reg, bold in candidates:
        if reg.exists() and bold.exists():
            return reg, bold
    raise FileNotFoundError('Не найдены системные TTF-шрифты (NotoSans / Segoe UI / Arial)')


FONT_REG, FONT_BOLD = resolve_fonts()
CMAP = {
    'reg': set(FontToolsFont(str(FONT_REG)).getBestCmap()),
    'bold': set(FontToolsFont(str(FONT_BOLD)).getBestCmap()),
}

W, H = 595.28, 841.89  # A4 in pt
INK = (0.125, 0.220, 0.184)         # #20382F
INK_DEEP = (0.086, 0.157, 0.129)    # #162821
INK_CARD = (0.161, 0.275, 0.227)    # #29463A
INK_BUBBLE = (0.200, 0.333, 0.275)  # #335546
GREEN = (0.169, 0.396, 0.306)       # #2B654E
MUTED = (0.322, 0.400, 0.361)       # #52665C
PAPER = (0.969, 0.965, 0.937)       # #F7F6EF
PALE = (0.906, 0.933, 0.894)        # #E7EEE4
WARM_CARD = (0.945, 0.933, 0.902)   # #F1EEE6
LIME = (0.863, 0.914, 0.659)        # #DCE9A8
AMBER_BAR = (0.918, 0.678, 0.255)   # #EAAD41
RULE = (0.796, 0.839, 0.796)        # #CBD6CB
RULE_DARK = (0.349, 0.486, 0.424)   # #597C6C
WHITE = (1.0, 1.0, 1.0)

SRC_APRIL = 'https://rcckk.ru/media/novosti/v-regionalnom-tsentre-kompetentsiy-podveli-itogi-proektov-i-obsudili-voprosy-effektivnosti-vzaimodey/'
MAIL = 'mailto:kwentin3@mail.ru'
TG = 'https://t.me/kado_agi'

FONT_ARCHIVE = fitz.Archive(str(FONT_REG.parent))
BASE_CSS = f"""
@font-face {{
    font-family: "DocFont";
    src: url("{FONT_REG.name}");
    font-weight: normal;
    font-style: normal;
}}
@font-face {{
    font-family: "DocFont";
    src: url("{FONT_BOLD.name}");
    font-weight: bold;
    font-style: normal;
}}
* {{
    font-family: "DocFont";
    margin: 0;
    padding: 0;
}}
p {{
    margin: 0;
}}
"""


def check_glyphs(markup: str):
    visible = html.unescape(re.sub(r'<[^>]*>', '', markup))
    for ch in visible:
        if ch.isspace():
            continue
        code = ord(ch)
        if code not in CMAP['reg'] or code not in CMAP['bold']:
            raise ValueError(f'Отсутствует глиф {ch!r} (U+{code:04X}) в шрифте {FONT_REG.name}')


def rect(page, x, y, w, h, fill=None, stroke=None, stroke_w=0.7, radius=0.0):
    assert 0 <= x and x + w <= W + 0.5 and 0 <= y and y + h <= H + 0.5, (x, y, w, h)
    r = fitz.Rect(x, y, x + w, y + h)
    shape = page.new_shape()
    if radius > 0:
        frac = min(0.5, radius / min(w, h))
        shape.draw_rect(r, radius=frac)
    else:
        shape.draw_rect(r)
    shape.finish(color=stroke, fill=fill, width=stroke_w)
    shape.commit()
    return r


def line(page, x1, y1, x2, y2, color=RULE, width=0.7):
    shape = page.new_shape()
    shape.draw_line(fitz.Point(x1, y1), fitz.Point(x2, y2))
    shape.finish(color=color, width=width)
    shape.commit()


def text_box(page, x, y, w, h, markup, size=11, color='#20382F', bold=False, lh=1.35, align='left'):
    check_glyphs(markup)
    weight = 'bold' if bold else 'normal'
    r = fitz.Rect(x, y, x + w, y + h)
    wrapped = (
        f'<div style="font-size:{size}pt;line-height:{lh};color:{color};'
        f'font-weight:{weight};text-align:{align};">{markup}</div>'
    )
    spare, scale = page.insert_htmlbox(r, wrapped, css=BASE_CSS, archive=FONT_ARCHIVE, scale_low=1.0)
    assert spare >= -0.5 and scale == 1.0, (
        f'Переполнение блока ({x},{y},{w},{h}): spare={spare:.1f}, scale={scale}, text={markup[:80]!r}'
    )
    return y + (h - max(0.0, spare))


def pill(page, x, y, w, h, label, bg, fg_hex, size=8.8, bold=True):
    rect(page, x, y, w, h, fill=bg, radius=h / 2)
    text_box(
        page, x + 2, y + (h - size * 1.25) / 2 - 0.5, w - 4, h,
        label, size=size, color=fg_hex, bold=bold, lh=1.15, align='center',
    )


def link_text(page, x, y, w, label, url, size=9.0, color_hex='#2B654E', color_rgb=GREEN):
    check_glyphs(label)
    f = fitz.Font(fontfile=str(FONT_REG))
    text_w = f.text_length(label, fontsize=size)
    assert text_w <= w, (label, text_w, w)
    h = size * 1.45
    text_box(page, x, y, w, h + 4, label, size=size, color=color_hex, lh=1.25)
    line(page, x, y + size * 1.22, x + text_w, y + size * 1.22, color=color_rgb, width=0.6)
    page.insert_link({
        'kind': fitz.LINK_URI,
        'from': fitz.Rect(x, y - 1, x + text_w + 1, y + h),
        'uri': url,
    })


def new_framed_page(doc, page_num):
    page = doc.new_page(width=W, height=H)
    rect(page, 0, 0, W, H, fill=PAPER)
    # Header
    text_box(page, 36, 22, 95, 22, 'КАДО', size=13.5, color='#20382F', bold=True, lh=1.1)
    text_box(page, 155, 24, 260, 20, 'Для РЦК Краснодарского края', size=9.8, color='#20382F', lh=1.1, align='center')
    text_box(page, 415, 24, 144, 20, 'Предложение к обсуждению', size=9.0, color='#52665C', lh=1.1, align='right')
    line(page, 36, 52, W - 36, 52, color=RULE, width=0.7)
    # Footer
    line(page, 36, 778, W - 36, 778, color=RULE, width=0.7)
    text_box(page, 36, 787, 92, 16, 'Декабрь 2026', size=8.4, color='#52665C', lh=1.15)
    text_box(page, 134, 787, 340, 16, 'Роман Разумный, КАДО · автоматизация рабочих процессов', size=8.4, color='#52665C', lh=1.15)
    text_box(page, 495, 787, 64, 16, f'{page_num:02d} / 03', size=8.4, color='#52665C', bold=True, lh=1.15, align='right')
    link_text(page, 36, 806, 140, 'kwentin3@mail.ru', MAIL, size=8.8)
    link_text(page, 182, 806, 120, 't.me/kado_agi', TG, size=8.8)
    return page


doc = fitz.open()
doc.set_metadata({
    'title': 'КАДО для РЦК Краснодарского края — среда, которая учится у вашей команды',
    'author': 'КАДО',
    'subject': 'Предложение к обсуждению',
})

# ==============================================================================
# PAGE 1 — СРЕДА, КОТОРАЯ УЧИТСЯ У ВАШЕЙ КОМАНДЫ
# ==============================================================================
p1 = new_framed_page(doc, 1)

text_box(p1, 36, 66, 523, 18, 'ЖИВАЯ СРЕДА С ИИ ДЛЯ ЭКСПЕРТОВ РЦК', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 36, 86, 523, 66,
    'Среда, которая учится<br/>у вашей команды',
    size=26.5, color='#20382F', bold=True, lh=1.14,
)
text_box(
    p1, 36, 156, 520, 48,
    'Помогает эксперту на текущем проекте сегодня — и передаёт его находку коллеге, чтобы завтра на другом выезде не упустить важное.',
    size=11.8, color='#20382F', lh=1.38,
)
line(p1, 36, 210, W - 36, 210, color=RULE, width=0.7)

text_box(p1, 36, 222, 523, 24, 'Как дополнить уже работающий обмен опытом РЦК', size=13.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 36, 250, 523, 64,
    'На разборе проектов «Надежды» и «Юг-полимера» 7 апреля прозвучала точная цель: <b>«когда лучшие практики становятся общим достоянием, мы превращаем единичные успехи в систему»</b>. На SIFT ваши коллеги добавили практический контекст — сложности сопровождения проектов в Excel и интерес к ИИ.',
    size=10.7, color='#20382F', lh=1.40,
)
text_box(
    p1, 36, 320, 523, 62,
    'РЦК уже разбирает проекты и распространяет методики. Рабочая среда с ИИ дополняет эти разборы в поле: помогает быстрее обновлять расчёты после повторных замеров, собирать нужный инструмент словами эксперта и вовремя подсказывать приём коллеге, даже если он пропустил встречу.',
    size=10.7, color='#20382F', lh=1.40,
)
link_text(p1, 36, 388, 460, 'Источник: разбор проектов «Надежды» и «Юг-полимера» от 07.04.2026, rcckk.ru', SRC_APRIL, size=9.0)

line(p1, 36, 414, W - 36, 414, color=RULE, width=0.7)
text_box(p1, 36, 426, 523, 24, 'Как меняется рабочий день эксперта', size=14.0, color='#2B654E', bold=True, lh=1.2)

cards_p1 = [
    (
        36, '01 · На выезде',
        'Эксперт загружает Excel с замерами, голосовую заметку или аудио планёрки. Помощник сверяет их с опытом команды и подсказывает, что стоит добрать до отъезда.',
    ),
    (
        215, '02 · На встрече и после',
        'Своими словами эксперт собирает сравнение под разговор с предприятием и меняет условие прямо на месте. Повторные замеры обновляют расчёт без ручной пересборки.',
    ),
    (
        394, '03 · Для всей команды',
        'Удачный приём без записей и данных клиента пополняет возможности центра — и сам всплывает у коллеги на похожем потоке, даже если он не знал, что искать.',
    ),
]
for x, title, body in cards_p1:
    rect(p1, x, 458, 166, 182, fill=PALE, radius=7)
    rect(p1, x + 12, 470, 38, 3.2, fill=GREEN, radius=1.6)
    text_box(p1, x + 12, 480, 142, 24, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    text_box(p1, x + 12, 508, 142, 126, body, size=9.9, color='#20382F', lh=1.37)

rect(p1, 36, 654, W - 72, 106, fill=INK, radius=8)
text_box(p1, 54, 670, W - 108, 24, 'Через год у команды — собственная растущая база приёмов', size=13.2, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p1, 54, 698, W - 108, 50,
    'Каждый проект оставляет после себя не только отчёт, но и проверенные расчёты и полевые подсказки по отраслям края. Все накопленные инструменты остаются в распоряжении РЦК.',
    size=10.5, color='#F7F6EF', lh=1.40,
)

# ==============================================================================
# PAGE 2 — ОДНА ВЫРАЗИТЕЛЬНАЯ СЦЕНА НА ПРАЧЕЧНОЙ (КРУПНЫЕ РЕПЛИКИ ДЛЯ 390px!)
# ==============================================================================
p2 = new_framed_page(doc, 2)

text_box(p2, 36, 62, 523, 18, 'ОДИН ВЫЕЗД В ПРАЧЕЧНОЙ · ЭСКИЗ БУДУЩЕЙ СРЕДЫ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p2, 36, 80, 523, 34, 'За час до конца выезда: от аудио к решению', size=21.5, color='#20382F', bold=True, lh=1.15)
text_box(
    p2, 36, 115, 523, 20,
    'Контекст — прачечная («Надежда»). Реплики и цифры учебные, никому не приписаны.',
    size=9.5, color='#52665C', lh=1.25,
)

# MAIN HERO DARK PANEL — LARGE phone-readable dialogue + crystal-clear result!
rect(p2, 36, 140, W - 72, 466, fill=INK, radius=9)

# Context attachment bar at top
rect(p2, 44, 148, W - 88, 28, fill=INK_DEEP, radius=5)
text_box(
    p2, 54, 155, 336, 16,
    '<b>С выезда:</b> Хронометраж.xlsx · голосовая · аудио планёрки',
    size=9.0, color='#DCE9A8', lh=1.15,
)
pill(p2, 396, 153, 146, 18, 'Excel с формулами ↓', bg=LIME, fg_hex='#20382F', size=8.4)

# --- DIALOGUE (LARGE 11pt replicas for comfortable 390px phone reading!) ---
# Turn 1: Expert
rect(p2, 48, 184, 470, 44, fill=INK_CARD, radius=7)
text_box(
    p2, 60, 190, 446, 36,
    '<b style="color:#DCE9A8;">Эксперт:</b> До отъезда час. Посмотри замеры и аудио планёрки — чего не хватает, чтобы понять, где задерживается бельё?',
    size=11.0, color='#FFFFFF', lh=1.28,
)

# Turn 2: Assistant catches missing metric + gives realistic 10-min action (check laundry journal!)
rect(p2, 66, 235, 481, 86, fill=INK_BUBBLE, radius=7)
rect(p2, 66, 245, 4.5, 66, fill=LIME, radius=2)
text_box(
    p2, 80, 242, 456, 76,
    '<b style="color:#DCE9A8;">Помощник:</b> На планёрке упомянули затор у катка, но в листе есть только длительность глажения — <b>нет ожидания партии</b>. В похожем проекте коллеги смотрели его по журналу прачечной. Заберите время передачи и начала глажения двух партий — сравню графики подачи.',
    size=10.8, color='#F7F6EF', lh=1.28,
)

# Turn 3: Expert fetches from journal right on site and asks for meeting comparison
rect(p2, 48, 328, 470, 44, fill=INK_CARD, radius=7)
text_box(
    p2, 60, 334, 446, 36,
    '<b style="color:#DCE9A8;">Эксперт:</b> Забрал из журнала две партии — загрузил. Сравни подачу раз в 3 часа и каждый час для встречи с директором отеля.',
    size=11.0, color='#FFFFFF', lh=1.28,
)

# --- RESULT PANEL: identical units (minutes), clear basis for forecast, concrete meeting decision ---
rect(p2, 48, 382, 499, 214, fill=INK_DEEP, radius=7)
text_box(
    p2, 62, 391, 340, 18,
    'Ожидание партии перед глажением (минуты)',
    size=11.2, color='#FFFFFF', bold=True, lh=1.2,
)
pill(p2, 412, 390, 122, 18, 'Факт ≠ Прогноз', bg=INK_CARD, fg_hex='#DCE9A8', size=8.4)

# Bar 1: Fact from laundry journal
text_box(p2, 62, 417, 365, 16, '<b>Факт из журнала (2 партии)</b> · подача раз в 3 часа', size=9.8, color='#FCEDCE', lh=1.18)
text_box(p2, 440, 415, 94, 18, '<b>55 мин</b>', size=12.0, color='#FAE4B9', lh=1.15, align='right')
rect(p2, 62, 436, 472, 11, fill=INK_CARD, radius=4)
rect(p2, 62, 436, 358, 11, fill=AMBER_BAR, radius=4)

# Bar 2: Forecast with transparent arithmetic basis
text_box(p2, 62, 454, 340, 16, '<b>Прогноз (3 малые партии вместо одной)</b> · каждый час', size=9.8, color='#DCE9A8', lh=1.18)
text_box(p2, 400, 452, 134, 18, '<b>18 мин</b> (−37 мин)', size=12.0, color='#DCE9A8', lh=1.15, align='right')
rect(p2, 62, 473, 472, 11, fill=INK_CARD, radius=4)
rect(p2, 62, 473, 118, 11, fill=LIME, radius=4)

line(p2, 62, 495, 534, 495, color=RULE_DARK, width=0.6)

# Concrete meeting decision + repeat measurement automation
text_box(
    p2, 62, 503, 472, 86,
    '<b style="color:#DCE9A8;">На встрече с отелем (пиковая суббота):</b> просите <i>«добавь +30% белья»</i> — прогноз пересчитается, не трогая факт из журнала, и вы сразу решите с директором, хватит ли нового графика подачи или нужен доп. час смены на катке.<br/>'
    '<b style="color:#DCE9A8;">Через месяц (повторный замер):</b> загружаете новый лист — расчёты и <b>Excel с формулами</b> обновляются сами, без ручной пересборки.',
    size=9.5, color='#E7EEE4', lh=1.34,
)

# --- CLOSING LOOP: HOW THE ENVIRONMENT LEARNS FROM THE TEAM ---
rect(p2, 36, 616, W - 72, 148, fill=PALE, radius=8)
rect(p2, 46, 628, 4, 124, fill=GREEN, radius=2)
text_box(p2, 60, 625, 486, 22, 'Как эта находка учит среду после разбора', size=12.6, color='#2B654E', bold=True, lh=1.2)
text_box(
    p2, 60, 650, 486, 106,
    '<b>Помощник готовит сам:</b> выделяет приём («в прачечной проверить ожидание у катка по журналу и сравнить шаг подачи») и очищает его от аудиозаписей и цифр гостиницы.<br/>'
    '<b>Эксперт решает сам:</b> проверяет формулировку и выбирает, чем поделиться — записи и данные клиента остаются в проекте.<br/>'
    '<b>Коллега получает на выезде:</b> в другом отеле помощник сам узнаёт ситуацию, предлагает приём и принимает улучшения команды.',
    size=9.9, color='#20382F', lh=1.33,
)

# ==============================================================================
# PAGE 3 — ЗАЧЕМ КАДО (ЦЕНА ОШИБКИ В РАСЧЁТАХ) · РОЛИ · ПОКАЗ ЗА 15–20 МИНУТ
# ==============================================================================
p3 = new_framed_page(doc, 3)

text_box(p3, 36, 64, 523, 18, 'ПОЧЕМУ КАДО · ТОЧНОСТЬ РАСЧЁТОВ И ПЕРВЫЙ ШАГ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p3, 36, 82, 523, 36, 'Зачем КАДО, если файлы уже открываются в чате', size=20.6, color='#20382F', bold=True, lh=1.16)
text_box(
    p3, 36, 120, 523, 24,
    'На встрече с предприятием одна ошибка в формуле или столбце таблицы стоит доверия к проекту.',
    size=10.0, color='#52665C', lh=1.30,
)

# Two clear cards: Confirmed engineering practice (price of error) vs What we show live in 15–20 min
rect(p3, 36, 152, 255, 196, fill=PALE, radius=7)
rect(p3, 50, 163, 44, 3.2, fill=GREEN, radius=1.6)
text_box(p3, 50, 172, 227, 22, 'Инженерный опыт КАДО · уже работает', size=10.6, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 50, 198, 227, 142,
    'Обычный чат с ИИ может перепутать столбец при разборе PDF или оставить статичное число вместо формулы после правки замера.<br/><br/>'
    '<b>Наша практика:</b> разбираем записи встреч, таблицы из PDF и связанные листы Excel, проверяем попадание каждой цифры в нужный столбец и возвращаем <b>Excel, где после правки замера итоги реально пересчитываются</b>.',
    size=9.5, color='#20382F', lh=1.35,
)

rect(p3, 304, 152, 255, 196, fill=WARM_CARD, radius=7)
rect(p3, 318, 163, 44, 3.2, fill=MUTED, radius=1.6)
text_box(p3, 318, 172, 227, 22, 'Что покажем вживую за 15–20 минут', size=10.6, color='#20382F', bold=True, lh=1.2)
text_box(
    p3, 318, 198, 227, 142,
    '<b>Готовая возможность (покажем сразу):</b> на открытых материалах РЦК по прачечной проведём сверку таблиц и покажем связанный Excel с формулами — подготовим всё сами.<br/><br/>'
    '<b>Эскиз будущей среды (обсудим вместе):</b> как поверх проверенных расчётов добавить разбор аудио с выезда и передачу приёмов коллегам.',
    size=9.5, color='#20382F', lh=1.35,
)

# 3 clean pillars: What KADO does / What stays with RCK / What we decide together
pillars = [
    (
        366, '01', 'За что берётся КАДО',
        'Настраиваем разбор записей, PDF и Excel, проверяемость формул, выгрузку в привычные таблицы и сохранение удачных приёмов команды; обучаем экспертов и сопровождаем запуск.',
    ),
    (
        436, '02', 'Что остаётся у РЦК',
        'Методика, права на все накопленные приёмы и расчёты, возможность уточнять правила на обычном русском без заявок разработчикам — и полная изоляция аудио и данных предприятий внутри их проектов.',
    ),
    (
        510, '03', 'Что решим вместе по итогам встречи',
        'После живого показа на открытом примере вместе с вашим руководителем проекта выберем один реальный поток и конкретный шаг, на котором проверим экономию времени и пользу для команды.',
    ),
]
for y, num, title, body in pillars:
    line(p3, 36, y - 8, W - 36, y - 8, color=RULE, width=0.6)
    text_box(p3, 36, y, 34, 24, num, size=14.0, color='#2B654E', bold=True, lh=1.15)
    text_box(p3, 74, y, 485, 20, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    h_box = 48 if num == '02' else 44
    text_box(p3, 74, y + 19, 485, h_box, body, size=9.5, color='#20382F', lh=1.35)

# Verification note
rect(p3, 36, 578, W - 72, 62, fill=PALE, radius=7)
text_box(p3, 52, 587, W - 104, 18, 'Как оценим результат на первом реальном потоке', size=10.6, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 52, 607, W - 104, 28,
    'Проверим, какую ручную пересборку после повторного замера сняла среда и помог ли сохранённый приём второму эксперту на выезде.',
    size=9.4, color='#20382F', lh=1.32,
)

# Dark CTA Box — zero preparation from RCK!
rect(p3, 36, 652, W - 72, 110, fill=INK, radius=8)
text_box(p3, 54, 666, W - 108, 24, '15–20 минут без подготовки с вашей стороны', size=14.0, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p3, 54, 694, W - 108, 58,
    'Достаточно ответить «да» — сотрудникам ничего собирать не нужно. Мы сами подготовим пример на открытых материалах РЦК по прачечной, покажем живую проверку таблиц с формулами и эскиз среды и вместе определим первый шаг.',
    size=10.2, color='#FFFFFF', lh=1.38,
)

doc.subset_fonts()
doc.save(str(args.output), garbage=4, deflate=True)
doc.close()

# Automated verification
reader = PdfReader(args.output)
assert len(reader.pages) == 3, f'Ожидалось 3 страницы, получено {len(reader.pages)}'
for i, page in enumerate(reader.pages, 1):
    assert abs(float(page.mediabox.width) - W) < 0.5 and abs(float(page.mediabox.height) - H) < 0.5, i

check_doc = fitz.open(args.output)
all_text = '\n'.join(p.get_text() for p in check_doc)
assert '\x00' not in all_text and '\ufffd' not in all_text, 'Обнаружены битые глифы в PDF'
assert 'Надежды' in all_text and 'прачечн' in all_text.lower() and 'Excel' in all_text and 'журнал' in all_text.lower()
for forbidden in (
    'шаблон', 'всё держится на нём', 'за минуту', 'честно разделяем',
    'обычной папки', 'почему это доказывает замысел', 'самый трудный фундамент',
    'зоопарк', 'мёртв', 'мертв', 'hermes', 'open webui', 'навыки агента',
    'системные инструкции', 'harness', 'фреймворк', 'семантик', 'скилл', 'промпт',
    'классическая разработка', '90 → 48', 'югснаб', 'горничн',
):
    assert forbidden not in all_text.lower(), f'Запрещённая фраза в PDF: {forbidden}'

uris = {lnk['uri'] for p in check_doc for lnk in p.get_links() if 'uri' in lnk}
assert uris == {SRC_APRIL, MAIL, TG}, uris
assert not any('github' in u.lower() for u in uris)

if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(check_doc, 1):
        page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0)).save(args.render_dir / f'page-{i}.png')
        phone_scale = 390.0 / W
        page.get_pixmap(matrix=fitz.Matrix(phone_scale, phone_scale)).save(args.render_dir / f'phone-{i}.png')
check_doc.close()

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, глифы и запрещённые фразы проверены')
