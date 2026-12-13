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
GREEN = (0.169, 0.396, 0.306)       # #2B654E
MUTED = (0.322, 0.400, 0.361)       # #52665C
PAPER = (0.969, 0.965, 0.937)       # #F7F6EF
PALE = (0.906, 0.933, 0.894)        # #E7EEE4
WARM_CARD = (0.945, 0.933, 0.902)   # #F1EEE6
LIME = (0.863, 0.914, 0.659)        # #DCE9A8
AMBER_BG = (0.988, 0.929, 0.808)    # #FCEDCE
AMBER_DARK = (0.290, 0.235, 0.145)  # #4A3C25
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


def text_box(page, x, y, w, h, markup, size=11, color='#20382F', bold=False, lh=1.36, align='left'):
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
    'title': 'КАДО для РЦК Краснодарского края — как находка одного эксперта помогает всей команде',
    'author': 'КАДО',
    'subject': 'Предложение к обсуждению',
})

# ==============================================================================
# PAGE 1 — СВЯЗКА «ОДИН ПРОЕКТ → ВСЯ КОМАНДА»
# ==============================================================================
p1 = new_framed_page(doc, 1)

text_box(p1, 36, 68, 523, 18, 'ОТ ЕДИНИЧНЫХ УСПЕХОВ — К ОБЩИМ ИНСТРУМЕНТАМ КОМАНДЫ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 36, 88, 523, 66,
    'Находка одного эксперта<br/>работает на всю команду',
    size=25.5, color='#20382F', bold=True, lh=1.16,
)
text_box(
    p1, 36, 158, 520, 48,
    'Поможем сделать расчёт на текущем проекте живым и проверяемым — и сразу превращать удачный приём в чистый шаблон для коллег.',
    size=12.0, color='#20382F', lh=1.38,
)
line(p1, 36, 212, W - 36, 212, color=RULE, width=0.7)

text_box(p1, 36, 224, 523, 24, 'Откуда эта идея', size=14.0, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 36, 252, 523, 64,
    'На разборе проектов «Надежды» и «Юг-полимера» 7 апреля прозвучала точная цель РЦК: <b>«когда лучшие практики становятся общим достоянием, мы превращаем единичные успехи в систему»</b>. На SIFT ваши коллеги добавили практическую деталь: обследования ведутся в Excel, проекты непросто сопровождать, и команде интересен ИИ.',
    size=10.8, color='#20382F', lh=1.42,
)
text_box(
    p1, 36, 324, 523, 62,
    'Сегодня сильные расчёты и приёмы часто живут в рабочих файлах конкретного эксперта. Пока он ведёт проект — всё держится на нём. Если он в отпуске или на другом предприятии, коллеге приходится собирать расчёт почти с нуля.',
    size=10.8, color='#20382F', lh=1.42,
)
link_text(p1, 36, 392, 460, 'Источник: разбор проектов «Надежды» и «Юг-полимера» от 07.04.2026, rcckk.ru', SRC_APRIL, size=9.0)

line(p1, 36, 418, W - 36, 418, color=RULE, width=0.7)
text_box(p1, 36, 430, 523, 24, 'Как один проект помогает следующему', size=14.0, color='#2B654E', bold=True, lh=1.2)

