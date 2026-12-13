"""Сборка трёх страниц предложения и превью. Python 3, PyMuPDF, fonttools, pypdf."""
from pathlib import Path
import argparse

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


SRC_APRIL = 'https://rcckk.ru/media/novosti/v-regionalnom-tsentre-kompetentsiy-podveli-itogi-proektov-i-obsudili-voprosy-effektivnosti-vzaimodey/'
MAIL = 'mailto:kwentin3@mail.ru'
TG = 'https://t.me/kado_agi'
DEMO = 'https://kwentin3.github.io/rck-kuban/'


W, H = 595.28, 841.89
PAPER, INK, MUTED, LINE = 'F8F7F0', '16392F', '446157', 'C4D1C6'
GREEN, MINT, LIME, WHITE = '23654D', 'E5EFE4', 'DDF2A5', 'FFFFFF'
DARK, FAINT = '123A31', 'C1D9C9'
FONTS = {'reg': fitz.Font(fontfile=str(FONT_REG)), 'bold': fitz.Font(fontfile=str(FONT_BOLD))}
doc = fitz.open()
doc.set_metadata({
    'title': 'КАДО для РЦК Краснодарского края — среда, которая учится у вашей команды',
    'author': 'КАДО · Роман Разумный',
    'subject': 'Предложение к обсуждению',
})


def color(value):
    return tuple(byte / 255 for byte in bytes.fromhex(value))


def box(x, y, w, h, fill, radius=0):
    assert 0 <= x < x + w <= W and 0 <= y < y + h <= H
    page.draw_rect((x, y, x+w, y+h), color=None, fill=color(fill),
                   radius=min(radius / min(w, h), 0.5) if radius else None)


def line(x1, y1, x2, y2, ink=LINE, width=.8):
    page.draw_line((x1, y1), (x2, y2), color=color(ink), width=width)


def text(x, y, content, size, ink=INK, bold=False, *, width=None, align='left', leading=None):
    """Place explicit lines by baseline and reject overflow instead of scaling text."""
    name = 'bold' if bold else 'reg'
    font = FONTS[name]
    for row, value in enumerate(content.splitlines()):
        missing = {c for c in value if ord(c) not in CMAP[name]}
        assert not missing, f'Нет символов {missing} в шрифте {font.name}'
        length = font.text_length(value, fontsize=size)
        if width is not None and length > width + 0.1:
            raise ValueError(f'Стр. {page.number+1}, строка {y}: {length:.1f} > {width}: {value}')
        left = x - length * {'left': 0, 'right': 1, 'center': .5}[align]
        base = y + row * (leading or 1.32 * size)
        assert 0 < left <= left+length < W and 0 < base-size < base < H
        page.insert_text((left, base), value, fontname=name, fontsize=size, color=color(ink))
    return length


def link(x, base, label, uri, size=10, ink=GREEN):
    w = text(x, base, label, size, ink)
    line(x, base+2.8, x+w, base+2.8, ink, .55)
    page.insert_link({'kind': fitz.LINK_URI, 'from': fitz.Rect(x, base-size, x+w, base+5), 'uri': uri})


def frame(num):
    global page
    page = doc.new_page(width=W, height=H)
    page.insert_font(fontname='reg', fontfile=str(FONT_REG))
    page.insert_font(fontname='bold', fontfile=str(FONT_BOLD))
    box(0, 0, W, H, PAPER)
    for i, h in enumerate((6, 11, 16)):
        box(33 + i*5.8, 35-h, 3.9, h, GREEN, 1.4)
    text(54, 35, 'КАДО', 15.2, INK, True)
    text(562, 34, 'Для РЦК Краснодарского края', 11.4, MUTED, align='right')
    line(33, 49, 562, 49)
    line(33, 789, 562, 789)
    text(33, 813, 'Роман Разумный', 10.3, INK, True)
    link(153, 813, 'kwentin3@mail.ru', MAIL, 10.3)
    link(277, 813, 't.me/kado_agi', TG, 10.3)
    text(562, 813, f'0{num}  /  03', 10.6, MUTED, True, align='right')


def attachment(x, y, label, *, audio=False):
    """Attachment shown directly in the expert's message."""
    size = 10.8
    w = FONTS['reg'].text_length(label, fontsize=size) + 36
    fg, bg = INK, 'CFDFD3'
    box(x, y, w, 22, bg, 5)
    if audio:
        for i, h in enumerate((4, 9, 12, 6, 8)):
            line(x+8+i*2.5, y+11-h/2, x+8+i*2.5, y+11+h/2, fg, 1.35)
    else:
        page.draw_rect((x+8, y+6, x+19, y+16), color=color(fg), width=.85)
        line(x+8, y+9.5, x+19, y+9.5, fg)
        line(x+12, y+6, x+12, y+16, fg)
    text(x+25, y+15, label, size, fg)
    return x+w+7


