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
parser.add_argument(
    '--page1-preview',
    type=Path,
    default=Path(__file__).with_name('preview-page-1.png'),
)
parser.add_argument(
    '--page2-preview',
    type=Path,
    default=Path(__file__).with_name('preview-page-2.png'),
)
parser.add_argument(
    '--page3-preview',
    type=Path,
    default=Path(__file__).with_name('preview-page-3.png'),
)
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
LIME = (0.863, 0.914, 0.659)        # #DCE9A8
AMBER_BG = (0.980, 0.894, 0.725)    # #FAE4B9
RULE = (0.796, 0.839, 0.796)        # #CBD6CB
RULE_DARK = (0.349, 0.486, 0.424)   # #597C6C
WHITE = (1.0, 1.0, 1.0)

SRC_APRIL = 'https://rcckk.ru/media/novosti/v-regionalnom-tsentre-kompetentsiy-podveli-itogi-proektov-i-obsudili-voprosy-effektivnosti-vzaimodey/'
DEMO_URL = 'https://kwentin3.github.io/rck-kuban/'
REPORT_URL = 'https://kwentin3.github.io/rck-kuban/#report'
TEL = 'tel:+79882398357'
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


def pill(page, x, y, w, h, label, bg, fg_hex, size=8.4, bold=True):
    rect(page, x, y, w, h, fill=bg, radius=h / 2)
    text_box(
        page, x + 2, y + (h - size * 1.25) / 2 - 0.5, w - 4, h,
        label, size=size, color=fg_hex, bold=bold, lh=1.15, align='center',
    )


def link_button(page, x, y, w, h, label, url, bg=GREEN, fg_hex='#FFFFFF', size=10.2):
    r = rect(page, x, y, w, h, fill=bg, radius=7)
    text_box(
        page, x + 6, y + (h - size * 1.32) / 2 - 0.5, w - 12, h,
        label, size=size, color=fg_hex, bold=True, lh=1.15, align='center',
    )
    page.insert_link({
        'kind': fitz.LINK_URI,
        'from': r,
        'uri': url,
    })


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


def draw_kado_mark(page, x, y, size=24.0):
    """Оригинальный фирменный знак KADO из материалов SIFT 2026 (kado-mark.svg)."""
    s = size / 60.0
    ox = x - 2.0 * s
    oy = y - 2.0 * s
    teal = (0.075, 0.180, 0.208)    # #132E35
    ivory = (0.969, 0.961, 0.941)   # #F7F5F0
    copper = (0.831, 0.384, 0.220)  # #D46238

    rect(page, x, y, size, size, fill=teal, radius=11.0 * s)
    rect(page, ox + 17.0 * s, oy + 15.0 * s, 7.0 * s, 34.0 * s, fill=ivory, radius=1.5 * s)

    upper = page.new_shape()
    upper.draw_polyline([
        fitz.Point(ox + 26.5 * s, oy + 32.0 * s),
        fitz.Point(ox + 41.0 * s, oy + 15.5 * s),
        fitz.Point(ox + 49.5 * s, oy + 15.5 * s),
        fitz.Point(ox + 34.2 * s, oy + 32.0 * s),
    ])
    upper.finish(color=None, fill=ivory, closePath=True)
    upper.commit()

    lower = page.new_shape()
    lower.draw_polyline([
        fitz.Point(ox + 26.5 * s, oy + 32.0 * s),
        fitz.Point(ox + 35.5 * s, oy + 32.0 * s),
        fitz.Point(ox + 49.5 * s, oy + 48.5 * s),
        fitz.Point(ox + 40.5 * s, oy + 48.5 * s),
    ])
    lower.finish(color=None, fill=copper, closePath=True)
    lower.commit()


