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
WARM_CARD = (0.937, 0.925, 0.894)   # #EFECE4
LIME = (0.863, 0.914, 0.659)        # #DCE9A8
AMBER_BG = (0.980, 0.894, 0.725)    # #FAE4B9
AMBER_TX = (0.482, 0.251, 0.039)    # #7B400A
RULE = (0.796, 0.839, 0.796)        # #CBD6CB
RULE_DARK = (0.349, 0.486, 0.424)   # #597C6C
WHITE = (1.0, 1.0, 1.0)

SRC_RCK = 'https://rcckk.ru/media/novosti/shest-let-v-dvizhenii-kak-komanda-rtsk-menyaet-kulturu-proizvoditelnosti-na-kubani/'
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


def pill(page, x, y, w, h, label, bg, fg_hex, size=8.5, bold=True):
    rect(page, x, y, w, h, fill=bg, radius=h / 2)
    text_box(page, x + 2, y + (h - size * 1.25) / 2 - 0.5, w - 4, h, label, size=size, color=fg_hex, bold=bold, lh=1.15, align='center')


def link_text(page, x, y, w, label, url, size=8.8, color_hex='#2B654E', color_rgb=GREEN):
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
    text_box(page, 38, 22, 95, 22, 'КАДО', size=13, color='#20382F', bold=True, lh=1.1)
    text_box(page, 165, 24, 240, 20, 'Для РЦК Краснодарского края', size=9.3, color='#20382F', lh=1.1, align='center')
    text_box(page, 415, 24, 142, 20, 'Предложение к обсуждению', size=8.8, color='#52665C', lh=1.1, align='right')
    line(page, 38, 52, W - 38, 52, color=RULE, width=0.7)
    # Footer
    line(page, 38, 778, W - 38, 778, color=RULE, width=0.7)
    text_box(page, 38, 787, 92, 16, 'Декабрь 2026', size=8.0, color='#52665C', lh=1.15)
    text_box(page, 138, 787, 320, 16, 'Роман Разумный, КАДО · автоматизация рабочих процессов', size=8.0, color='#52665C', lh=1.15)
    text_box(page, 495, 787, 62, 16, f'{page_num:02d} / 03', size=8.0, color='#52665C', bold=True, lh=1.15, align='right')
    link_text(page, 38, 806, 135, 'kwentin3@mail.ru', MAIL, size=8.5)
    link_text(page, 178, 806, 118, 't.me/kado_agi', TG, size=8.5)
    return page


doc = fitz.open()
doc.set_metadata({
    'title': 'КАДО для РЦК Краснодарского края — единое рабочее окно проекта',
    'author': 'КАДО',
    'subject': 'Предложение к обсуждению',
})

# ==============================================================================
# PAGE 1 — БОЛЬ, КОНТЕКСТ РЦК И ЕДИНОЕ РАБОЧЕЕ ОКНО
# ==============================================================================
p1 = new_framed_page(doc, 1)

text_box(p1, 38, 68, 519, 18, 'ЕДИНОЕ РАБОЧЕЕ ОКНО ЭКСПЕРТА РЦК', size=8.5, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 38, 86, 519, 68,
    'От зоопарка файлов —<br/>к живому экрану проекта',
    size=25.5, color='#20382F', bold=True, lh=1.18,
)
text_box(
    p1, 38, 158, 515, 48,
    'Поможем команде РЦК собирать сырые материалы с выездов в одном окне, автоматически сверять показатели по методике и уйти от ручной пересборки отчётов.',
    size=12.0, color='#20382F', lh=1.38,
)
line(p1, 38, 212, W - 38, 212, color=RULE, width=0.7)