cards_p1 = [
    (
        36, '01 · Сегодня на проекте',
        'Замеры из Excel и заметки сходятся в живой расчёт. Меняете условие на встрече — эффект пересчитывается сразу, виден источник каждой цифры.',
    ),
    (
        215, '02 · После разбора',
        'Помощник сам убирает данные предприятия и готовит чистый шаблон с памяткой. Автор проверяет и решает, чем делиться — без «второй смены».',
    ),
    (
        394, '03 · Следующий выезд',
        'Коллега берётся за похожую задачу, даже не зная о шаблоне. Помощник сам предлагает его по ходу работы и объясняет, что подстроить.',
    ),
]
for x, title, body in cards_p1:
    rect(p1, x, 462, 166, 178, fill=PALE, radius=7)
    rect(p1, x + 12, 474, 38, 3.2, fill=GREEN, radius=1.6)
    text_box(p1, x + 12, 484, 142, 24, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    text_box(p1, x + 12, 512, 142, 120, body, size=10.0, color='#20382F', lh=1.38)

rect(p1, 36, 656, W - 72, 104, fill=INK, radius=8)
text_box(p1, 54, 672, W - 108, 24, 'На следующее утро после разбора находка уже работает на команду', size=13.0, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p1, 54, 700, W - 108, 48,
    'Если лучший эксперт завтра уходит в отпуск, его проверенный расчёт остаётся в руках коллег — без звонка автору, без передачи чужих данных и без новой заявки разработчику.',
    size=10.5, color='#F7F6EF', lh=1.4,
)

# ==============================================================================
# PAGE 2 — «ПОСМОТРИ ВТОРУЮ СТРАНИЦУ»: ЖИВОЙ ЭКРАН ПРАЧЕЧНОЙ + ПЕРЕДАЧА КОЛЛЕГЕ
# ==============================================================================
p2 = new_framed_page(doc, 2)

text_box(p2, 36, 66, 523, 18, 'КАК ЭТО ВЫГЛЯДИТ ДЛЯ ЭКСПЕРТА · УЧЕБНЫЙ МАКЕТ СРЕДЫ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p2, 36, 84, 523, 36, 'Прачечная гостиницы: от замера до шаблона', size=21.8, color='#20382F', bold=True, lh=1.18)
text_box(
    p2, 36, 122, 523, 24,
    'Контекст — прачечная гостиницы (как в «Надежде»). Цифры и расхождения учебные, никому не приписаны.',
    size=9.6, color='#52665C', lh=1.30,
)

# MAIN VISUAL: Large phone-legible Live Browser Screen Mockup
rect(p2, 36, 158, W - 72, 412, fill=INK, radius=9)
# Browser chrome bar
rect(p2, 43, 165, W - 86, 28, fill=INK_DEEP, radius=5)
for dx, col in [(56, (0.85, 0.42, 0.36)), (67, (0.90, 0.72, 0.34)), (78, (0.45, 0.74, 0.49))]:
    shape = p2.new_shape()
    shape.draw_circle(fitz.Point(dx, 179), 3.1)
    shape.finish(color=None, fill=col)
    shape.commit()
rect(p2, 92, 170, 210, 18, fill=INK_CARD, radius=4)
text_box(p2, 98, 173, 198, 14, 'Поток: прачечная · живой расчёт', size=8.4, color='#DCE9A8', lh=1.15)
# Export pills — answer to "не придётся ли вести проект дважды?"
pill(p2, 310, 170, 142, 18, 'Выгрузить Excel с формулами', bg=LIME, fg_hex='#20382F', size=7.9)
pill(p2, 458, 170, 86, 18, 'Отчёт в PDF', bg=GREEN, fg_hex='#F7F6EF', size=7.9)

# Scene A (Left) & Scene B (Right) — BIG, CLEAR, READABLE ON PHONE!
# Scene A: Interactive calculation on meeting + "Откуда цифра?"
rect(p2, 50, 206, 250, 266, fill=INK_CARD, radius=7)
text_box(p2, 62, 216, 226, 16, '1 · НА ВСТРЕЧЕ: ЖИВОЙ РАСЧЁТ', size=8.2, color='#DCE9A8', bold=True, lh=1.15)
text_box(p2, 62, 234, 226, 30, 'Меняете условие — сразу видите новый эффект', size=11.0, color='#FFFFFF', bold=True, lh=1.22)
# Interactive condition toggle box
rect(p2, 62, 270, 226, 44, fill=INK_DEEP, radius=5)
text_box(p2, 70, 275, 210, 14, 'Условие подачи партий (клик на разборе):', size=8.0, color='#B8C9BF', lh=1.15)
text_box(p2, 70, 291, 210, 18, '2 смены  →  <b>3 волны без простоя катка</b>', size=9.2, color='#DCE9A8', lh=1.2)
# Big readable metrics
text_box(p2, 62, 323, 110, 14, 'ЦИКЛ ПАРТИИ', size=7.8, color='#B8C9BF', bold=True, lh=1.1)
text_box(p2, 62, 338, 120, 26, '185 → 124 мин', size=13.5, color='#DCE9A8', bold=True, lh=1.15)
text_box(p2, 186, 323, 102, 14, 'ЗАГРУЗКА ЛИНИИ', size=7.8, color='#B8C9BF', bold=True, lh=1.1)
text_box(p2, 186, 338, 102, 26, '+21 п.п.', size=13.5, color='#DCE9A8', bold=True, lh=1.15)
line(p2, 62, 372, 288, 372, color=RULE_DARK, width=0.6)
# Explicit answer to "Откуда эта цифра?"
text_box(p2, 62, 381, 226, 16, 'Вопрос на защите: «Откуда эта цифра?»', size=8.6, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p2, 62, 399, 226, 66,
    'Клик открывает исходник: <b>Хронометраж.xlsx (лист 2, замер № 2)</b> и формулу расчёта. Не нужно искать файл в папках и считать заново.',
    size=8.9, color='#F7F6EF', lh=1.32,
)

# Scene B (Right): After repeat measurement — highlighted alert!
rect(p2, 312, 206, 233, 266, fill=AMBER_DARK, radius=7)
rect(p2, 324, 214, 48, 3.2, fill=AMBER_BAR, radius=1.6)
text_box(p2, 324, 223, 209, 16, '2 · ПОСЛЕ ПОВТОРНОГО ЗАМЕРА', size=8.2, color='#FAE4B9', bold=True, lh=1.15)
text_box(p2, 324, 241, 209, 32, 'Подсвечено расхождение до защиты', size=11.0, color='#FFFFFF', bold=True, lh=1.22)
rect(p2, 324, 278, 209, 64, fill=INK_DEEP, radius=5)
text_box(
    p2, 333, 286, 191, 52,
    '<b>Что изменилось:</b> замер № 2 сократил сортировку, но в <b>Плане мероприятий (п. 3)</b> и в карточке осталась старая цифра.',
    size=9.0, color='#FCEDCE', lh=1.34,
)
text_box(p2, 324, 354, 209, 16, 'Что делает эксперт в 2 клика:', size=8.6, color='#FAE4B9', bold=True, lh=1.2)
text_box(
    p2, 324, 372, 209, 92,
    '• Открывает исходный лист замера и проверяет формулу.<br/>'
    '• Обновляет п. 3 плана — итог и Excel пересчитываются автоматически.<br/>'
    '• Окончательное решение всегда за экспертом.',
    size=8.9, color='#F7F6EF', lh=1.36,
)

# Bottom action bar inside browser: Save as team template!
rect(p2, 50, 484, 495, 72, fill=INK_DEEP, radius=7)
pill(p2, 62, 497, 178, 26, 'Сохранить шаблон для команды', bg=LIME, fg_hex='#20382F', size=8.7)
text_box(p2, 62, 529, 178, 22, 'Без данных гостиницы · автор решает сам', size=7.8, color='#B8C9BF', lh=1.2, align='center')
text_box(
    p2, 254, 494, 280, 56,
    '<b>После разбора:</b> помощник сам очищает расчёт от данных клиента и пишет памятку, когда он подходит. Эксперт тратит минуту на проверку — без «второй смены».',
    size=9.1, color='#F7F6EF', lh=1.35,
)

# BELOW MOCKUP: Act 3 — Next site visit by a colleague!
rect(p2, 36, 584, W - 72, 180, fill=PALE, radius=8)
rect(p2, 46, 596, 4, 156, fill=GREEN, radius=2)
text_box(p2, 60, 594, 486, 20, '3 · На следующем выезде: коллега даже не искал этот шаблон', size=12.0, color='#2B654E', bold=True, lh=1.2)
text_box(
    p2, 60, 618, 486, 44,
    'Другой эксперт впервые заходит в прачечную нового отеля и загружает первичные заметки. Помощник <b>сам предлагает</b> сохранённый расчёт коллеги по ходу работы — не нужно знать, что такой файл вообще существует.',
    size=10.0, color='#20382F', lh=1.36,
)
# Two crisp mini-boxes answering "Как я пойму, подходит ли мне чужой расчёт?"
rect(p2, 60, 672, 236, 76, fill=WHITE, radius=6)
text_box(p2, 70, 680, 216, 16, 'Чем случаи похожи', size=9.2, color='#2B654E', bold=True, lh=1.2)
text_box(p2, 70, 698, 216, 46, 'Похожий поток: ручная сортировка, ожидание катка и пиковая выдача к заезду.', size=9.0, color='#20382F', lh=1.32)

rect(p2, 308, 672, 238, 76, fill=WHITE, radius=6)
text_box(p2, 318, 680, 218, 16, 'Что придётся поменять', size=9.2, color='#2B654E', bold=True, lh=1.2)
text_box(p2, 318, 698, 218, 46, 'Другое число номеров, график смен и мощность машин — коллега адаптирует расчёт и может вернуть улучшение команде.', size=9.0, color='#20382F', lh=1.32)

# ==============================================================================
# PAGE 3 — ПОЧЕМУ КАДО · ЧТО ПОКАЖЕМ СЕЙЧАС VS ЧТО СОБЕРЁМ ВМЕСТЕ · СТАРТ БЕЗ ПОДГОТОВКИ
# ==============================================================================
p3 = new_framed_page(doc, 3)

text_box(p3, 36, 66, 523, 18, 'ПОЧЕМУ ИМЕННО КАДО И ЧТО УВИДИТЕ НА ВСТРЕЧЕ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p3, 36, 84, 523, 36, 'Сначала покажем вживую — потом решим', size=22.0, color='#20382F', bold=True, lh=1.18)
text_box(
    p3, 36, 122, 523, 28,
    'Честно разделяем то, что уже работает и готово к показу за 15 минут, и будущую среду команды.',
    size=10.2, color='#52665C', lh=1.32,
)

# Two-column honest separation: Ready to show now vs Future environment we build together
rect(p3, 36, 158, 255, 178, fill=PALE, radius=7)
rect(p3, 50, 169, 44, 3.2, fill=GREEN, radius=1.6)
text_box(p3, 50, 178, 227, 22, 'Уже работает · покажем на встрече', size=11.0, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 50, 204, 227, 124,
    '<b>Подтверждённый опыт КАДО:</b> сопоставляем несколько рабочих таблиц, находим несовпадения показателей и возвращаем готовый <b>Excel с формулами</b>.<br/><br/>'
    'К нашей встрече сами соберём живой пример на открытых материалах РЦК по прачечной — без единого файла с вашей стороны.',
    size=9.5, color='#20382F', lh=1.36,
)

rect(p3, 304, 158, 255, 178, fill=WARM_CARD, radius=7)
rect(p3, 318, 169, 44, 3.2, fill=MUTED, radius=1.6)
text_box(p3, 318, 178, 227, 22, 'Будущая среда · соберём по шагам', size=11.0, color='#20382F', bold=True, lh=1.2)
text_box(
    p3, 318, 204, 227, 124,
    '• Интерактивный расчёт по проекту с проверкой связей после повторных замеров.<br/><br/>'
    '• Очистка удачного приёма от данных предприятия в один клик.<br/><br/>'
    '• Подсказка подходящего шаблона коллегам на следующих выездах.',
    size=9.5, color='#20382F', lh=1.36,
)

# 3 clean trust pillars (with plain-Russian configuration superpower embedded concisely!)
pillars = [
    (
        354, '01', 'Правила на обычном русском — без очереди к разработчикам',
        'Шаблоны, проверки и описания расчётов хранятся на понятном русском языке, как привычные СОПы. Эксперт уточняет их сам, а КАДО настраивает проверяемые формулы и общую рабочую основу.',
    ),
    (
        426, '02', 'Привычные таблицы сохраняются — проект не ведётся дважды',
        'Эксперты свободны в выборе приёмов. Среда принимает рабочие Excel и возвращает Excel с формулами и PDF; данные предприятия никогда не уходят в общие шаблоны команды.',
    ),
    (
        498, '03', 'Методика и инструменты остаются у РЦК',
        'КАДО помогает привести удачные находки к общему виду, проверить расчёты и обучить команду. Все наработки, шаблоны и база знаний принадлежат центру.',
    ),
]
for y, num, title, body in pillars:
    line(p3, 36, y - 8, W - 36, y - 8, color=RULE, width=0.6)
    text_box(p3, 36, y, 34, 24, num, size=14.0, color='#2B654E', bold=True, lh=1.15)
    text_box(p3, 74, y, 485, 20, title, size=11.0, color='#20382F', bold=True, lh=1.2)
    text_box(p3, 74, y + 20, 485, 44, body, size=9.5, color='#20382F', lh=1.36)

# Honest verification bar
rect(p3, 36, 568, W - 72, 74, fill=PALE, radius=7)
text_box(p3, 52, 578, W - 104, 18, 'Как проверим пользу на реальном проекте', size=11.0, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 52, 598, W - 104, 38,
    'Выберем один поток вместе с вашим руководителем проекта и сравним: сколько ручной сверки ушло после повторного замера и смог ли второй эксперт применить шаблон без звонка автору.',
    size=9.5, color='#20382F', lh=1.35,
)

# Dark CTA Box — zero homework for the director!
rect(p3, 36, 654, W - 72, 108, fill=INK, radius=8)
text_box(p3, 54, 668, W - 108, 24, '15–20 минут без подготовки с вашей стороны', size=14.0, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p3, 54, 696, W - 108, 56,
    'Достаточно ответить «да» — ничего поручать сотрудникам не нужно. Мы сами подготовим пример на открытых материалах РЦК по прачечной, покажем живую сверку таблиц и прототип расчёта и вместе решим, на каком проекте это проверить.',
    size=10.3, color='#FFFFFF', lh=1.38,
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
assert 'Надежды' in all_text and 'прачечн' in all_text.lower() and 'Excel с формулами' in all_text and 'Роман Разумный' in all_text
for forbidden in (
    'зоопарк', 'мёртвых', 'мертвых', 'hermes', 'open webui', 'навыки агента',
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
        # Full crisp desktop render (2x)
        page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0)).save(args.render_dir / f'page-{i}.png')
        # Phone-width simulation (~390px wide) to inspect mobile readability!
        phone_scale = 390.0 / W
        page.get_pixmap(matrix=fitz.Matrix(phone_scale, phone_scale)).save(args.render_dir / f'phone-{i}.png')
check_doc.close()

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, глифы и запрещённые фразы проверены')
