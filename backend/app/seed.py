"""Создание таблиц и стартовые данные. Ручной запуск: python -m app.seed"""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import Category, ComfortBooking, ComfortClient, ComfortCountry, ComfortTour, Product, StudioInterior, StudioService, User
from app.services.passwords import hash_password
from app.services.phone import normalize_phone

logger = logging.getLogger("uvicorn.error")

DEFAULT_MANAGER_PHONE = "79000000000"

# (slug, название)
CATEGORIES = [
    ("roga-kopyta", "Рога и копыта"),
    ("shkury", "Шкуры и кожевенное сырьё"),
    ("kosti", "Кости и костная мука"),
    ("sherst-puh-pero", "Шерсть, пух и перо"),
    ("lakomstva", "Лакомства для собак"),
    ("tehnicheskoe", "Технический жир и коллаген"),
]

# УЧЕБНЫЕ товары и цены, не реальный прайс.
# (категория, slug, название, вес г, ед., розница, опт, порог, теги)
PRODUCTS = [
    ("roga-kopyta", "kopyta-krs", "Копыта КРС сырые", 1000, "кг", 420, 345, 10, ["КРС"]),
    ("roga-kopyta", "roga-olenye", "Рога оленьи пилёные", 800, "шт", 340, 290, 10, ["Олень"]),
    ("roga-kopyta", "roga-krs", "Рога КРС полированные", 600, "шт", 260, 215, 10, ["КРС"]),
    ("roga-kopyta", "kopyta-svinye", "Копыта свиные", 1000, "кг", 310, 260, 10, ["Свинья"]),
    ("shkury", "shkura-krs", "Шкура КРС солёная", 25000, "шт", 2400, 2050, 5, ["КРС"]),
    ("shkury", "shkura-svinaya", "Шкура свиная", 4000, "шт", 780, 660, 10, ["Свинья"]),
    ("shkury", "shkura-ovechya", "Шкура овечья", 3000, "шт", 950, 800, 10, ["Овца"]),
    ("shkury", "shkura-olenya", "Шкура оленья", 5000, "шт", 3200, 2800, 5, ["Олень"]),
    ("kosti", "kostnaya-muka", "Костная мука кормовая", 25000, "уп", 1250, 1050, 10, ["КРС", "Свинья"]),
    ("kosti", "kosti-krs", "Кости КРС сырые", 1000, "кг", 45, 36, 50, ["КРС"]),
    ("kosti", "kosti-svinye", "Кости свиные сырые", 1000, "кг", 38, 30, 50, ["Свинья"]),
    ("sherst-puh-pero", "sherst-ovechya", "Шерсть овечья мытая", 1000, "кг", 280, 230, 20, ["Овца"]),
    ("sherst-puh-pero", "puh-gusinyj", "Пух гусиный", 1000, "кг", 3900, 3400, 5, ["Птица"]),
    ("sherst-puh-pero", "pero-kuriny", "Перо куриное", 1000, "кг", 60, 48, 30, ["Птица"]),
    ("sherst-puh-pero", "volos-konskij", "Волос конский (хвост, грива)", 1000, "кг", 1500, 1300, 5, ["Лошадь"]),
    ("lakomstva", "ushi-govyazhi", "Уши говяжьи для собак", 200, "уп", 220, 180, 10, ["КРС"]),
    ("lakomstva", "kopyta-dlya-sobak", "Копыта для собак сушёные", 300, "уп", 190, 155, 10, ["КРС"]),
    ("lakomstva", "zhily-govyazhi", "Жилы говяжьи для собак", 150, "уп", 260, 215, 10, ["КРС"]),
    ("tehnicheskoe", "zhir-tehnicheskij", "Жир технический", 1000, "кг", 55, 44, 100, ["КРС", "Свинья"]),
    ("tehnicheskoe", "kollagen-syre", "Коллагеновое сырьё", 1000, "кг", 190, 155, 25, ["КРС"]),
    ("tehnicheskoe", "krovyanaya-muka", "Кровяная мука", 25000, "уп", 1700, 1450, 10, ["КРС"]),
]



COMFORT_COUNTRIES = [
    ("Турция", "TR", False, "Пляжный отдых, Анталья, Стамбул, система всё включено."),
    ("Египет", "EG", True, "Красное море, Хургада и Шарм-эль-Шейх, дайвинг круглый год."),
    ("Таиланд", "TH", False, "Пхукет и Паттайя, тропические пляжи и экскурсии."),
    ("ОАЭ", "AE", False, "Дубай и Абу-Даби, отели высокого класса и шопинг."),
    ("Россия", "RU", False, "Карелия, Сочи, Алтай и Байкал — внутренний туризм."),
]