text_box(p1, 38, 226, 519, 24, 'Что увидели в контексте РЦК Кубани', size=13.5, color='#2B654E', bold=True, lh=1.2)
text_box(
    p1, 38, 254, 519, 58,
    'Эксперты центра уже провели проекты на <b>336 предприятиях</b> края, а практика расширяется на туризм и социальную сферу. Когда команда ведёт десятки потоков в разных отраслях, цена времени каждого руководителя проекта становится критичной.',
    size=10.8, color='#20382F', lh=1.42,
)
text_box(
    p1, 38, 318, 519, 84,
    'На SIFT ваши коллеги рассказали, что ведут проекты в Excel, отметили сложности сопровождения и интерес к ИИ. По открытым материалам виден привычный «зоопарк» форматов: фото и заметки с выезда, таблицы хронометража, карты потока, планы мероприятий, презентации и отчётность. При таком наборе часы сильных экспертов легко уходят на поиск актуальной версии и ручную сверку цифр вместо работы на площадках.',
    size=10.8, color='#20382F', lh=1.42,
)
link_text(p1, 38, 408, 420, 'Источник: обзор итогов 6 лет РЦК от 06.10.2026, rcckk.ru', SRC_RCK, size=8.8)

line(p1, 38, 434, W - 38, 434, color=RULE, width=0.7)
text_box(p1, 38, 448, 519, 24, 'Принцип единого окна вместо десятка файлов', size=13.5, color='#2B654E', bold=True, lh=1.2)

cards_p1 = [
    (
        38, '01 · Сбросить сырьё',
        'Заметки и фото с площадки, скриншоты, PDF и сырые Excel просто загружаются в один проект — без ручного перебивания и вёрстки.',
    ),
    (
        215, '02 · Сверить по методике',
        'ИИ под капотом разбирает разнородные файлы, а строгое ядро считает формулы и сразу подсвечивает расхождения до разбора.',
    ),
    (
        392, '03 · Показать живой итог',
        'Вместо мёртвых таблиц — интерактивный экран проекта с динамикой и финмоделью плюс выгрузка PDF и Excel по кнопке.',
    ),
]
for x, title, body in cards_p1:
    rect(p1, x, 480, 165, 160, fill=PALE, radius=7)
    rect(p1, x + 12, 491, 36, 3, fill=GREEN, radius=1.5)
    text_box(p1, x + 12, 500, 141, 24, title, size=10.8, color='#20382F', bold=True, lh=1.2)
    text_box(p1, x + 12, 526, 141, 108, body, size=9.7, color='#20382F', lh=1.38)

rect(p1, 38, 656, W - 76, 102, fill=INK, radius=8)
text_box(p1, 56, 672, W - 112, 24, 'Эксперт занимается площадкой, а не склейкой файлов', size=13.2, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p1, 56, 700, W - 112, 48,
    'Когда меняется один замер — система сама пересчитывает динамику эффекта и показывает, какие пункты плана и отчёта нужно перепроверить. Окончательное решение всегда остаётся за экспертом РЦК.',
    size=10.3, color='#F7F6EF', lh=1.4,
)

# ==============================================================================
# PAGE 2 — ИДЕАЛЬНЫЙ МИР: ЖИВОЙ ЭКРАН ПРОЕКТА В БРАУЗЕРЕ
# ==============================================================================
p2 = new_framed_page(doc, 2)

text_box(p2, 38, 68, 519, 18, 'КАК ВЫГЛЯДИТ НОВЫЙ СПОСОБ РАБОТЫ', size=8.5, color='#2B654E', bold=True, lh=1.2)
text_box(p2, 38, 86, 519, 36, 'Один живой экран вместо пяти файлов', size=23.0, color='#20382F', bold=True, lh=1.18)
text_box(
    p2, 38, 125, 519, 24,
    'От сырых материалов с выезда до живого экрана для планёрки, «офисного дня» и защиты.',
    size=10.3, color='#52665C', lh=1.32,
)

# 3-step horizontal flow with arrows
steps_p2 = [
    (38, '1 · Сырьё с выезда', 'Фото стенда, заметки, хронометраж Excel, PDF-план — в одно окно.'),
    (217, '2 · Сборка и сверка', 'Система раскладывает факты по методике и ловит расхождения цифр.'),
    (396, '3 · Экран + выгрузка', 'Живая финмодель в браузере и готовые PDF / Excel по кнопке.'),
]
for idx, (x, title, body) in enumerate(steps_p2):
    rect(p2, x, 160, 161, 88, fill=PALE, radius=6)
    text_box(p2, x + 11, 170, 139, 20, title, size=10.2, color='#2B654E', bold=True, lh=1.2)
    text_box(p2, x + 11, 193, 139, 50, body, size=9.2, color='#20382F', lh=1.35)
    if idx < 2:
        text_box(p2, x + 162, 192, 16, 20, '→', size=13, color='#2B654E', bold=True, lh=1.0, align='center')