def new_framed_page(doc, page_num):
    page = doc.new_page(width=W, height=H)
    rect(page, 0, 0, W, H, fill=PAPER)
    # Header with original SIFT KADO mark
    draw_kado_mark(page, 36, 17, size=24.0)
    text_box(
        page, 67, 21, 90, 22,
        '<span style="letter-spacing:1.8pt;">KADO</span>',
        size=13.2, color='#132E35', bold=True, lh=1.1,
    )
    text_box(page, 165, 24, 245, 20, 'Для РЦК Краснодарского края', size=9.8, color='#20382F', lh=1.1, align='center')
    text_box(page, 415, 24, 144, 20, 'Предложение к обсуждению', size=9.0, color='#52665C', lh=1.1, align='right')
    line(page, 36, 52, W - 36, 52, color=RULE, width=0.7)
    # Footer
    line(page, 36, 778, W - 36, 778, color=RULE, width=0.7)
    text_box(page, 36, 787, 92, 16, 'Декабрь 2026', size=8.4, color='#52665C', lh=1.15)
    text_box(page, 134, 787, 340, 16, 'Роман Разумный, КАДО · автоматизация рабочих процессов', size=8.4, color='#52665C', lh=1.15)
    text_box(page, 495, 787, 64, 16, f'{page_num:02d} / 03', size=8.4, color='#52665C', bold=True, lh=1.15, align='right')
    link_text(page, 36, 806, 120, '+7 (988) 239-83-57', TEL, size=8.8)
    link_text(page, 160, 806, 130, 'kwentin3@mail.ru', MAIL, size=8.8)
    link_text(page, 290, 806, 120, 't.me/kado_agi', TG, size=8.8)
    return page


doc = fitz.open()
doc.set_metadata({
    'title': 'KADO для РЦК Краснодарского края — среда, которая учится у вашей команды',
    'author': 'KADO',
    'subject': 'Предложение к обсуждению',
})

# ==============================================================================
# PAGE 1 — СРЕДА, КОТОРАЯ УЧИТСЯ У ВАШЕЙ КОМАНДЫ (ТРИ ЧИТАТЕЛЯ, ЧТО НАКАПЛИВАЕТ РЦК)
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
    'От первых замеров эксперта до понятного решения руководителя предприятия — с опорой на методики и инструменты всей команды РЦК.',
    size=11.8, color='#20382F', lh=1.38,
)
line(p1, 36, 210, W - 36, 210, color=RULE, width=0.7)

text_box(p1, 36, 222, 523, 24, 'Как дополнить уже работающий обмен опытом РЦК', size=13.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 36, 250, 523, 64,
    'На разборе проектов «Надежды» и «Юг-полимера» 7 апреля прозвучала точная цель: <b>«когда лучшие практики становятся общим достоянием, мы превращаем единичные успехи в систему»</b>. На SIFT ваши коллеги рассказали о сложностях сопровождения проектов в Excel и интересе к ИИ.',
    size=10.7, color='#20382F', lh=1.40,
)
text_box(
    p1, 36, 320, 523, 62,
    'РЦК уже разбирает проекты и распространяет методики. Рабочая среда с ИИ дополняет эти разборы на площадке — на примере знакомого потока прачечной показываем, как один проект превращается в рабочий инструмент для коллег и ясный вывод для заказчика.',
    size=10.7, color='#20382F', lh=1.40,
)
link_text(p1, 36, 388, 460, 'Источник: разбор проектов «Надежды» и «Юг-полимера» от 07.04.2026, rcckk.ru', SRC_APRIL, size=9.0)

line(p1, 36, 414, W - 36, 414, color=RULE, width=0.7)
text_box(p1, 36, 426, 523, 24, 'Одна история — польза для эксперта, центра и предприятия', size=13.8, color='#2B654E', bold=True, lh=1.2)

cards_p1 = [
    (
        36, '01 · Эксперт на выезде',
        'Ведёт проект от замеров, голосовых заметок и записи планёрки до рекомендаций без повторного переноса данных. Помощник находит похожий кейс коллег прямо на месте.',
    ),
    (
        215, '02 · Команда центра',
        'Повторно использует и улучшает методики и расчёты. Коллега берёт готовый инструмент, уточняет условия под новое предприятие и возвращает улучшение команде.',
    ),
    (
        394, '03 · Предприятие',
        'Руководитель получает интерактивный отчёт, может задать вопрос по результатам и понять, что поручить сотрудникам.',
    ),
]
for x, title, body in cards_p1:
    rect(p1, x, 458, 166, 182, fill=PALE, radius=7)
    rect(p1, x + 12, 470, 38, 3.2, fill=GREEN, radius=1.6)
    text_box(p1, x + 12, 480, 142, 24, title, size=10.5, color='#20382F', bold=True, lh=1.2)
    text_box(p1, x + 12, 508, 142, 128, body, size=9.6, color='#20382F', lh=1.35)

