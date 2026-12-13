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


def pill(page, x, y, w, h, label, bg, fg_hex, size=8.6, bold=True):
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
    'title': 'КАДО для РЦК Краснодарского края — среда, которая учится у команды',
    'author': 'КАДО',
    'subject': 'Предложение к обсуждению',
})

# ==============================================================================
# PAGE 1 — СРЕДА, КОТОРАЯ УЧИТСЯ У КОМАНДЫ (ЧТО ИСЧЕЗАЕТ В ОБЫЧНОЙ ПАПКЕ)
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
    'Помощник подсказывает упущенные данные прямо на выезде, собирает расчёт под встречу по словам эксперта и сам узнаёт похожую ситуацию у коллеги.',
    size=11.8, color='#20382F', lh=1.38,
)
line(p1, 36, 210, W - 36, 210, color=RULE, width=0.7)

text_box(p1, 36, 222, 523, 24, 'Откуда этот замысел', size=14.0, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 36, 250, 523, 66,
    'На разборе проектов «Надежды» и «Юг-полимера» 7 апреля вы сформулировали сильную цель: <b>«когда лучшие практики становятся общим достоянием, мы превращаем единичные успехи в систему»</b>. На SIFT ваши коллеги добавили: обследования ведутся в Excel, проекты непросто сопровождать, и команде интересен ИИ.',
    size=10.8, color='#20382F', lh=1.42,
)
text_box(
    p1, 36, 322, 523, 62,
    'Самое ценное в опыте эксперта — не таблица, а <b>умение вовремя заметить то, что легко упустить на площадке</b>, и сразу проверить догадку расчётом. Голосовые заметки, записи планёрок и найденные приёмы анализа редко доходят до коллеги именно в момент следующего выезда.',
    size=10.8, color='#20382F', lh=1.42,
)
link_text(p1, 36, 390, 460, 'Источник: разбор проектов «Надежды» и «Юг-полимера» от 07.04.2026, rcckk.ru', SRC_APRIL, size=9.0)

line(p1, 36, 416, W - 36, 416, color=RULE, width=0.7)
text_box(p1, 36, 428, 523, 24, 'Что даёт помощник вместо обычной папки с файлами', size=13.8, color='#2B654E', bold=True, lh=1.2)

cards_p1 = [
    (
        36, '01 · Добирает данные на выезде',
        'Эксперт прикрепляет замеры, голосовую заметку или аудио планёрки. Помощник сверяет их с опытом команды и подсказывает, чего не хватает, пока ещё можно домерить.',
    ),
    (
        215, '02 · Собирает расчёт под встречу',
        'Эксперт своими словами задаёт нужное сравнение или график — и может прямо на встрече с предприятием проверить новое условие, не переделывая таблицы вручную.',
    ),
    (
        394, '03 · Подхватывает опыт команды',
        'После разбора удачный приём (без данных и записей клиента) сохраняется с условиями применения — и сам всплывает у коллеги, даже если он пропустил разбор.',
    ),
]
for x, title, body in cards_p1:
    rect(p1, x, 460, 166, 182, fill=PALE, radius=7)
    rect(p1, x + 12, 472, 38, 3.2, fill=GREEN, radius=1.6)
    text_box(p1, x + 12, 482, 142, 32, title, size=10.4, color='#20382F', bold=True, lh=1.2)
    text_box(p1, x + 12, 518, 142, 118, body, size=9.7, color='#20382F', lh=1.36)

rect(p1, 36, 656, W - 72, 104, fill=INK, radius=8)
text_box(p1, 54, 672, W - 108, 24, 'Коллеге не нужно знать, что искать — среда сама узнает случай', size=13.0, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p1, 54, 700, W - 108, 48,
    'Даже если эксперт пропустил разбор и впервые заходит в прачечную отеля, помощник вовремя подскажет проверенный приём коллег и даст живой инструмент для проверки догадки.',
    size=10.4, color='#F7F6EF', lh=1.4,
)