# 1. A familiar task, then the wider benefit for the centre.
frame(1)
text(33, 81, 'РАБОЧАЯ СРЕДА С ИИ ДЛЯ ЭКСПЕРТОВ РЦК', 11, GREEN, True)
text(31, 130, 'Среда, которая учится\nу вашей команды', 38.5, INK, True, width=530, leading=45)
text(33, 217,
     'Эксперт создаёт инструмент под свою задачу прямо в чате.\n'
     'На другом выезде помощник предложит его коллеге,\n'
     'даже если он не знает, что искать.',
     16.4, GREEN, width=530, leading=22.5)

line(33, 291, 562, 291)
text(33, 329, 'Завтра разбор. Сегодня пришли новые замеры.', 20.2, INK, True, width=530)
text(33, 361,
     'Фото и голосовые заметки в телефоне, хронометраж\n'
     'в Excel, план мероприятий в PDF. Чтобы найти устаревшие\n'
     'цифры, эксперт прикрепляет материалы к чату проекта.',
     15, width=529, leading=21)

box(33, 426, 529, 159, DARK, 14)
text(51, 452, 'ЧАТ ПРОЕКТА    /    ЭСКИЗ', 10.2, FAINT, True)
text(51, 481, 'Обнови расчёт и сверь его с планом мероприятий.', 16.1, WHITE, True, width=494)
line(51, 498, 544, 498, '477064')
text(51, 525, 'Помощник', 11.5, LIME, True)
text(51, 549,
     'Расчёт обновил. В пункте 3 плана осталось прежнее время\n'
     'ожидания. Показать этот пункт и новый замер рядом?',
     15.3, WHITE, width=492, leading=20)

text(33, 631, 'А если коллега пропустил разбор?', 21.2, INK, True, width=529)
text(33, 664,
     'На разборе проектов «Надежды» и «Юг-полимера» Ирина\n'
     'Безсмельницына говорила о том, как лучшие практики\n'
     'становятся общим достоянием. Мы предлагаем передавать\n'
     'вместе с опытом сам инструмент для проверки гипотезы.',
     15, width=529, leading=21)
link(33, 762, 'Разбор проектов РЦК, 7 апреля 2026 года', SRC_APRIL, 10.8)
text(562, 762, 'Пример на следующей странице', 11.1, GREEN, True, align='right')

# 2. The comparison is an answer in the conversation. Both samples are illustrative.
frame(2)
text(32, 84, 'Помог новый график или белья стало меньше?', 20.8, INK, True, width=531)
text(33, 109, 'Эскиз чата по мотивам проекта РЦК в «Надежде». Данные учебные.', 12.5, MUTED)

box(27, 125, 541, 650, DARK, 15)
text(45, 152, 'Прачечная отеля', 14, WHITE, True)
text(548, 152, 'До отъезда один час', 12.2, LIME, True, align='right')
line(45, 163, 548, 163, '497063')

box(79, 176, 472, 93, MINT, 10)
text(93, 202, 'Эксперт', 11.4, GREEN, True)
x = attachment(164, 186, 'Хронометраж.xlsx')
attachment(x, 186, 'Запись планёрки', audio=True)
text(93, 232,
     'В отеле изменили график подачи белья. Посмотри\n'
     'замеры и запись. Что ещё проверить до отъезда?',
     15.6, INK, width=448, leading=21)

text(45, 293, 'Помощник', 11.6, LIME, True)
text(45, 317,
     'На планёрке говорят, что очередь стала короче. В Excel\n'
     'время глажения есть. А сколько бельё ждало в очереди?\n'
     'Коллеги брали из журнала время приёма каждой партии\n'
     'и начала глажения. Успеете взять журнал?',
     15.4, WHITE, width=500, leading=20)

box(79, 395, 472, 93, MINT, 10)
text(93, 421, 'Эксперт', 11.4, GREEN, True)
x = attachment(164, 405, 'Журнал.xlsx')
attachment(x, 405, 'Весовая ведомость.xlsx')
text(93, 451,
     'А вдруг белья просто стало меньше? Собери график\n'
     'до и после. Добавь фильтр по весу белья за смену.',
     15.5, INK, width=448, leading=21)

box(44, 504, 507, 192, WHITE, 11)
text(59, 530, 'Ожидание перед глажением', 15.5, INK, True)
text(536, 529, 'Среднее за смену', 11.3, MUTED, align='right')
line(59, 542, 536, 542)
for left, label, before, after, accent in (
    (59, 'Все смены', 50, 30, GREEN),
    (310, '400–450 кг за смену', 50, 48, GREEN),
):
    if left > 295:
        box(left-5, 547, 186, 23, MINT, 5)
        line(left+163, 557, left+167, 561, GREEN, 1.2)
        line(left+167, 561, left+171, 557, GREEN, 1.2)
    text(left, 564, label, 13.3, INK, True, width=161)
    for row, (key, value, fill) in enumerate([('До', before, 'A7C6B9'), ('После', after, accent)]):
        base = 588 + 23*row
        text(left, base, key, 11.9, MUTED)
        box(left+45, base-10, 2.25*value, 10, fill, 2)
        text(left+220, base, f'{value} мин', 13, INK, True, align='right')
