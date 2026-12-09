from pathlib import Path
import argparse
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from pypdf import PdfReader
import fitz

ap = argparse.ArgumentParser()
ap.add_argument('--output', type=Path, default=Path(__file__).with_name('KADO-RCK.pdf'))
ap.add_argument('--render-dir', type=Path)
args = ap.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)
pdfmetrics.registerFont(TTFont('Noto', '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'))
pdfmetrics.registerFont(TTFont('NotoBold', '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'))
pdfmetrics.registerFontFamily('Noto', normal='Noto', bold='NotoBold')
W, H = 960, 540
INK = '#20382F'
MUTED = '#52665C'
GREEN = '#2B654E'
PAPER = '#F7F6EF'
PALE = '#E7EEE4'
LIME = '#DCE9A8'
SOCHI = 'https://rcckk.ru/luchshie-praktiki/sochi-park-otel-tipovye-resheniya-dlya-povysheniya-proizvoditelnosti-uborki-nomerov-za-schet-optimiz/'
KURGAN = 'https://rcckk.ru/media/novosti/kurganinskiy-kombinat-prodolzhaet-optimizirovat-protsess-razgruzki-sakharnoy-svekly/'
MAIL = 'mailto:kwentin3@mail.ru'
TG = 'https://t.me/kado_agi'
c = canvas.Canvas(str(args.output), pagesize=(W, H))
c.setTitle('КАДО × РЦК. Опыт команды в следующих проектах')
c.setAuthor('КАДО')
c.setSubject('Предложение о сотрудничестве для обсуждения')

def rect(x, top, width, height, color):
    c.setFillColor(HexColor(color))
    c.rect(x, H-top-height, width, height, stroke=0, fill=1)

def text(value, x, top, width, size=20, color=INK, bold=False, leading=None):
    style = ParagraphStyle('p', fontName='NotoBold' if bold else 'Noto', fontSize=size,
                           leading=leading or size*1.28, textColor=HexColor(color))
    p = Paragraph(value, style)
    _, height = p.wrap(width, H)
    assert top+height < H-8, (value, top, height)
    p.drawOn(c, x, H-top-height)
    return top+height

def line(y, color='#CED7CE'):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(.7)
    c.line(48, H-y, 912, H-y)

def link(label, url, x, top, width, size=12, color=GREEN):
    end = text(label, x, top, width, size, color)
    underline_width = min(pdfmetrics.stringWidth(label, 'Noto', size), width)
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(.8)
    c.line(x, H-end+2, x+underline_width, H-end+2)
    c.linkURL(url, (x, H-end-2, x+underline_width, H-top+2), relative=0, thickness=0)

def header(page, dark=False):
    fg = PAPER if dark else INK
    rect(0, 0, W, H, INK if dark else PAPER)
    text('КАДО', 48, 25, 150, 14, fg, True)
    text('Для команды РЦК Краснодарского края', 555, 27, 357, 11, fg)
    text('Предложение для обсуждения • 9 декабря 2026', 48, 511, 660, 10, LIME if dark else MUTED)
    text(f'{page} / 6', 866, 511, 55, 10, LIME if dark else MUTED)

header(1, True)
text('Как использовать опыт РЦК<br/>в следующих проектах', 48, 89, 870, 40, PAPER, True, 48)
text('Предлагаем соединить ваши методики повышения<br/>производительности с нашей практикой автоматизации.', 48, 220, 864, 23, PAPER, leading=31)
line(312, '#536C5B')
text('Больше времени на работу с предприятием.<br/>Накопленные решения — в помощь коллегам.', 48, 337, 864, 25, LIME, True, 34)
text('КАДО — команда автоматизации и корпоративных ИИ-сред.<br/>Настраиваем рабочие инструменты, обучаем и сопровождаем.', 48, 437, 864, 17, PAPER, leading=24)
c.showPage()

header(2)
text('Что мы увидели в ваших кейсах', 48, 77, 864, 33, INK, True)
text('Изучили открытые материалы РЦК Кубани перед подготовкой предложения.', 48, 128, 864, 17, MUTED)
rect(48, 180, 416, 211, PALE)
rect(488, 180, 424, 211, PALE)
text('«Сочи Парк Отель»', 68, 199, 376, 22, INK, True)
text('Хранение на этажах, стандарты работы горничных и обучение. В опубликованном кейсе время уборки снизилось с 90 до 48 минут.', 68, 243, 376, 19, leading=27)
link('Источник: rcckk.ru, 21.11.2025', SOCHI, 68, 362, 376)
text('Курганинский комбинат', 508, 199, 384, 22, INK, True)
text('Листы наблюдений, карты состояния и план мероприятий. РЦК связывает работу на площадке с обучением команды и передачей опыта.', 508, 243, 384, 19, leading=27)
link('Источник: rcckk.ru, 06.10.2026', KURGAN, 508, 362, 384)
text('Наш вывод для сотрудничества', 48, 416, 864, 16, GREEN, True)
text('Есть смысл помогать команде связывать замеры, решения и стандарты,<br/>а затем находить и применять этот опыт в следующем проекте.', 48, 446, 864, 20, INK, leading=27)
c.showPage()

