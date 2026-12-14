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
    '--phone-preview',
    type=Path,
    default=Path(__file__).with_name('preview-page-2-390px.png'),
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
WARM_CARD = (0.945, 0.933, 0.902)   # #F1EEE6
LIME = (0.863, 0.914, 0.659)        # #DCE9A8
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


def pill(page, x, y, w, h, label, bg, fg_hex, size=8.4, bold=True):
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
    'РЦК уже разбирает проекты и распространяет методики. Рабочая среда с ИИ дополняет эти разборы в поле: помогает быстрее обновлять расчёты после новых замеров, собирать нужный анализ словами эксперта и вовремя подсказывать приём коллеге, даже если он пропустил встречу.',
    size=10.7, color='#20382F', lh=1.40,
)
link_text(p1, 36, 388, 460, 'Источник: разбор проектов «Надежды» и «Юг-полимера» от 07.04.2026, rcckk.ru', SRC_APRIL, size=9.0)

line(p1, 36, 414, W - 36, 414, color=RULE, width=0.7)
text_box(p1, 36, 426, 523, 24, 'Как меняется рабочий день эксперта', size=14.0, color='#2B654E', bold=True, lh=1.2)

cards_p1 = [
    (
        36, '01 · На выезде',
        'Эксперт загружает Excel с замерами, голосовые заметки и аудио совещаний и планёрок. Помощник сверяет весь контекст с опытом команды и подсказывает, что добрать до отъезда.',
    ),
    (
        215, '02 · На встрече и после',
        'Своими словами эксперт меняет расчёт прямо во время разговора с предприятием. После пробного дня и повторных замеров таблицы обновляются без ручной пересборки.',
    ),
    (
        394, '03 · Для всей команды',
        'Улучшенный приём без записей и данных клиента пополняет возможности центра — и сам всплывает у коллеги на похожем потоке, даже если он не знал, что искать.',
    ),
]
for x, title, body in cards_p1:
    rect(p1, x, 458, 166, 182, fill=PALE, radius=7)
    rect(p1, x + 12, 470, 38, 3.2, fill=GREEN, radius=1.6)
    text_box(p1, x + 12, 480, 142, 24, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    text_box(p1, x + 12, 508, 142, 126, body, size=9.8, color='#20382F', lh=1.36)

rect(p1, 36, 654, W - 72, 106, fill=INK, radius=8)
text_box(p1, 54, 670, W - 108, 24, 'Через год у команды — собственная растущая база приёмов', size=13.2, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p1, 54, 698, W - 108, 50,
    'Каждый проект оставляет после себя не только отчёт, но и проверенные расчёты и полевые подсказки по отраслям края. Все накопленные инструменты остаются в распоряжении РЦК.',
    size=10.5, color='#F7F6EF', lh=1.40,
)

# ==============================================================================
# PAGE 2 — ЧИСТЫЙ ЧАТ-ВОРКФЛОУ (ПРОЦЕСС И РЕЗУЛЬТАТ, КРУПНО ПОД 390 px!)
# ==============================================================================
p2 = new_framed_page(doc, 2)

text_box(p2, 36, 58, 523, 16, 'ОДИН ВЫЕЗД В ПРАЧЕЧНОЙ · ЭСКИЗ РАБОЧЕЙ СРЕДЫ', size=8.8, color='#2B654E', bold=True, lh=1.15)
text_box(p2, 36, 75, 523, 30, 'За час до отъезда: живой чат с помощником', size=21.0, color='#20382F', bold=True, lh=1.15)
text_box(
    p2, 36, 108, 523, 18,
    'Контекст — прачечная («Надежда»). Диалог и цифры учебные, никому не приписаны.',
    size=9.2, color='#52665C', lh=1.22,
)

# MAIN CHAT WINDOW (pure Chat UI — only case title in header, real attachment chips in bubbles!)
rect(p2, 36, 132, W - 72, 488, fill=INK, radius=9)

# Clean chat app header: only case title + export button
rect(p2, 43, 139, W - 86, 28, fill=INK_DEEP, radius=5)
for dx, col in [(56, (0.85, 0.42, 0.36)), (67, (0.90, 0.72, 0.34)), (78, (0.45, 0.74, 0.49))]:
    shape = p2.new_shape()
    shape.draw_circle(fitz.Point(dx, 153), 3.0)
    shape.finish(color=None, fill=col)
    shape.commit()
text_box(p2, 94, 146, 280, 16, 'Прачечная · пилотный поток', size=10.2, color='#FFFFFF', bold=True, lh=1.15)
pill(p2, 404, 144, 140, 18, 'Excel с формулами ↓', bg=LIME, fg_hex='#20382F', size=8.2)

# --- MESSAGE 1: EXPERT (left bubble, with real attachment chips!) ---
rect(p2, 48, 175, 444, 62, fill=INK_CARD, radius=8)
pill(p2, 60, 183, 110, 17, 'Хронометраж.xlsx', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
pill(p2, 176, 183, 98, 17, 'Голосовая 2:10', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
pill(p2, 280, 183, 104, 17, 'Аудио планёрки', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
text_box(
    p2, 60, 205, 420, 28,
    '<b style="color:#DCE9A8;">Эксперт:</b> До отъезда час. Глянь замеры и планёрку — где теряется время?',
    size=11.0, color='#FFFFFF', lh=1.24,
)

# --- MESSAGE 2: ASSISTANT (right bubble, lime bar, BIG hero question!) ---
rect(p2, 74, 245, 473, 98, fill=INK_BUBBLE, radius=8)
rect(p2, 74, 256, 4.5, 76, fill=LIME, radius=2.2)
text_box(
    p2, 90, 253, 446, 42,
    '<b style="color:#DCE9A8;">Помощник:</b> «Время глажения есть. А сколько бельё ждало в очереди?»',
    size=14.6, color='#FFFFFF', bold=True, lh=1.20,
)
text_box(
    p2, 90, 297, 446, 40,
    'В записи планёрки говорили о заторе у катка, но в Excel только длительность глажения. Коллеги сверяли две отметки в журнале — успеете его взять?',
    size=10.4, color='#E7EEE4', lh=1.26,
)

# --- MESSAGE 3: EXPERT (left bubble, attaches laundry journal) ---
rect(p2, 48, 351, 444, 48, fill=INK_CARD, radius=8)
pill(p2, 60, 359, 132, 17, 'Журнал_прачечная.xlsx', bg=INK_DEEP, fg_hex='#DCE9A8', size=8.0, bold=False)
text_box(
    p2, 60, 378, 420, 18,
    '<b style="color:#DCE9A8;">Эксперт:</b> Загрузил журнал. Покажи ожидание по каждой партии.',
    size=10.8, color='#FFFFFF', lh=1.2,
)

# --- MESSAGE 4: ASSISTANT (right bubble with inline verifiable calculation card!) ---
rect(p2, 74, 407, 473, 86, fill=INK_DEEP, radius=8)
rect(p2, 74, 417, 4.5, 66, fill=LIME, radius=2.2)
text_box(p2, 90, 415, 252, 26, '09:00 → 09:50   <b style="color:#DCE9A8;">— 50 минут</b>', size=13.2, color='#FFFFFF', lh=1.2)
text_box(p2, 90, 444, 252, 26, '12:00 → 13:00   <b style="color:#DCE9A8;">— 60 минут</b>', size=13.2, color='#FFFFFF', lh=1.2)
text_box(p2, 90, 472, 252, 16, 'Помощник · формулы в Excel готовы', size=8.6, color='#B8C9BF', lh=1.15)
rect(p2, 356, 416, 178, 68, fill=INK_CARD, radius=6)
text_box(p2, 364, 422, 162, 14, 'В СРЕДНЕМ ПО 2 ПАРТИЯМ', size=8.0, color='#B8C9BF', bold=True, lh=1.15, align='center')
text_box(p2, 364, 439, 162, 26, '55 минут', size=18.5, color='#DCE9A8', bold=True, lh=1.1, align='center')
text_box(p2, 364, 466, 162, 14, 'из журнала прачечной', size=8.2, color='#E7EEE4', lh=1.15, align='center')

# --- MESSAGE 5: EXPERT (left bubble, adapts calc during meeting with hotel) ---
rect(p2, 48, 501, 444, 62, fill=INK_CARD, radius=8)
text_box(
    p2, 60, 508, 420, 52,
    '<b style="color:#DCE9A8;">Эксперт:</b> Директор отеля спросил про субботу (+30% белья). Добавь вес партии и сравни дни с похожей загрузкой — в субботу проверим подачу каждый час.',
    size=10.6, color='#FFFFFF', lh=1.28,
)

# --- MESSAGE 6: ASSISTANT (compact confirmation bubble closing the loop!) ---
rect(p2, 74, 571, 473, 40, fill=INK_BUBBLE, radius=8)
rect(p2, 74, 579, 4.5, 24, fill=LIME, radius=2.2)
text_box(
    p2, 90, 578, 446, 30,
    '<b style="color:#DCE9A8;">Помощник:</b> Добавил столбец веса в Excel с формулами. Загрузите замеры после субботы — сравню при сопоставимой загрузке.',
    size=9.8, color='#F7F6EF', lh=1.24,
)

# --- BELOW CHAT: NEXT VISIT AT ANOTHER HOTEL (HOW THE ENVIRONMENT LEARNS) ---
rect(p2, 36, 632, W - 72, 134, fill=PALE, radius=8)
rect(p2, 46, 644, 4.5, 110, fill=GREEN, radius=2.2)
text_box(
    p2, 62, 642, 482, 16,
    'СЛЕДУЮЩИЙ ВЫЕЗД · ДРУГОЙ ОТЕЛЬ',
    size=9.0, color='#2B654E', bold=True, lh=1.15,
)
text_box(
    p2, 62, 661, 482, 42,
    'Помощник: «В журнале есть вес партий? При разной загрузке сравнение может обмануть.»',
    size=13.2, color='#20382F', bold=True, lh=1.24,
)
text_box(
    p2, 62, 709, 482, 50,
    'После разбора автор сохранил улучшенный приём без аудиозаписей и данных гостиницы — на новом выезде помощник сам подсказал его коллеге.',
    size=10.0, color='#20382F', lh=1.32,
)

# ==============================================================================
# PAGE 3 — ОДНА ЖИВАЯ ПРОВЕРКА НА ВСТРЕЧЕ + РОЛИ + ЕДИНОЕ ПРИГЛАШЕНИЕ
# ==============================================================================
p3 = new_framed_page(doc, 3)

text_box(p3, 36, 62, 523, 18, 'ПОЧЕМУ КАДО · ЧТО ПРОВЕРИМ ВЖИВУЮ ЗА 15–20 МИНУТ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p3, 36, 80, 523, 36, 'Одна проверка вместо обещаний на словах', size=21.5, color='#20382F', bold=True, lh=1.15)
text_box(
    p3, 36, 118, 523, 24,
    'Работаем с голосовыми заметками, аудио совещаний, PDF и связанными листами Excel.',
    size=9.8, color='#52665C', lh=1.28,
)

# HERO CONCRETE CHECK CARD (09:50 -> 09:40, 50 -> 40, average 55 -> 50)
rect(p3, 36, 150, W - 72, 188, fill=PALE, radius=8)
rect(p3, 50, 162, 46, 3.2, fill=GREEN, radius=1.6)
text_box(
    p3, 50, 171, 495, 22,
    'Что проверите сами прямо на встрече (готовая возможность КАДО)',
    size=11.6, color='#2B654E', bold=True, lh=1.2,
)
text_box(
    p3, 50, 195, 495, 34,
    'Мы сами подготовим учебный журнал по мотивам вашего проекта. Вы меняете одну ячейку — и проверяете живой пересчёт и исходную формулу в Excel:',
    size=10.0, color='#20382F', lh=1.34,
)

# 3 visual step boxes for the check
check_steps = [
    (50, '1 · Исправляем время', '09:50 → 09:40', 'начало глажения 1-й партии'),
    (220, '2 · Ожидание партии 1', '50 → 40 мин', 'пересчиталось по формуле'),
    (390, '3 · Среднее по журналу', '55 → 50 мин', 'видна исходная строка'),
]
for idx, (x, lbl, big, sub) in enumerate(check_steps):
    rect(p3, x, 236, 154, 86, fill=WHITE, radius=6)
    text_box(p3, x + 10, 244, 134, 16, lbl, size=8.6, color='#52665C', bold=True, lh=1.15)
    text_box(p3, x + 10, 263, 134, 26, big, size=14.2, color='#20382F', bold=True, lh=1.15)
    text_box(p3, x + 10, 293, 134, 24, sub, size=8.6, color='#2B654E', lh=1.2)
    if idx < 2:
        text_box(p3, x + 154, 268, 16, 20, '→', size=13.5, color='#2B654E', bold=True, lh=1.0, align='center')

# 3 clean pillars: Engineering practice / Roles & Ownership / Next step
pillars = [
    (
        356, '01', 'Опыт КАДО и за что мы берёмся',
        'Разбираем записи совещаний, голосовые заметки, таблицы из PDF и связанные листы Excel; проверяем попадание каждой цифры в нужный столбец и возвращаем Excel с рабочими формулами. Настраиваем среду, проверяем расчёты и обучаем команду.',
    ),
    (
        436, '02', 'Что остаётся у РЦК',
        'Методика, все накопленные приёмы и расчёты, возможность уточнять правила на обычном русском без заявок разработчикам — и полная изоляция аудиозаписей и данных предприятий внутри их проектов.',
    ),
    (
        510, '03', 'Что покажем на эскизе среды и решим вместе',
        'Сразу после живой проверки Excel покажем на эскизе, как помощник сохраняет улучшенный приём без данных клиента и подсказывает его коллеге на следующем выезде. Вместе с вашим экспертом выберем, где проверить это у вас.',
    ),
]
for y, num, title, body in pillars:
    line(p3, 36, y - 8, W - 36, y - 8, color=RULE, width=0.6)
    text_box(p3, 36, y, 34, 24, num, size=14.0, color='#2B654E', bold=True, lh=1.15)
    text_box(p3, 74, y, 485, 20, title, size=11.0, color='#20382F', bold=True, lh=1.2)
    h_box = 58 if num == '01' else 48
    text_box(p3, 74, y + 19, 485, h_box, body, size=9.6, color='#20382F', lh=1.35)

# Dark CTA Box — 1-to-1 unified invitation with email!
rect(p3, 36, 594, W - 72, 168, fill=INK, radius=8)
text_box(p3, 54, 610, W - 108, 24, '15–20 минут без подготовки с вашей стороны', size=14.5, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p3, 54, 640, W - 108, 110,
    'Достаточно ответить «да» — сотрудникам ничего собирать не нужно.<br/><br/>'
    '• <b>Вживую на встрече:</b> учебный журнал по мотивам вашего проекта — меняете <b>09:50 на 09:40</b> и сразу проверяете пересчёт и формулу в Excel.<br/>'
    '• <b>На эскизе среды:</b> как помощник подсказывает проверенный приём коллеге на следующем выезде.<br/>'
    '• <b>Итог разговора:</b> вместе с вашим экспертом выбираем, где проверить первый шаг у вас.',
    size=10.1, color='#FFFFFF', lh=1.38,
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
for required in ('Надежды', '55 минут', '09:50', '09:40', 'вес партий', 'голосовые заметки', 'Excel'):
    assert required in all_text, f'Не найден обязательный текст: {required}'
for forbidden in (
    '18 мин', '−37 мин', 'шаблон', 'всё держится на нём', 'за минуту', 'честно разделяем',
    'обычной папки', 'почему это доказывает замысел', 'самый трудный фундамент',
    'зоопарк', 'мёртв', 'мертв', 'hermes', 'open webui', 'навыки агента',
    'системные инструкции', 'harness', 'фреймворк', 'семантик', 'скилл', 'промпт',
    'классическая разработка', '90 → 48', 'югснаб', 'горничн',
):
    assert forbidden not in all_text.lower(), f'Запрещённая фраза в PDF: {forbidden}'

uris = {lnk['uri'] for p in check_doc for lnk in p.get_links() if 'uri' in lnk}
assert uris == {SRC_APRIL, MAIL, TG}, uris
assert not any('github' in u.lower() for u in uris)

# Save committed 390px phone preview of Page 2
if args.phone_preview:
    args.phone_preview.parent.mkdir(parents=True, exist_ok=True)
    phone_scale = 390.0 / W
    check_doc[1].get_pixmap(matrix=fitz.Matrix(phone_scale, phone_scale)).save(args.phone_preview)

if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(check_doc, 1):
        page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0)).save(args.render_dir / f'page-{i}.png')
        phone_scale = 390.0 / W
        page.get_pixmap(matrix=fitz.Matrix(phone_scale, phone_scale)).save(args.render_dir / f'phone-{i}.png')
check_doc.close()

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, глифы и проверки пройдены')