# CENTERPIECE: Browser UI Mockup
rect(p2, 38, 264, W - 76, 404, fill=INK, radius=9)
# Browser chrome bar (inset rounded strip so outer corners stay crisp)
rect(p2, 44, 270, W - 88, 26, fill=INK_DEEP, radius=5)
# 3 window dots
for dx, col in [(57, (0.85, 0.42, 0.36)), (68, (0.90, 0.72, 0.34)), (79, (0.45, 0.74, 0.49))]:
    shape = p2.new_shape()
    shape.draw_circle(fitz.Point(dx, 283), 3.0)
    shape.finish(color=None, fill=col)
    shape.commit()
# URL bar
rect(p2, 95, 275, 276, 16, fill=INK_CARD, radius=4)
text_box(p2, 101, 277, 264, 14, 'rck-workspace / pilot-stream · живой экран проекта', size=7.8, color='#DCE9A8', lh=1.15)
# Export buttons inside browser bar
pill(p2, 382, 274, 76, 18, 'Экспорт PDF', bg=GREEN, fg_hex='#F7F6EF', size=7.6)
pill(p2, 464, 274, 78, 18, 'Экспорт Excel', bg=LIME, fg_hex='#20382F', size=7.6)

# Inside browser: title + readiness badge
text_box(p2, 54, 306, 330, 22, 'Пилотный поток · сводка для разбора', size=13.0, color='#FFFFFF', bold=True, lh=1.15)
text_box(p2, 54, 326, 330, 16, 'Иллюстративный концепт экрана в браузере (цифры условные)', size=8.2, color='#B8C9BF', lh=1.2)
pill(p2, 408, 309, 136, 22, '11 из 12 связей сверены', bg=INK_CARD, fg_hex='#DCE9A8', size=8.2)

# Inside browser: 3 KPI Cards
kpis = [
    (54, 'ВРЕМЯ ПРОТЕКАНИЯ', '90 → 48 мин', '−47% · Excel, лист замеров № 2'),
    (220, 'ФИНМОДЕЛЬ И ЭФФЕКТ', 'Автопересчёт', 'меняете вводную — итог обновляется сразу'),
    (386, 'ГОТОВНОСТЬ К ПРОВЕРКЕ', '1 расхождение', 'подсвечено до защиты и разбора проекта'),
]
for x, label, val, sub in kpis:
    rect(p2, x, 350, 158, 86, fill=INK_CARD, radius=6)
    text_box(p2, x + 10, 359, 138, 15, label, size=7.2, color='#B8C9BF', bold=True, lh=1.15)
    val_col = '#FAE4B9' if 'расхождение' in val else '#DCE9A8'
    text_box(p2, x + 10, 376, 138, 24, val, size=14.0, color=val_col, bold=True, lh=1.15)
    text_box(p2, x + 10, 403, 138, 28, sub, size=7.8, color='#E7EEE4', lh=1.28)

# Inside browser: Traceability table
text_box(p2, 54, 450, 140, 16, 'Блок проекта', size=8.2, color='#DCE9A8', bold=True, lh=1.2)
text_box(p2, 200, 450, 235, 16, 'Откуда взяты данные (переход в исходник)', size=8.2, color='#DCE9A8', bold=True, lh=1.2)
text_box(p2, 444, 450, 100, 16, 'Статус', size=8.2, color='#DCE9A8', bold=True, lh=1.2, align='center')
line(p2, 54, 469, W - 54, 469, color=RULE_DARK, width=0.7)