COMFORT_TOURS = [
    ("TR", "Анталья: всё включено", "Анталья", "2027-06-15", 7, 89000, 20, "Перелёт, трансфер, отель 5*."),
    ("EG", "Красное море и кораллы", "Шарм-эль-Шейх", "2027-04-10", 10, 105000, 16, "Отель на первой линии, дайвинг."),
    ("TH", "Тропический Пхукет", "Пхукет", "2027-11-05", 12, 148000, 12, "Пляж Карон, обзорная экскурсия."),
    ("RU", "Выходные в Карелии", "Петрозаводск", "2027-07-02", 4, 34500, 25, "Кижи, Рускеала, водопад Кивач."),
]

COMFORT_CLIENTS = [
    ("Алексеева Мария Сергеевна", "79112223344", "maria@example.com", "4015 123456", "Предпочитает отели 5*"),
    ("Соколов Дмитрий Андреевич", "79215556677", "sokolov@example.com", "4018 654321", "Семейный отдых с детьми"),
    ("Морозова Елена Игоревна", "79058889900", "morozova@example.com", "4020 987654", None),
]


STUDIOKISS_SERVICES = [
    ("Портретная съёмка", "Индивидуальный портрет", "1 час в зале, 15 фото в авторской ретуши.", "Персональная фотосессия с постановкой света, подбором образа и профессиональной ретушью 15 лучших кадров.", 4500, "portrait", True),
    ("Свадебная съёмка", "Свадебная история", "Полный день съёмки, 120+ обработанных фото.", "Репортажная и постановочная съёмка свадьбы от сборов до банкета, передача готовой галереи за 14 дней.", 24000, "wedding", True),
    ("Коммерческая съёмка", "Контент для бренда", "Каталожная и имиджевая съёмка товаров.", "Съёмка коллекций одежды, предметная и каталожная фотография для маркетплейсов и социальных сетей.", 7500, "commercial", True),
    ("Семейная съёмка", "Семейная фотосессия", "До 5 человек, 1,5 часа в тёплом зале.", "Уютная съёмка для всей семьи с естественным светом и реквизитом, 30 кадров в цветокоррекции.", 6000, "family", False),
    ("Портретная съёмка", "Деловой портрет", "Для резюме, профиля компании и прессы.", "Строгий и уверенный деловой образ с импульсным светом, 10 кадров в детальной ретуши за 48 часов.", 5200, "business", False),
    ("Свадебная съёмка", "Love Story в студии", "Романтическая съёмка пары в интерьере.", "Часовая съёмка для двоих в выбранном интерьерном зале с оформлением и мягким дневным светом.", 5800, "lovestory", False),
    ("Семейная съёмка", "Детский праздник", "Репортаж дня рождения или утренника.", "Живые эмоции без постановочной усталости: 2 часа репортажной съёмки и до 80 готовых снимков.", 6800, "kids", False),
    ("Коммерческая съёмка", "Предметная съёмка", "До 20 позиций на белом или цветном фоне.", "Чёткие коммерческие снимки с контролем бликов и теней, готовые к публикации на сайте.", 6400, "packshot", False),
    ("Портретная съёмка", "Модельное портфолио", "Смена 3 образов, работа с визажистом.", "Снепы, крупные портреты и ростовые кадры для модельных и актёрских агентств.", 8900, "fashion", False),
]

STUDIOKISS_INTERIORS = [
    ("Зал «Милан»", "Светлый минимализм, панорамные окна в пол, циклорама и дизайнерская мебель.", 2200, 75, "milan", 1),
    ("Зал «Лофт»", "Кирпичная кладка, тёмное дерево, фактурные стены и тёплый киношный свет.", 2000, 65, "loft", 2),
    ("Зал «Оранжерея»", "Живые растения, мягкий рассеянный свет, кресла-ротанг и светлый паркет.", 2400, 60, "garden", 3),
    ("Зал «Неон»", "Тёмный зал для креативных и коммерческих съёмок с цветными RGB-источниками.", 2600, 55, "neon", 4),
]