header(3)
text('Три задачи для совместной работы', 48, 77, 864, 33, INK, True)
text('Предлагаем обсудить три направления и выбрать наиболее полезное для команды.', 48, 128, 864, 17, MUTED)
cards = [
    ('Сверка материалов<br/>проекта', 'Изменились замеры. Нужно сверить показатели в карте потока, карточке и отчёте.',
     'Находим расхождения и показываем, какие исходные данные нужно проверить.',
     'Меньше повторной сверки перед самопроверкой.'),
    ('Опыт прошлых проектов', 'Для нового потока нужен похожий кейс, стандарт работы или способ замера.',
     'Подбираем материалы с источниками. Эксперт проверяет их применимость.',
     'Быстрее находить решения и передавать опыт.'),
    ('Внедрение на предприятии', 'В плане улучшений — сбор показателей, передача заявок или контроль исполнения.',
     'Автоматизируем выбранную операцию в действующих системах предприятия.',
     'Согласованное улучшение работает на практике.')
]
for x, (title, situation, action, benefit) in zip([48, 344, 640], cards):
    rect(x, 181, 272, 315, PALE)
    end = text(title, x+18, 198, 236, 20, INK, True, 25)
    text(situation, x+18, 263, 236, 16, INK, leading=22)
    text(action, x+18, 365, 236, 16, INK, leading=22)
    text(benefit, x+18, 445, 236, 14, GREEN, True, 19)
c.showPage()

header(4)
text('Что уже сделали в КАДО', 48, 77, 864, 34, INK, True)
text('Два примера из действующего корпоративного портала для сотрудников.', 48, 130, 864, 18, MUTED)
rect(48, 183, 416, 179, PALE)
rect(488, 183, 424, 179, PALE)
text('Документы из рабочего чата', 68, 202, 376, 20, INK, True)
text('Сотрудник получает готовый Word из заметки. Также настроили правку корпоративной презентации по существующему шаблону с сохранением исходных слайдов.', 68, 241, 376, 16.5, leading=23)
text('Расходы на использование ИИ', 508, 202, 384, 20, INK, True)
text('В том же портале внедрили учёт и лимиты расходов для 31 сотрудника. Администратор управляет ими из чата, сотрудник видит стоимость ответа.', 508, 241, 384, 16.5, leading=23)
text('Ваша часть', 48, 387, 180, 18, GREEN, True)
text('Методика, проверка выводов, выбор улучшений для предприятия.', 232, 387, 680, 18, leading=25)
text('Наша часть', 48, 429, 180, 18, GREEN, True)
text('Настройка инструмента, подключения, обучение и сопровождение.', 232, 429, 680, 18, leading=25)
text('Сначала проверяем, что умеют ваши системы. Для новой задачи выбираем самый простой работающий способ.', 48, 476, 864, 12, MUTED, leading=16)
c.showPage()

header(5)
text('Наработки остаются у команды', 48, 77, 864, 33, INK, True)
rows = [
    (156, 'Общие инструкции', 'Методики, шаблоны, база знаний и правила помощников хранятся в рабочей среде команды. Удачный порядок работы можно передать коллеге.'),
    (264, 'Умение развивать', 'Обучаем сотрудников проверять ответы, менять инструкции и применять сценарий в следующем проекте. Настройки и порядок сопровождения передаём команде.'),
    (372, 'Где работает инструмент', 'Вместе выбираем, где хранятся материалы и куда уходят запросы к ИИ. Учитываем права доступа, возможность забрать наработки и сменить сервис ИИ.')
]
for top, title, body in rows:
    line(top-12)
    text(title, 48, top, 230, 20, GREEN, True, 26)
    text(body, 300, top, 612, 19, INK, leading=26)
text('Новые задачи подключаем так, чтобы рабочий инструмент можно было обновлять и поддерживать.', 48, 480, 864, 12, MUTED)
c.showPage()

header(6)
text('Что сейчас полезнее вашей команде?', 48, 77, 864, 32, INK, True)
text('Достаточно ответить одной строкой — подготовимся по выбранной теме.', 48, 128, 864, 18, MUTED)
items = [
    ('01', 'Подготовка и проверка<br/>материалов проекта'),
    ('02', 'Использование накопленных<br/>практик и методик'),
    ('03', 'Помощь предприятиям<br/>с внедрением улучшений')
]
for top, (num, title) in zip([194, 271, 348], items):
    text(num, 48, top+3, 50, 20, GREEN, True)
    text(title, 107, top, 425, 21, INK, True, 28)
rect(575, 186, 337, 235, INK)
text('Разговор на 20–30 минут', 597, 206, 293, 21, PAPER, True, 28)
text('Разберём один пример и способ проверить результат. Для задач на предприятии подключим его команду.', 597, 259, 293, 18, PAPER, leading=25)
text('При желании пришлём короткую анкету.', 597, 379, 293, 13, LIME, leading=18)
line(448)
text('Роман Разумный, КАДО', 48, 465, 300, 17, INK, True)
link('kwentin3@mail.ru', MAIL, 367, 465, 220, 17)
link('t.me/kado_agi', TG, 716, 465, 196, 17)
c.showPage()
c.save()

reader = PdfReader(args.output)
assert len(reader.pages) == 6
all_text = '\n'.join(p.extract_text() for p in reader.pages)
assert 'Курганинский' in all_text and 'kwentin3@mail.ru' in all_text
uris = [a.get_object()['/A']['/URI'] for p in reader.pages for a in p.get('/Annots', []) if '/A' in a.get_object()]
assert set(uris) == {SOCHI, KURGAN, MAIL, TG}
assert all('github' not in s.lower() for s in uris)
if args.render_dir:
    args.render_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(args.output)
    for i, page in enumerate(doc):
        page.get_pixmap(matrix=fitz.Matrix(1.4, 1.4)).save(args.render_dir/f'offer-{i+1}.png')
print(f'{len(reader.pages)} страниц, {args.output.stat().st_size} байт; ссылки и текст проверены')