rect(p1, 36, 654, W - 72, 108, fill=INK, radius=8)
text_box(p1, 54, 669, W - 108, 22, 'Каждый новый проект опирается на опыт всей команды', size=13.2, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p1, 54, 695, W - 108, 56,
    'Эксперт однажды настроил сравнение смен. В следующий раз коллега сможет взять готовый расчёт, изменить условия под своё предприятие и поделиться улучшением. Методики, расчёты и способы представить результат остаются у РЦК.',
    size=10.2, color='#F7F6EF', lh=1.38,
)

# ==============================================================================
# PAGE 2 — ОДИН ЭКСПЕРТ, ОДИН ВЫЕЗД, ОДИН ЧАТ + ПЕРЕХОД В ЧАТ-ДЕМО
# ==============================================================================
p2 = new_framed_page(doc, 2)

text_box(p2, 36, 58, 523, 16, 'ОДИН ВЫЕЗД В ПРАЧЕЧНОЙ · ЭСКИЗ РАБОЧЕЙ СРЕДЫ', size=8.8, color='#2B654E', bold=True, lh=1.15)
text_box(p2, 36, 75, 523, 30, 'За час до отъезда: один выезд в одном чате', size=21.0, color='#20382F', bold=True, lh=1.15)
text_box(
    p2, 36, 108, 523, 18,
    'Учебный пример на знакомом потоке прачечной («Надежда»); отель «Маяк», диалог и цифры условные.',
    size=9.2, color='#52665C', lh=1.22,
)

# MAIN CHAT WINDOW — preserved composition!
rect(p2, 36, 132, W - 72, 550, fill=INK, radius=9)

rect(p2, 43, 139, W - 86, 28, fill=INK_DEEP, radius=5)
for dx, col in [(56, (0.85, 0.42, 0.36)), (67, (0.90, 0.72, 0.34)), (78, (0.45, 0.74, 0.49))]:
    shape = p2.new_shape()
    shape.draw_circle(fitz.Point(dx, 153), 3.0)
    shape.finish(color=None, fill=col)
    shape.commit()
text_box(p2, 94, 146, 300, 16, 'Прачечная · пилотный поток', size=10.2, color='#FFFFFF', bold=True, lh=1.15)
text_box(p2, 396, 147, 146, 15, 'Рабочий чат эксперта', size=8.4, color='#B8C9BF', lh=1.15, align='right')