line(295, 553, 295, 616, LINE)
text(59, 643, 'Все смены — разница 20 минут. При той же загрузке — 2.', 14.6, GREEN, True, width=476)
box(52, 653, 491, 36, GREEN, 7)
text(297.5, 677, 'Попробовать самому и продолжить чат', 15.2, WHITE, True,
     align='center', width=469)
page.insert_link({'kind': fitz.LINK_URI, 'from': fitz.Rect(52, 653, 543, 689), 'uri': DEMO})
box(79, 711, 472, 50, LIME, 9)
text(93, 731, 'Проверим ещё несколько смен. А для коллег сохрани\nоба графика рядом, чтобы сразу видели разницу.',
     14.4, INK, width=444, leading=19)

# 3. The next expert can adapt the tool without receiving the first hotel's data.
frame(3)
text(33, 81, 'МЕСЯЦ СПУСТЯ   /   ДРУГОЙ ОТЕЛЬ', 11.1, GREEN, True)
text(32, 123, 'Коллега уже на шаг впереди', 31, INK, True, width=532)
text(33, 161,
     'Помощник подготовил версию для команды. Эксперт\n'
     'проверил расчёт и открыл к нему доступ коллегам.\n'
     'Записи и цифры отеля остались в первом проекте.',
     15.6, INK, width=529, leading=21)
box(33, 226, 529, 184, DARK, 14)
text(51, 252, 'Помощник', 11.5, LIME, True)
text(544, 252, 'Новый проект    /    Загружен хронометраж', 10.6, FAINT, align='right')
text(51, 280,
     'У коллег есть инструмент для сравнения смен\n'
     'с похожей загрузкой. Возьмите весовую ведомость,\n'
     'пока вы в отеле. Применить расчёт к вашим замерам?',
     15.8, WHITE, width=494, leading=21.5)
box(74, 341, 470, 54, MINT, 9)
text(88, 363, 'Да. И покажи дневные и ночные смены отдельно.\nУ нас ночью работает только один каток.',
     15, INK, width=444, leading=20)

text(33, 451, 'Что берёт на себя КАДО', 21, INK, True)
text(33, 481,
     'Мы уже настроили работу с документами в корпоративном\n'
     'ИИ-портале. Сверяем таблицы, находим расхождения\n'
     'и возвращаем файл Excel с проверяемыми формулами.',
     15.2, width=529, leading=20.6)
text(33, 559,
     'Предлагаем развернуть среду на вашей инфраструктуре,\n'
     'настроить её по методикам РЦК и научить экспертов\n'
     'создавать инструменты в чате. Они останутся у центра,\n'
     'а команда сможет сама уточнять правила расчёта.',
     15.2, width=529, leading=20.6)

box(33, 650, 529, 122, LIME, 12)
text(51, 682, '15–20 минут без подготовки с вашей стороны', 18.3, INK, True, width=493)
text(51, 710,
     'Покажем, как сверяем журнал и весовую ведомость.\n'
     'Вместе с вашим экспертом проверим вывод на графике\n'
     'и выберем задачу для его следующего выезда.',
     14.9, INK, width=495, leading=20)

doc[0].insert_link({'kind': fitz.LINK_GOTO, 'from': fitz.Rect(365, 744, 566, 773),
                    'page': 1, 'to': fitz.Point(0, 0)})
doc.subset_fonts()
doc.save(str(args.output), garbage=4, deflate=True, no_new_id=True)
doc.close()

# Automated verification
reader = PdfReader(args.output)
assert len(reader.pages) == 3, f'Ожидалось 3 страницы, получено {len(reader.pages)}'
for i, page in enumerate(reader.pages, 1):
    assert abs(float(page.mediabox.width) - W) < 0.5 and abs(float(page.mediabox.height) - H) < 0.5, i

check_doc = fitz.open(args.output)
all_text = '\n'.join(p.get_text() for p in check_doc)
assert '\x00' not in all_text and '\ufffd' not in all_text, 'Обнаружены битые глифы в PDF'
uris = {lnk['uri'] for p in check_doc for lnk in p.get_links() if 'uri' in lnk}
assert uris == {SRC_APRIL, MAIL, TG, DEMO}, uris
assert any(a.get('uri') == DEMO for a in check_doc[1].get_links())
for page in check_doc:
    assert page.get_text().strip()
    assert {MAIL, TG} <= {a.get('uri') for a in page.get_links()}
assert any(a.get('page') == 1 for a in check_doc[0].get_links())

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

print(f'OK: {len(reader.pages)} страницы A4, {args.output.stat().st_size} байт, шрифт={FONT_REG.name}, размеры, текст и ссылки проверены')