def seed(db: Session) -> None:
    """Добавить недостающее. Существующие записи не изменяются."""
    categories = {c.slug: c for c in db.scalars(select(Category))}
    for order, (slug, name) in enumerate(CATEGORIES, start=1):
        if slug not in categories:
            categories[slug] = Category(slug=slug, name=name, sort_order=order)
            db.add(categories[slug])
    db.flush()

    # Демо-товары только в пустой каталог: удалённые менеджером не вернутся
    if db.scalar(select(Product.id).limit(1)) is None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for index, (cat, slug, name, weight, unit, retail, wholesale, min_qty, tags) in enumerate(PRODUCTS):
            db.add(
                Product(
                    category_id=categories[cat].id,
                    slug=slug,
                    name=name,
                    weight_grams=weight,
                    unit=unit,
                    retail_price=Decimal(retail),
                    wholesale_price=Decimal(wholesale),
                    wholesale_min_qty=min_qty,
                    tags=tags,
                    # учебные остатки и разные даты добавления, чтобы сортировка была заметна
                    stock_quantity=20 + (index * 37) % 280,
                    created_at=now - timedelta(days=len(PRODUCTS) - index),
                )
            )

    phone = normalize_phone(settings.manager_phone or DEFAULT_MANAGER_PHONE)
    if db.scalar(select(User.id).where(User.phone == phone)) is None:
        password = settings.manager_password
        if not password:
            password = secrets.token_urlsafe(12)
            logger.warning("Создан менеджер %s, пароль (показывается один раз): %s", phone, password)
        db.add(
            User(phone=phone, password_hash=hash_password(password), name="Менеджер", role="manager")
        )

    # Демо-данные «КомфортОтдых» только при пустой таблице стран
    if db.scalar(select(ComfortCountry.id).limit(1)) is None:
        c_map: dict[str, ComfortCountry] = {}
        for name, code, visa, desc in COMFORT_COUNTRIES:
            obj = ComfortCountry(name=name, code=code, visa_required=visa, description=desc)
            db.add(obj)
            c_map[code] = obj
        db.flush()

        tours_created: list[ComfortTour] = []
        for code, title, city, sdate, days, price, seats, desc in COMFORT_TOURS:
            t = ComfortTour(
                country_id=c_map[code].id,
                title=title,
                city=city,
                start_date=sdate,
                duration_days=days,
                price=Decimal(price),
                seats_total=seats,
                seats_available=seats,
                description=desc,
            )
            db.add(t)
            tours_created.append(t)

        clients_created: list[ComfortClient] = []
        for full_name, cphone, email, passport, notes in COMFORT_CLIENTS:
            cl = ComfortClient(
                full_name=full_name,
                phone=cphone,
                email=email,
                passport_number=passport,
                notes=notes,
            )
            db.add(cl)
            clients_created.append(cl)
        db.flush()

        # Два стартовых бронирования
        if tours_created and clients_created:
            t0, c0 = tours_created[0], clients_created[0]
            t0.seats_available -= 2
            db.add(
                ComfortBooking(
                    tour_id=t0.id,
                    client_id=c0.id,
                    people_count=2,
                    total_price=t0.price * 2,
                    status="paid",
                    comment="Оплачено полностью",
                )
            )
            t1, c1 = tours_created[3], clients_created[1]
            t1.seats_available -= 3
            db.add(
                ComfortBooking(
                    tour_id=t1.id,
                    client_id=c1.id,
                    people_count=3,
                    total_price=t1.price * 3,
                    status="confirmed",
                    comment="Ожидает предоплату",
                )
            )


    # Демо-данные фотостудии «StudioKiss»
    if db.scalar(select(StudioService.id).limit(1)) is None:
        for cat, title, short_d, desc, price, img_key, featured in STUDIOKISS_SERVICES:
            db.add(
                StudioService(
                    category=cat,
                    title=title,
                    short_description=short_d,
                    description=desc,
                    price=Decimal(price),
                    image_key=img_key,
                    is_featured=featured,
                )
            )
    if db.scalar(select(StudioInterior.id).limit(1)) is None:
        for name, short_d, price, area, img_key, order in STUDIOKISS_INTERIORS:
            db.add(
                StudioInterior(
                    name=name,
                    short_description=short_d,
                    price_per_hour=Decimal(price),
                    area_sqm=area,
                    image_key=img_key,
                    sort_order=order,
                )
            )

    db.commit()


def ensure_columns(bind) -> None:
    """create_all не меняет существующие таблицы: добавляем stock_quantity в старую rk.db."""
    columns = {c["name"] for c in inspect(bind).get_columns("products")}
    if "stock_quantity" not in columns:
        with bind.begin() as conn:
            conn.execute(text("ALTER TABLE products ADD COLUMN stock_quantity INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("UPDATE products SET stock_quantity = 100 WHERE in_stock"))


def init_db() -> None:
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    with SessionLocal() as db:
        seed(db)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