# MESSAGE 1: EXPERT
rect(p2, 48, 175, 440, 56, fill=INK_CARD, radius=8)
pill(p2, 60, 183, 112, 17, 'Хронометраж.xlsx', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
pill(p2, 178, 183, 98, 17, 'Голосовая 2:10', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
pill(p2, 282, 183, 108, 17, 'Запись планёрки', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
text_box(
    p2, 60, 205, 416, 22,
    '<b style="color:#DCE9A8;">Эксперт:</b> До отъезда час. Посмотри, что я мог упустить?',
    size=10.6, color='#FFFFFF', lh=1.22,
)

# MESSAGE 2: ASSISTANT
rect(p2, 74, 239, 473, 102, fill=INK_BUBBLE, radius=8)
rect(p2, 74, 249, 4.5, 82, fill=LIME, radius=2.2)
text_box(
    p2, 90, 248, 446, 38,
    '<b style="color:#DCE9A8;">Помощник:</b> Нашёл похожий кейс у коллег в отеле «Маяк». Давайте возьмём их методику — они отдельно измеряли, сколько бельё ждёт у катка.',
    size=10.5, color='#FFFFFF', bold=True, lh=1.26,
)
text_box(
    p2, 90, 289, 446, 44,
    'На планёрке про очередь говорят, а в Excel есть только время глажения. Успеете взять журнал с отметками, когда партию подвезли к катку и когда начали гладить?',
    size=10.0, color='#E7EEE4', lh=1.28,
)

# MESSAGE 3: EXPERT
rect(p2, 48, 350, 440, 50, fill=INK_CARD, radius=8)
pill(p2, 60, 358, 138, 17, 'Журнал прачечной.xlsx', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
text_box(
    p2, 60, 378, 416, 18,
    '<b style="color:#DCE9A8;">Эксперт:</b> Держи. Посчитай по их методике.',
    size=10.6, color='#FFFFFF', lh=1.2,
)

# MESSAGE 4: ASSISTANT (compact calculation card)
rect(p2, 74, 409, 473, 92, fill=INK_DEEP, radius=8)
rect(p2, 74, 419, 4.5, 72, fill=LIME, radius=2.2)
text_box(p2, 90, 417, 256, 15, 'Подача к катку → Начало глажения', size=8.8, color='#B8C9BF', bold=True, lh=1.15)
text_box(p2, 90, 437, 256, 24, '09:00 → 09:50   <b style="color:#DCE9A8;">— 50 минут</b>', size=12.6, color='#FFFFFF', lh=1.2)
text_box(p2, 90, 464, 256, 24, '12:00 → 13:00   <b style="color:#DCE9A8;">— 60 минут</b>', size=12.6, color='#FFFFFF', lh=1.2)
rect(p2, 356, 419, 178, 70, fill=INK_CARD, radius=6)
text_box(p2, 364, 426, 162, 14, 'В СРЕДНЕМ ПО 2 ПАРТИЯМ', size=8.0, color='#B8C9BF', bold=True, lh=1.15, align='center')
text_box(p2, 364, 443, 162, 26, '55 минут', size=18.5, color='#DCE9A8', bold=True, lh=1.1, align='center')
text_box(p2, 364, 471, 162, 14, 'из журнала прачечной', size=8.2, color='#E7EEE4', lh=1.15, align='center')

# MESSAGE 5: EXPERT
rect(p2, 48, 510, 440, 56, fill=INK_CARD, radius=8)
text_box(
    p2, 60, 518, 416, 44,
    '<b style="color:#DCE9A8;">Эксперт:</b> В субботу попробуем подавать бельё каждый час. Но по субботам белья на треть больше. Добавь сравнение смен с похожей загрузкой.',
    size=10.3, color='#FFFFFF', lh=1.28,
)

# MESSAGE 6: ASSISTANT (hint for weight sheet + ready file card!)
rect(p2, 74, 575, 473, 98, fill=INK_BUBBLE, radius=8)
rect(p2, 74, 585, 4.5, 78, fill=LIME, radius=2.2)
text_box(
    p2, 90, 583, 446, 36,
    '<b style="color:#DCE9A8;">Помощник:</b> Готово. Пока вы на месте, попросите ещё весовую ведомость — когда придут новые замеры, проверим, помог ли новый график.',
    size=10.0, color='#F7F6EF', lh=1.26,
)
rect(p2, 90, 624, 442, 40, fill=INK_DEEP, stroke=RULE_DARK, stroke_w=0.6, radius=6)
rect(p2, 99, 632, 38, 24, fill=GREEN, radius=4)
text_box(p2, 99, 637, 38, 16, 'XLSX', size=8.6, color='#FFFFFF', bold=True, lh=1.1, align='center')
text_box(p2, 146, 630, 290, 16, 'Сравнение смен.xlsx', size=10.2, color='#DCE9A8', bold=True, lh=1.15)
text_box(p2, 146, 646, 376, 14, 'Формулы расчёта ожидания · фильтр по общему весу белья за смену', size=8.4, color='#E7EEE4', lh=1.15)

# BELOW CHAT: link to continue dialogue in interactive HTML demo
rect(p2, 36, 694, W - 72, 70, fill=PALE, radius=8)
link_button(p2, 48, 709, 248, 40, 'Продолжить диалог с помощником →', DEMO_URL, bg=GREEN, fg_hex='#FFFFFF', size=10.2)
text_box(
    p2, 310, 707, 236, 46,
    '<b>Интерактивный пример в браузере:</b> новые замеры после субботы, выбор смен с похожей загрузкой и передача методики коллеге.',
    size=9.1, color='#20382F', lh=1.30,
)

# ==============================================================================
# PAGE 3 — РЕЗУЛЬТАТ ГЛАЗАМИ ПРЕДПРИЯТИЯ + ОТКРЫТАЯ СРЕДА РЦК + ВСТРЕЧА НА 20 МИН
# ==============================================================================
p3 = new_framed_page(doc, 3)

text_box(p3, 36, 60, 523, 16, 'РЕЗУЛЬТАТ ДЛЯ ЗАКАЗЧИКА И НЕЗАВИСИМОСТЬ РЦК', size=8.6, color='#2B654E', bold=True, lh=1.15)
text_box(
    p3, 36, 77, 523, 52,
    'Модели ИИ меняются.<br/>Экспертиза вашей команды остаётся с вами',
    size=19.6, color='#20382F', bold=True, lh=1.18,
)

# CENTERPIECE: Interactive Client Report Preview (Director of hotel's eyes!)
rect(p3, 36, 136, W - 72, 248, fill=PALE, radius=9)
text_box(
    p3, 50, 146, 495, 22,
    'А что, если с отчётом можно поговорить?',
    size=12.6, color='#20382F', bold=True, lh=1.18,
)

# Mini executive report screen inside card
rect(p3, 50, 172, 495, 144, fill=INK, radius=7)
text_box(p3, 64, 182, 340, 20, 'Помог новый график или белья стало меньше?', size=11.6, color='#DCE9A8', bold=True, lh=1.18)
pill(p3, 424, 181, 108, 18, 'Учебный отчёт', bg=INK_CARD, fg_hex='#E7EEE4', size=7.8, bold=False)
text_box(
    p3, 64, 204, 468, 28,
    'Очередь стала короче, но пока рано связывать это с графиком: при похожей загрузке (400–450 кг) разница составила всего 2 минуты.',
    size=9.1, color='#F7F6EF', lh=1.28,
)
# Two compact comparison blocks inside the mini report
rect(p3, 64, 236, 226, 42, fill=INK_CARD, radius=5)
text_box(p3, 73, 242, 208, 14, 'Все смены · 4 до / 4 после', size=8.0, color='#B8C9BF', lh=1.15)
text_box(p3, 73, 257, 208, 18, '<b>50 → 30 мин</b>  <span style="color:#DCE9A8;">(−20 мин)</span>', size=10.4, color='#FFFFFF', lh=1.15)

rect(p3, 302, 236, 230, 42, fill=INK_CARD, stroke=LIME, stroke_w=0.6, radius=5)
text_box(p3, 311, 242, 212, 14, 'Загрузка 400–450 кг · 2 до / 2 после', size=8.0, color='#DCE9A8', lh=1.15)
text_box(p3, 311, 257, 212, 18, '<b>50 → 48 мин</b>  <span style="color:#FAE4B9;">(−2 мин)</span>', size=10.4, color='#FFFFFF', lh=1.15)

# Interactive director questions row
pill(p3, 64, 286, 218, 20, 'Почему сомневаетесь при −20 мин?', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
pill(p3, 290, 286, 242, 20, 'Что поручить начальнику прачечной?', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)

# Clickable button to standalone director report + director-language invitation
link_button(p3, 50, 328, 230, 42, 'Открыть отчёт и задать вопрос →', REPORT_URL, bg=GREEN, fg_hex='#FFFFFF', size=9.5)
text_box(
    p3, 290, 323, 256, 54,
    'Почему при выигрыше в 20 минут рано менять график? Что поручить начальнику прачечной? Выберите вопрос и посмотрите, как помощник объясняет вывод по данным отчёта.',
    size=8.4, color='#20382F', lh=1.26,
)

# TWO COMPACT PILLARS: KADO open-source approach + Model independence & data boundaries
pillars = [
    (
        400, '01', 'Рабочая среда на базе открытого ПО',
        'КАДО предлагает настроить среду на базе ПО с открытым исходным кодом, подключить источники и помочь команде освоить инструменты. Эксперт сам уточняет правила расчёта в диалоге.',
    ),
    (
        476, '02', 'Ваша экспертиза остаётся под вашим контролем',
        'Методики, расчёты и подключения остаются у РЦК при смене поставщика ИИ, включая переход на собственную модель после проверки и настройки. Коллегам доступен способ расчёта, а журнал, записи планёрки и материалы отеля остаются в его проекте.',
    ),
]
for y, num, title, body in pillars:
    line(p3, 36, y - 8, W - 36, y - 8, color=RULE, width=0.6)
    text_box(p3, 36, y, 34, 24, num, size=14.0, color='#2B654E', bold=True, lh=1.15)
    text_box(p3, 74, y, 485, 20, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    h_b = 46 if num == '01' else 60
    text_box(p3, 74, y + 19, 485, h_b, body, size=9.3, color='#20382F', lh=1.33)

# FINAL DARK CTA BOX — exact strategic framing for the 20-minute call!
rect(p3, 36, 566, W - 72, 198, fill=INK, radius=8)
text_box(
    p3, 54, 581, W - 108, 24,
    'Какой рабочий сценарий РЦК стоит попробовать первым?',
    size=13.8, color='#DCE9A8', bold=True, lh=1.2,
)
text_box(
    p3, 54, 610, W - 108, 62,
    'За 20 минут разберём с вашим экспертом один знакомый случай. Что приходится собирать заново на каждом выезде? Какая подсказка коллеги пригодилась бы на месте? Что руководитель предприятия хочет понять из отчёта?',
    size=9.9, color='#FFFFFF', lh=1.38,
)
line(p3, 54, 678, W - 54, 678, color=RULE_DARK, width=0.6)
text_box(
    p3, 54, 688, W - 108, 64,
    'На примере прачечной покажем путь от замеров до решения руководителя. Вместе выберем задачу, с которой стоит начать, и определим, как оценить результат. <b>Готовить документы к встрече не потребуется.</b>',
    size=9.8, color='#E7EEE4', lh=1.38,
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
for required in (
    'Надежды', 'Маяк', 'Подача к катку', '55 минут', 'Сравнение смен.xlsx',
    'весовую ведомость', 'Продолжить диалог с помощником',
    'А что, если с отчётом можно поговорить?',
    'Открыть отчёт и задать вопрос', 'Модели ИИ меняются',
    'Ваша экспертиза остаётся под вашим контролем',
    'Какой рабочий сценарий РЦК стоит попробовать первым?',
):
    assert required in all_text, f'Не найден обязательный текст: {required}'
for forbidden in (
    'сырую таблицу', 'без заявлений о состоявшихся внедрениях',
    'независимость от модели и границы данных',
    '09:50 → 09:40', 'из журнала и просьбы', 'добавили практический контекст',
    'сам всплывает', 'база приёмов', 'следующий выезд · другой отель',
    '18 мин', '−37 мин', 'шаблон', 'всё держится на нём', 'за минуту',
    'честно разделяем', 'обычной папки', 'почему это доказывает замысел',
    'самый трудный фундамент', 'зоопарк', 'мёртв', 'мертв',
    'hermes', 'open webui', 'навыки агента', 'системные инструкции',
    'harness', 'фреймворк', 'семантик', 'скилл', 'промпт',
):
    assert forbidden not in all_text.lower(), f'Запрещённая фраза в PDF: {forbidden}'

uris = {lnk['uri'] for p in check_doc for lnk in p.get_links() if 'uri' in lnk}
assert uris == {SRC_APRIL, DEMO_URL, REPORT_URL, TEL, MAIL, TG}, uris
assert DEMO_URL in {lnk['uri'] for lnk in check_doc[1].get_links() if 'uri' in lnk}, 'Нет ссылки на чат на стр. 2'
assert REPORT_URL in {lnk['uri'] for lnk in check_doc[2].get_links() if 'uri' in lnk}, 'Нет ссылки на отчёт на стр. 3'
assert not any('github.com' in u.lower() for u in uris)

# Save full-scale previews of all 3 pages for GitHub review
for idx, target in [(0, args.page1_preview), (1, args.page2_preview), (2, args.page3_preview)]:
    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        check_doc[idx].get_pixmap(matrix=fitz.Matrix(1.6, 1.6)).save(target)

if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(check_doc, 1):
        page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0)).save(args.render_dir / f'page-{i}.png')
check_doc.close()

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, ссылки={sorted(uris)}')