table_rows = [
    (478, 'Замер этапа', 'Excel · лист хронометража № 2 + фото с выезда', 'подтверждено', LIME, '#20382F'),
    (518, 'План мероприятий', 'PDF · п. 4 не обновлён после нового замера', 'сверить связь', AMBER_BG, '#7B400A'),
    (558, 'Оценка эффекта', 'Жёсткая формула методики · живая финмодель', 'пересчитано', LIME, '#20382F'),
]
for y, col1, col2, status, bg_st, fg_st in table_rows:
    text_box(p2, 54, y + 2, 140, 22, col1, size=9.4, color='#FFFFFF', bold=True, lh=1.25)
    text_box(p2, 200, y + 2, 236, 26, col2, size=8.8, color='#E7EEE4', lh=1.25)
    pill(p2, 446, y + 1, 96, 20, status, bg=bg_st, fg_hex=fg_st, size=7.8)
    line(p2, 54, y + 32, W - 54, y + 32, color=RULE_DARK, width=0.5)

text_box(
    p2, 54, 606, W - 108, 48,
    'На планёрке или защите эксперт открывает <b>один живой экран</b>: можно покрутить сценарии эффекта, провалиться из цифры в исходный замер, а затем одной кнопкой выгрузить официальный PDF или Excel в нужной форме.',
    size=9.2, color='#DCE9A8', lh=1.38,
)

# Bottom open question card (Подсистема СР)
rect(p2, 38, 682, W - 76, 82, fill=PALE, radius=7)
rect(p2, 45, 692, 3.5, 62, fill=GREEN, radius=1.7)
text_box(p2, 58, 692, W - 108, 18, 'Открытый вопрос на встречу · Подсистема «Совместная работа»', size=10.2, color='#2B654E', bold=True, lh=1.2)
text_box(
    p2, 58, 712, W - 108, 46,
    'Как сегодня данные из рабочих Excel попадают в федеральную Подсистему «Совместная работа» — вручную или через импорт — и есть ли разрешённый штатный обмен? До проверки с вами интеграцию не обещаем: начинаем с выгрузок строго под нужные формы.',
    size=9.3, color='#20382F', lh=1.36,
)

# ==============================================================================
# PAGE 3 — ПОЧЕМУ ИИ ПОД КАПОТОМ СИЛЬНЕЕ КЛАССИЧЕСКОГО ПО + КАДО + CTA
# ==============================================================================
p3 = new_framed_page(doc, 3)

text_box(p3, 38, 68, 519, 18, 'ПОЧЕМУ ЭТОТ ПОДХОД СИЛЬНЕЕ КЛАССИЧЕСКОГО ПО', size=8.5, color='#2B654E', bold=True, lh=1.2)
text_box(p3, 38, 86, 519, 36, 'Правила как ваши СОПы — без переписки кода', size=21.5, color='#20382F', bold=True, lh=1.18)
text_box(
    p3, 38, 123, 519, 34,
    'Объединяем гибкость ИИ для разбора сырых материалов и строгость проверяемого ядра для точных цифр.',
    size=10.3, color='#52665C', lh=1.32,
)

# Two-column contrast: Classic Software vs AI-under-the-hood + Strict Core
rect(p3, 38, 160, 250, 198, fill=WARM_CARD, radius=7)
rect(p3, 52, 170, 44, 3, fill=MUTED, radius=1.5)
text_box(p3, 52, 178, 222, 22, 'Классическая разработка ПО', size=11.2, color='#52665C', bold=True, lh=1.2)
text_box(
    p3, 52, 203, 222, 148,
    '• Новая форма ФЦК или отрасль (завод → отель → соцсфера) = новое ТЗ, бюджет и месяцы работы программистов.<br/><br/>'
    '• Заметки, фото и разные таблицы приходится вручную перебивать в жёсткие поля.<br/><br/>'
    '• Логика зашита в код подрядчика — команда зависит от разработчика на каждую правку.',
    size=9.1, color='#20382F', lh=1.35,
)