# ==============================================================================
# PAGE 2 — ОДНА ВЫРАЗИТЕЛЬНАЯ СЦЕНА НА ПРАЧЕЧНОЙ (КРУПНО, ПОД ТЕЛЕФОН)
# ==============================================================================
p2 = new_framed_page(doc, 2)

text_box(p2, 36, 64, 523, 18, 'ОДИН ВЫЕЗД В ПРАЧЕЧНОЙ · УЧЕБНЫЙ МАКЕТ СРЕДЫ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p2, 36, 82, 523, 34, 'За час до конца выезда: от аудио к решению', size=21.2, color='#20382F', bold=True, lh=1.16)
text_box(
    p2, 36, 118, 523, 22,
    'Контекст — прачечная гостиницы (как в «Надежде»). Реплики и цифры учебные, никому не приписаны.',
    size=9.5, color='#52665C', lh=1.28,
)

# MAIN HERO DARK PANEL — Dialogue + Single clear visual comparison (BIG phone-readable font!)
rect(p2, 36, 146, W - 72, 446, fill=INK, radius=9)

# Context attachment bar at top of dark panel
rect(p2, 44, 154, W - 88, 28, fill=INK_DEEP, radius=5)
text_box(
    p2, 54, 161, 336, 16,
    '<b>С выезда:</b> Хронометраж.xlsx · голосовая заметка · аудио планёрки',
    size=8.6, color='#DCE9A8', lh=1.15,
)
pill(p2, 404, 159, 138, 18, 'Excel с формулами ↓', bg=LIME, fg_hex='#20382F', size=8.0)

# --- DIALOGUE (3 crisp, phone-legible bubbles!) ---
# Turn 1: Expert
rect(p2, 50, 192, 462, 44, fill=INK_CARD, radius=7)
text_box(
    p2, 62, 199, 438, 34,
    '<b style="color:#DCE9A8;">Эксперт:</b> До конца выезда час. Посмотри замеры и запись планёрки — чего не хватает, чтобы понять, где задерживается бельё?',
    size=9.8, color='#FFFFFF', lh=1.32,
)

# Turn 2: Assistant (highlighted proactive catch!)
rect(p2, 72, 244, 473, 72, fill=INK_BUBBLE, radius=7)
rect(p2, 72, 254, 4, 52, fill=LIME, radius=2)
text_box(
    p2, 86, 251, 449, 62,
    '<b style="color:#DCE9A8;">Помощник:</b> На планёрке упомянули затор перед глажением, но в таблице есть только длительность глажения — <b>нет времени ожидания партии</b>. В похожем проекте коллеги мерили это отдельно. Добавить время поступления партии и вывести ожидание на график?',
    size=9.7, color='#F7F6EF', lh=1.32,
)

# Turn 3: Expert asks for on-the-fly tool
rect(p2, 50, 324, 462, 44, fill=INK_CARD, radius=7)
text_box(
    p2, 62, 331, 438, 34,
    '<b style="color:#DCE9A8;">Эксперт:</b> Да. И дай сравнить подачу раз в 3 часа и каждый час — хочу прямо на встрече с директором отеля показать, сократится ли очередь.',
    size=9.8, color='#FFFFFF', lh=1.32,
)

# --- SINGLE CLEAR VISUAL RESULT (identical units: minutes waiting; Fact vs Forecast clearly separated!) ---
rect(p2, 50, 380, 495, 200, fill=INK_DEEP, radius=7)
text_box(
    p2, 64, 390, 340, 18,
    'Ожидание партии перед глажением (минуты)',
    size=10.8, color='#FFFFFF', bold=True, lh=1.2,
)
pill(p2, 412, 389, 120, 18, 'Факт ≠ Прогноз', bg=INK_CARD, fg_hex='#DCE9A8', size=8.0)

# Bar 1: Fact from measurement
text_box(p2, 64, 418, 220, 16, '<b>Факт замера</b> · подача раз в 3 часа', size=9.3, color='#FCEDCE', lh=1.2)
text_box(p2, 440, 416, 92, 18, '<b>55 мин</b>', size=11.5, color='#FAE4B9', lh=1.15, align='right')
rect(p2, 64, 437, 468, 12, fill=INK_CARD, radius=4)
rect(p2, 64, 437, 360, 12, fill=AMBER_BAR, radius=4)

# Bar 2: Forecast from model
text_box(p2, 64, 458, 250, 16, '<b>Прогноз расчёта</b> · подача каждый час', size=9.3, color='#DCE9A8', lh=1.2)
text_box(p2, 390, 456, 142, 18, '<b>18 мин</b> (−37 мин)', size=11.5, color='#DCE9A8', lh=1.15, align='right')
rect(p2, 64, 477, 468, 12, fill=INK_CARD, radius=4)
rect(p2, 64, 477, 118, 12, fill=LIME, radius=4)

line(p2, 64, 501, 532, 501, color=RULE_DARK, width=0.6)

# Live meeting tweak + Repeat measurement automation
text_box(
    p2, 64, 510, 468, 64,
    '<b style="color:#DCE9A8;">Прямо на встрече с отелем:</b> спросили про пиковую субботу — просите <i>«добавь +30% белья»</i> и сразу видите новый прогноз, не трогая базовый замер.<br/>'
    '<b style="color:#DCE9A8;">После повторного замера:</b> загружаете новый лист — расчёт, источник цифры и Excel с формулами обновляются без ручной пересборки, а расхождение в плане подсвечивается сразу.',
    size=8.9, color='#E7EEE4', lh=1.34,
)

# --- CLOSING LOOP: HOW THE ENVIRONMENT LEARNS FROM THE TEAM ---
rect(p2, 36, 606, W - 72, 158, fill=PALE, radius=8)
rect(p2, 46, 618, 4, 134, fill=GREEN, radius=2)
text_box(p2, 60, 616, 486, 22, 'Как среда учится у команды после разбора', size=12.4, color='#2B654E', bold=True, lh=1.2)
text_box(
    p2, 60, 642, 486, 114,
    '<b>1 · Фиксирует сам приём:</b> помощник предлагает сохранить диагностическую подсказку («при обследовании прачечной проверить ожидание перед глажением и шаг подачи») вместе с условиями, когда она работает.<br/><br/>'
    '<b>2 · Данные клиента защищены:</b> эксперт сам решает, чем поделиться — аудиозаписи и цифры гостиницы остаются внутри проекта.<br/><br/>'
    '<b>3 · Узнаёт похожий случай:</b> на следующем выезде помощник сам предложит приём коллеге, а тот сможет дополнить его под свою площадку.',
    size=9.5, color='#20382F', lh=1.33,
)

# ==============================================================================
# PAGE 3 — МОСТ ОТ 15-МИНУТНОГО ПОКАЗА К БОЛЬШОМУ ЗАМЫСЛУ + ПОЧЕМУ КАДО
# ==============================================================================
p3 = new_framed_page(doc, 3)

text_box(p3, 36, 66, 523, 18, 'ПОЧЕМУ ИМЕННО КАДО И ЧТО УВИДИТЕ НА ВСТРЕЧЕ', size=8.8, color='#2B654E', bold=True, lh=1.2)
text_box(p3, 36, 84, 523, 36, 'От точных таблиц — к среде команды', size=22.5, color='#20382F', bold=True, lh=1.16)
text_box(
    p3, 36, 122, 523, 24,
    'Помощник ценен на выезде, когда опирается на строгие формулы и не заставляет вести проект дважды.',
    size=10.0, color='#52665C', lh=1.30,
)

# Two-step Bridge: 15-min working proof  -->  Ambitious team environment
rect(p3, 36, 158, 248, 188, fill=PALE, radius=7)
rect(p3, 50, 169, 44, 3.2, fill=GREEN, radius=1.6)
text_box(p3, 50, 178, 220, 22, 'Уже работает · покажем за 15 мин', size=10.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 50, 204, 220, 134,
    '<b>Подтверждённая практика КАДО:</b> сопоставляем разрозненные рабочие таблицы, находим несовпадения показателей и возвращаем чистый <b>Excel с рабочими формулами</b>.<br/><br/>'
    'К нашей встрече сами соберём живой разбор и прототип расчёта на открытых материалах РЦК по прачечной.',
    size=9.5, color='#20382F', lh=1.36,
)

text_box(p3, 285, 238, 24, 24, '→', size=16.0, color='#2B654E', bold=True, lh=1.0, align='center')

rect(p3, 311, 158, 248, 188, fill=WARM_CARD, radius=7)
rect(p3, 325, 169, 44, 3.2, fill=MUTED, radius=1.6)
text_box(p3, 325, 178, 220, 22, 'Почему это доказывает замысел', size=10.8, color='#20382F', bold=True, lh=1.2)
text_box(
    p3, 325, 204, 220, 134,
    'Точная работа с чужими таблицами и формулами — самый трудный фундамент. Поверх него безопасно строится командная среда:<br/><br/>'
    '• разбор замеров, голосовых заметок и аудио планёрок;<br/>'
    '• сборка расчёта словами эксперта под встречу;<br/>'
    '• подсказка проверенных приёмов коллегам.',
    size=9.4, color='#20382F', lh=1.34,
)

# 3 clean trust pillars
pillars = [
    (
        364, '01', 'Новые расчёты на обычном русском — без заявки разработчикам',
        'Эксперт своими словами задаёт нужный анализ или правило проверки, как привычный СОП. КАДО отвечает за точность формул, проверяемость цифр и устойчивую основу.',
    ),
    (
        434, '02', 'Привычный Excel остаётся, аудио и данные клиента защищены',
        'Проект не ведётся дважды: среда работает с вашими таблицами и возвращает готовый Excel с формулами. Записи планёрок и данные предприятий никогда не попадают в общие приёмы команды.',
    ),
    (
        504, '03', 'Методика и накопленные инструменты принадлежат РЦК',
        'Специалисты свободны в выборе приёмов; КАДО помогает привести удачные находки к общему виду и обучить команду. Вся среда и наработки остаются у центра.',
    ),
]
for y, num, title, body in pillars:
    line(p3, 36, y - 8, W - 36, y - 8, color=RULE, width=0.6)
    text_box(p3, 36, y, 34, 24, num, size=14.0, color='#2B654E', bold=True, lh=1.15)
    text_box(p3, 74, y, 485, 20, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    text_box(p3, 74, y + 19, 485, 44, body, size=9.4, color='#20382F', lh=1.35)

# Verification box
rect(p3, 36, 570, W - 72, 70, fill=PALE, radius=7)
text_box(p3, 52, 579, W - 104, 18, 'Как проверим пользу на реальном выезде', size=10.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 52, 599, W - 104, 36,
    'Выберем один поток вместе с вашим руководителем проекта и проверим: какую ручную сверку сняла среда после повторного замера и пригодился ли сохранённый приём второму эксперту.',
    size=9.4, color='#20382F', lh=1.34,
)

# Dark CTA Box — zero preparation from RCK!
rect(p3, 36, 652, W - 72, 110, fill=INK, radius=8)
text_box(p3, 54, 666, W - 108, 24, '15–20 минут без подготовки с вашей стороны', size=14.0, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p3, 54, 694, W - 108, 58,
    'Достаточно ответить «да» — сотрудникам ничего собирать не нужно. Мы сами подготовим пример на открытых материалах РЦК по прачечной, покажем живую сверку таблиц с формулами и прототип расчёта и вместе с руководителем проекта решим, на каком потоке это проверить.',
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
assert 'Надежды' in all_text and 'прачечн' in all_text.lower() and 'Excel с формулами' in all_text and 'голосовую' in all_text.lower()
for forbidden in (
    'шаблон', 'всё держится на нём', 'за минуту', 'честно разделяем',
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
        page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0)).save(args.render_dir / f'page-{i}.png')
        phone_scale = 390.0 / W
        page.get_pixmap(matrix=fitz.Matrix(phone_scale, phone_scale)).save(args.render_dir / f'phone-{i}.png')
check_doc.close()

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, глифы и запрещённые фразы проверены')