rect(p3, 306, 160, 251, 198, fill=PALE, radius=7)
rect(p3, 320, 170, 44, 3, fill=GREEN, radius=1.5)
text_box(p3, 320, 178, 223, 22, 'ИИ под капотом + строгое ядро', size=11.2, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 320, 203, 223, 148,
    '• <b>Настройка на обычном русском:</b> чек-листы, шаблоны и правила описаны как ваши СОПы — обновились требования, поправили текстовое правило без переписки софта.<br/><br/>'
    '• <b>Понимает сырьё с выезда:</b> ИИ разбирает заметки, фото, PDF и разные Excel.<br/><br/>'
    '• <b>Без «фантазий» на цифрах:</b> формулы и финмодель считает строгое ядро; выводы утверждает эксперт.',
    size=9.1, color='#20382F', lh=1.33,
)

# 3 compact trust pillars
pillars = [
    (
        374, '01', 'За что отвечает КАДО',
        'Мы собираем надёжное ядро, правила проверки данных, расчётные формулы и первичную упаковку ваших методик — чтобы инструмент работал стабильно, а не рассыпался как обычный чат. В действующем корпоративном портале мы уже настроили работу с документами и шаблонами.',
    ),
    (
        444, '02', 'Безопасный старт без доступов',
        'Начинаем на одном открытом или обезличенном проекте, без интеграций и доступов к закрытым системам. Размещение, права доступа и правила обмена данными согласуем заранее.',
    ),
    (
        502, '03', 'Методика остаётся у команды РЦК',
        'Все инструкции, чек-листы и шаблоны хранятся у команды в читаемом виде; обучаем экспертов и сопровождаем запуск.',
    ),
]
for y, num, title, body in pillars:
    line(p3, 38, y - 6, W - 38, y - 6, color=RULE, width=0.6)
    text_box(p3, 38, y, 34, 24, num, size=14.0, color='#2B654E', bold=True, lh=1.15)
    text_box(p3, 76, y, 481, 20, title, size=11.2, color='#20382F', bold=True, lh=1.2)
    h_box = 48 if num == '01' else 36
    text_box(p3, 76, y + 18, 481, h_box, body, size=9.1, color='#20382F', lh=1.34)

# Verification horizons
rect(p3, 38, 560, W - 76, 92, fill=PALE, radius=7)
text_box(p3, 54, 571, W - 108, 20, 'Как проверим пользу без риска', size=11.8, color='#2B654E', bold=True, lh=1.2)
text_box(
    p3, 54, 594, W - 108, 26,
    '<b>До предложения:</b> на одном открытом или обезличенном комплекте соберём прототип экрана, проверим точность сверки и выгрузку PDF / Excel.',
    size=9.2, color='#20382F', lh=1.34,
)
text_box(
    p3, 54, 622, W - 108, 26,
    '<b>На реальном проекте:</b> сравним время от нового замера до готового комплекта и число возвратов на исправление.',
    size=9.2, color='#20382F', lh=1.34,
)

# Dark CTA box
rect(p3, 38, 664, W - 76, 98, fill=INK, radius=8)
text_box(p3, 56, 678, W - 112, 24, 'Разговор на 15–20 минут', size=14.0, color='#DCE9A8', bold=True, lh=1.2)
text_box(
    p3, 56, 705, W - 112, 48,
    'Возьмём один открытый или обезличенный проект без доступов к системам, пройдём путь от сырых замеров до живого экрана и выгрузки — и выберем один шаг для быстрой проверки.',
    size=10.3, color='#FFFFFF', lh=1.4,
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
assert 'зоопарка' in all_text and 'Подсистему' in all_text and 'СОПы' in all_text and 'Роман Разумный' in all_text
assert 'ЮГСНАБ' not in all_text and 'горничн' not in all_text.lower()
assert not any(bad in all_text.lower() for bad in ('harness', 'фреймворк', 'семантик', 'скилл', 'промпт'))

uris = {lnk['uri'] for p in check_doc for lnk in p.get_links() if 'uri' in lnk}
assert uris == {SRC_RCK, MAIL, TG}, uris
assert not any('github' in u.lower() for u in uris)

if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(check_doc, 1):
        page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0)).save(args.render_dir / f'page-{i}.png')
check_doc.close()

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, глифы и ссылки проверены')
