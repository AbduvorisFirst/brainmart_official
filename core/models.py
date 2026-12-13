"""
models.py
---------
Здесь описана структура базы данных нашего B2B2C маркетплейса.

Логика такая:
- Store       -> это наш B2B-партнёр (владелец офлайн/instagram магазина одежды)
- Product     -> товар, который продаёт конкретный Store (например "Худи Nike")
- ProductVariant -> конкретная вариация товара (цвет + размер + остаток на складе)
- Customer    -> конечный покупатель (B2C), который пишет в Instagram Direct
- Conversation/Message -> история переписки клиента с ИИ-агентом в Instagram
- Order/OrderItem -> заказ, который клиент оформил на маркетплейсе
"""

from django.db import models

import os
import uuid

from core.themes import PRESETS as THEME_PRESETS, LAYOUTS as THEME_LAYOUTS, FONT_LABELS as THEME_FONT_LABELS
from core.themes import resolve_theme, theme_choices

def store_logo_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        ext = ".png"
    store_id = instance.id or "temp"
    return f"stores/{store_id}/logos/{uuid.uuid4().hex}{ext}"

def subscription_receipt_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".pdf", ".webp"]:
        ext = ".jpg"
    store_id = getattr(instance, "store_id", None) or "general"
    return f"stores/{store_id}/subscriptions/{uuid.uuid4().hex}{ext}"

def product_image_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        ext = ".jpg"
    store_id = getattr(instance, "store_id", None) or "general"
    return f"stores/{store_id}/products/{uuid.uuid4().hex}{ext}"

def variant_image_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        ext = ".jpg"
    store_id = "general"
    if hasattr(instance, "product") and instance.product and getattr(instance.product, "store_id", None):
        store_id = instance.product.store_id
    return f"stores/{store_id}/variants/{uuid.uuid4().hex}{ext}"

def order_receipt_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".pdf", ".webp"]:
        ext = ".jpg"
    store_id = getattr(instance, "store_id", None) or "general"
    order_id = instance.id or "new"
    return f"stores/{store_id}/orders/{order_id}/receipts/{uuid.uuid4().hex}{ext}"

def product_gallery_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        ext = ".jpg"
    store_id = "general"
    if hasattr(instance, "product") and instance.product and getattr(instance.product, "store_id", None):
        store_id = instance.product.store_id
    return f"stores/{store_id}/products/gallery/{uuid.uuid4().hex}{ext}"
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
import secrets


class Store(models.Model):
    """
    B2B-партнёр: магазин одежды, который подключил свой Instagram к нашей CRM.
    Один Store привязан к одному пользователю Django (для входа в личный кабинет).
    """
    owner = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="store",
        help_text="Аккаунт владельца магазина, через который он логинится в CRM",
    )
    name = models.CharField(max_length=255, verbose_name="Название магазина")
    instagram_username = models.CharField(
        max_length=100,
        unique=True,
        help_text="Ник магазина в Instagram, например 'sultan_wear'",
    )
    # ID страницы/аккаунта в Meta, нужен для приёма вебхуков от Instagram
    instagram_business_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        help_text="ID из Meta Graph API, приходит при подключении Instagram",
    )
    logo = models.ImageField(upload_to=store_logo_upload_path, null=True, blank=True)
    phone_number = models.CharField(max_length=20)
    address = models.CharField(max_length=500, blank=True)
    # Координаты магазина — нужны для расчёта расстояния до клиента
    # и для интеграции со службами доставки (Яндекс.Доставка и т.д.)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    # Telegram продавца — куда слать уведомления о новых оплаченных заказах.
    # Заполняется автоматически, когда продавец переходит по персональной
    # ссылке из кабинета и жмёт /start в боте (см. telegram_bot.py)
    slug = models.SlugField(
        max_length=100,
        unique=True,
        blank=True,
        null=True,
        verbose_name="Поддомен магазина (Slug)",
        help_text="Адрес витрины: https://<slug>.brainmart.uz (только латинские буквы, цифры и дефис)",
    )
    telegram_bot_token = models.CharField(
        max_length=128,
        blank=True,
        null=True,
        verbose_name="Токен личного Telegram-бота (BotFather)",
        help_text="Токен вида 123456789:ABCdef-GHIjkl... из @BotFather",
    )
    telegram_bot_username = models.CharField(
        max_length=128,
        blank=True,
        null=True,
        verbose_name="Юзернейм личного Telegram-бота",
        help_text="Имя бота без @, например sultan_shop_bot",
    )
    telegram_bot_active = models.BooleanField(
        default=False,
        verbose_name="Личный бот активирован",
        help_text="Установлен ли вебхук на личного бота магазина",
    )
    telegram_chat_id = models.CharField(max_length=64, blank=True, null=True)
    telegram_notification_language = models.CharField(
        max_length=5,
        default="uz",
        choices=[("uz", "O'zbekcha"), ("ru", "Русский"), ("en", "English")],
        verbose_name="Язык уведомлений в Telegram",
        help_text="На каком языке владелец получает карточки заказов и кнопки в Telegram",
    )
    telegram_link_token = models.CharField(
        max_length=64, unique=True, default=secrets.token_hex,
        help_text="Используется для одноразовой безопасной привязки Telegram",
    )
    # Meta / Instagram Direct официальная интеграция продавца (Custom Meta App & Verification)
    meta_access_token = models.TextField(
        blank=True,
        default="",
        verbose_name="Meta Page Access Token",
        help_text="Долгосрочный Page Access Token от верифицированного приложения Meta",
    )
    meta_app_secret = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="Meta App Secret",
        help_text="Секретный ключ приложения Meta для проверки вебхука X-Hub-Signature-256",
    )
    meta_verify_token = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="Meta Webhook Verify Token",
        help_text="Секретная строка для подтверждения вебхука в Meta Console",
    )
    meta_is_active = models.BooleanField(
        default=False,
        verbose_name="Meta Instagram AI активен",
        help_text="Включен ли персональный ИИ-ассистент Instagram Direct для этого магазина",
    )
    # Код быстрого входа через Telegram / SMS (сохраняется в БД для общей доступности всем воркерам)
    login_otp = models.CharField(
        max_length=16,
        blank=True,
        default="",
        verbose_name="Код быстрого входа 2FA",
        help_text="Одноразовый 6-значный код для входа в кабинет",
    )
    login_otp_expires_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Срок действия кода входа",
    )
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Если False — магазин временно не принимает заказы",
    )
    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "На модерации (Ожидает проверки)"
        APPROVED = "approved", "Одобрен (Активен)"
        REJECTED = "rejected", "Отклонён"

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.APPROVED,
        verbose_name="Статус модерации",
        help_text="Для новых заявок — pending. После одобрения администратором — approved",
    )
    owner_telegram_username = models.CharField(
        max_length=100, blank=True, default="",
        verbose_name="Telegram владельца магазина (@username)",
    )
    rejection_reason = models.CharField(
        max_length=255, blank=True, default="",
        verbose_name="Причина отклонения заявки",
    )
    # Баланс и автовыплаты (Finance & Auto-payout)
    balance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="Доступный баланс",
        help_text="Деньги, доступные для вывода на карту"
    )
    held_balance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0.00,
        verbose_name="Баланс в холде",
        help_text="Средства за оплаченные заказы, которые еще не доставлены"
    )
    payout_card = models.CharField(
        max_length=20, blank=True,
        verbose_name="Номер карты для выплат",
        help_text="Карта Uzcard или Humo (например 8600... или 9860...)"
    )
    payout_card_holder = models.CharField(
        max_length=150, blank=True,
        verbose_name="Владелец карты (ФИО)"
    )
    auto_payout_enabled = models.BooleanField(
        default=True,
        verbose_name="Автоматический вывод",
        help_text="Если True, деньги переводятся на карту сразу после доставки заказа"
    )
    enable_auto_acquiring = models.BooleanField(
        default=True,
        verbose_name="Автоматический эквайринг (онлайн сразу)",
        help_text="Оплата онлайн картой через Click/Payme без чеков",
    )
    enable_card_transfer = models.BooleanField(
        default=True,
        verbose_name="Прямой перевод на карту продавца (с чеком)",
        help_text="Перевод по номеру карты продавца с прикреплением чека",
    )
    show_global_market_button = models.BooleanField(
        default=True,
        verbose_name="Показывать кнопку выхода на глобальный рынок (🌍)",
        help_text="Если включено (по умолчанию) — на витрине отображается кнопка 🌍 выхода на общий рынок. Если отключить — покупатели остаются только в вашем магазине.",
    )
    class Niche(models.TextChoices):
        CLOTHES = "clothes", "Одежда, обувь и аксессуары"
        AUTO = "auto", "Автотовары, шины и автосервис"
        ELECTRONICS = "electronics", "Электроника и гаджеты"
        FOOD = "food", "Продукты питания и гастрономия"
        HOME = "home", "Мебель и товары для дома"
        BEAUTY = "beauty", "Красота, косметика и здоровье"
        KIDS = "kids", "Детские товары и одежда"
        SPORT = "sport", "Спорт, экипировка и активный отдых"
        BOOKS = "books", "Книги и канцелярия"
        OTHER = "other", "Другое"

    niche = models.CharField(
        max_length=50,
        choices=Niche.choices,
        default=Niche.CLOTHES,
        verbose_name="Ниша магазина",
    )
    category = models.ForeignKey(
        'Category',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stores",
        verbose_name="Основная категория / Ниша магазина",
        help_text="Выбирается продавцом и сохраняется по умолчанию для всех товаров магазина",
    )

    subscription_paid_until = models.DateField(
        null=True, blank=True,
        verbose_name="Подписка оплачена до",
        help_text="Дата окончания текущего оплаченного периода подписки"
    )
    subscription_status = models.CharField(
        max_length=25,
        choices=[
            ("active", "Активна"),
            ("grace_period", "Льготный период (до 5 дней)"),
            ("suspended", "Заблокирована (Не оплачена)")
        ],
        default="active",
        verbose_name="Статус подписки"
    )
    subscription_monthly_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=400000.00,
        verbose_name="Ежемесячная абонплата (сум)"
    )
    last_subscription_payment = models.DateTimeField(
        null=True, blank=True,
        verbose_name="Дата последней оплаты подписки"
    )
    subscription_warning_sent_stage = models.CharField(
        max_length=30, blank=True, default="",
        verbose_name="Этап отправленного уведомления"
    )

    class SubscriptionPlan(models.TextChoices):
        ONLINE_START = "online_start", "Онлайн Старт (30 000 сум/мес)"
        ONLINE_PRO = "online_pro", "Онлайн Pro — Свой бот и дизайн (50 000 сум/мес)"
        OFFLINE_SHOP = "offline_shop", "Физический магазин (400 000 + 150 000/точка)"

    subscription_plan = models.CharField(
        max_length=25,
        choices=SubscriptionPlan.choices,
        default=SubscriptionPlan.OFFLINE_SHOP,
        verbose_name="Тарифный план",
    )
    is_online_only = models.BooleanField(
        default=False,
        verbose_name="Только онлайн (без физического магазина)",
    )
    # Административная безопасность и Модерация (Anti-fraud & Moderation)
    is_frozen_by_admin = models.BooleanField(
        default=False,
        verbose_name="Заморожен администратором",
        help_text="Если True, магазин и витрина заблокированы платформой"
    )
    freeze_reason = models.CharField(
        max_length=255, blank=True, default="",
        verbose_name="Причина блокировки магазина"
    )

    @property
    def can_use_custom_bot(self):
        return self.subscription_plan in (
            self.SubscriptionPlan.ONLINE_PRO,
            self.SubscriptionPlan.OFFLINE_SHOP,
        )

    @property
    def can_use_custom_design(self):
        return self.subscription_plan in (
            self.SubscriptionPlan.ONLINE_PRO,
            self.SubscriptionPlan.OFFLINE_SHOP,
        )

    @property
    def can_use_branches(self):
        return (
            self.subscription_plan == self.SubscriptionPlan.OFFLINE_SHOP
            and not self.is_online_only
        )

    def get_subscription_fee_breakdown(self, plan_override=None):
        """
        Возвращает детальную разбивку стоимости подписки магазина по выбранному тарифу:
        - online_start: 30 000 сум/мес (без физ. магазина, общий бот, стандартный дизайн)
        - online_pro: 50 000 сум/мес (без физ. магазина, свой бот + кастомный дизайн)
        - offline_shop: 400 000 сум/мес (вкл. 1-ю точку) + 150 000 сум за каждую доп. точку
        """
        plan = plan_override or self.subscription_plan or self.SubscriptionPlan.OFFLINE_SHOP

        if plan == self.SubscriptionPlan.ONLINE_START:
            base_fee = 30000
            fmt_total = "30 000"
            return {
                "plan_code": self.SubscriptionPlan.ONLINE_START,
                "plan_label": "Онлайн Старт",
                "is_online_only": True,
                "base_fee": base_fee,
                "extra_branch_fee": 0,
                "branches_count": 0,
                "effective_branches": 0,
                "extra_branches_count": 0,
                "extra_fee": 0,
                "total_fee": base_fee,
                "fmt_base": fmt_total,
                "fmt_extra_unit": "0",
                "fmt_extra_total": "0",
                "fmt_total": fmt_total,
                "breakdown_text": "Тариф «Онлайн Старт» (онлайн-магазин): 30 000 сум/мес",
                "short_breakdown": "Онлайн Старт = 30 000 сум",
            }

        if plan == self.SubscriptionPlan.ONLINE_PRO:
            base_fee = 50000
            fmt_total = "50 000"
            return {
                "plan_code": self.SubscriptionPlan.ONLINE_PRO,
                "plan_label": "Онлайн Pro (Рекомендуем)",
                "is_online_only": True,
                "base_fee": base_fee,
                "extra_branch_fee": 0,
                "branches_count": 0,
                "effective_branches": 0,
                "extra_branches_count": 0,
                "extra_fee": 0,
                "total_fee": base_fee,
                "fmt_base": fmt_total,
                "fmt_extra_unit": "0",
                "fmt_extra_total": "0",
                "fmt_total": fmt_total,
                "breakdown_text": "Тариф «Онлайн Pro» (свой бот + свой дизайн): 50 000 сум/мес",
                "short_breakdown": "Онлайн Pro = 50 000 сум",
            }

        branches_count = getattr(self, "branches_count_cached", None)
        if branches_count is None:
            branches_count = self.branches.count() if self.pk else 0

        base_fee = 400000
        extra_branch_fee = 150000
        effective_branches = max(1, int(branches_count or 0))
        extra_branches_count = max(0, effective_branches - 1)
        extra_fee = extra_branches_count * extra_branch_fee
        total_fee = base_fee + extra_fee

        fmt_base = f"{base_fee:,}".replace(",", " ")
        fmt_extra_unit = f"{extra_branch_fee:,}".replace(",", " ")
        fmt_extra_total = f"{extra_fee:,}".replace(",", " ")
        fmt_total = f"{total_fee:,}".replace(",", " ")

        if extra_branches_count > 0:
            breakdown_text = (
                f"База (1-я точка): {fmt_base} сум + "
                f"{extra_branches_count} доп. точка(и) × {fmt_extra_unit} сум "
                f"({fmt_extra_total} сум) = {fmt_total} сум"
            )
            short_breakdown = (
                f"1 точка ({fmt_base}) + {extra_branches_count} доп. × {fmt_extra_unit} = {fmt_total} сум"
            )
        else:
            breakdown_text = f"Базовый тариф (1-я точка): {fmt_base} сум"
            short_breakdown = f"1 точка = {fmt_base} сум"

        return {
            "plan_code": self.SubscriptionPlan.OFFLINE_SHOP,
            "plan_label": "Физический магазин",
            "is_online_only": False,
            "base_fee": base_fee,
            "extra_branch_fee": extra_branch_fee,
            "branches_count": int(branches_count or 0),
            "effective_branches": effective_branches,
            "extra_branches_count": extra_branches_count,
            "extra_fee": extra_fee,
            "total_fee": total_fee,
            "fmt_base": fmt_base,
            "fmt_extra_unit": fmt_extra_unit,
            "fmt_extra_total": fmt_extra_total,
            "fmt_total": fmt_total,
            "breakdown_text": breakdown_text,
            "short_breakdown": short_breakdown,
        }

    @property
    def current_tier_fee(self):
        """Возвращает стоимость текущего тарифа (вычисляется из тарифа и количества точек)."""
        return float(self.get_subscription_fee_breakdown()["total_fee"])

    @property
    def can_use_broadcasts(self):
        return True

    @property
    def can_use_custom_branding(self):
        return self.can_use_custom_design
    # Кастомизация брендинга и темы магазина (Custom Themes & Brand Palette)
    primary_color = models.CharField(
        max_length=20, default="#4F46E5",
        verbose_name="Основной цвет бренда (Hex)",
        help_text="Используется для кнопок, плашек и акцентов на витрине и в кабинете"
    )
    accent_color = models.CharField(
        max_length=20, default="#10B981",
        verbose_name="Акцентный цвет (Hex)"
    )
    bg_color = models.CharField(
        max_length=20, default="",
        blank=True,
        verbose_name="Цвет фона витрины (Hex)",
        help_text="Применяется только в режиме 'Свой дизайн'. Оставьте пустым — будет стандартный тёмный фон."
    )
    theme_style = models.CharField(
        max_length=50, default="default_black",
        # Список тем собирается из единого реестра core/themes/presets.py
        choices=theme_choices(),
        verbose_name="Стиль темы оформления"
    )
    theme_mode = models.CharField(
        max_length=30, default="dark",
        choices=[
            ("dark", "Тёмный (OLED Dark)"),
            ("light", "Светлый (Clean Light)"),
        ],
        verbose_name="Режим фона и атмосферы витрины"
    )
    brand_signature_text = models.CharField(
        max_length=60,
        blank=True,
        default="",
        verbose_name="Фирменная подпись бренда (бейдж)",
        help_text="Особая надпись на бейдже рядом с названием магазина (например: 'kids-joyfull', 'luxury gold', 'baby boutique'). Оставьте пустым — будет автоматически по нише/теме."
    )
    brand_signature_icon = models.CharField(
        max_length=15,
        blank=True,
        default="",
        verbose_name="Иконка / эмодзи подписи",
        help_text="Эмодзи или символ бейджа (например: 🧸, 👑, ⚡, 🏎️, 🔥, ✦). Оставьте пустым — подставится автоматически."
    )
    # 🎨 Конструктор дизайна витрины (мульти-темы)
    layout_style = models.CharField(
        max_length=20, blank=True, default="",
        choices=[("", "Авто (по теме)")] + list(THEME_LAYOUTS.items()),
        verbose_name="Раскладка витрины",
        help_text="Форма элементов витрины. Пусто — берётся из выбранной темы.",
    )
    font_style = models.CharField(
        max_length=20, blank=True, default="",
        choices=[("", "Авто (по раскладке)")] + list(THEME_FONT_LABELS.items()),
        verbose_name="Шрифт заголовков",
    )
    theme_overrides = models.JSONField(
        default=dict, blank=True,
        verbose_name="Точечные правки темы",
        help_text="CSS-переменные поверх выбранной темы, например {\"primary\": \"#C9A27A\"}",
    )
    tagline = models.CharField(
        max_length=80, blank=True, default="",
        verbose_name="Слоган под названием",
        help_text="Например: Premium Kids Fashion",
    )
    hero_image = models.ImageField(
        upload_to="store_hero/", null=True, blank=True,
        verbose_name="Главный баннер витрины",
    )
    hero_label = models.CharField(max_length=40, blank=True, default="", verbose_name="Надпись над заголовком баннера")
    hero_title = models.CharField(max_length=80, blank=True, default="", verbose_name="Заголовок баннера")
    hero_subtitle = models.CharField(max_length=120, blank=True, default="", verbose_name="Подзаголовок баннера")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Магазин"
        verbose_name_plural = "Магазины"

    def get_brand_signature(self) -> dict:
        """
        Возвращает иконку, текст и CSS-класс для фирменной подписи/бейджа магазина.
        Если продавец задал свой текст или иконку в Dashboard — использует их.
        Иначе возвращает стандартную нейтральную подпись в зависимости от темы/ниши.
        """
        theme = (self.theme_style or "").lower()
        niche = (self.niche or "").lower()
        sname = (self.name or "").lower()

        # 1. Базовый бейдж, иконка и текст по стилю оформления (из реестра тем)
        SIG_LOOKUP = {k: tuple(v["badge"]) for k, v in THEME_PRESETS.items()}
        SIG_LOOKUP["custom"] = ("badge-custom", "🎨", "custom brand")
        SIG_LOOKUP.setdefault("fashion_kids", ("badge-kids", "🧸", "kids fashion"))

        if theme in SIG_LOOKUP:
            badge_class, def_icon, def_text = SIG_LOOKUP[theme]
        elif niche == "kids" or "kids" in sname:
            badge_class, def_icon, def_text = "badge-kids", "🧸", "kids-joyfull"
        elif niche == "auto":
            badge_class, def_icon, def_text = "badge-drive", "🏎️", "sport drive"
        elif niche == "electronics":
            badge_class, def_icon, def_text = "badge-tech-minimal", "⚡", "smart living"
        elif niche in ("beauty", "cosmetics"):
            badge_class, def_icon, def_text = "badge-beauty-luxury", "💎", "royal beauty"
        elif niche == "food":
            badge_class, def_icon, def_text = "badge-food-organic", "🥑", "eco farm"
        elif niche == "home":
            badge_class, def_icon, def_text = "badge-home-nordic", "🌿", "nordic hygge"
        elif niche == "sport":
            badge_class, def_icon, def_text = "badge-sport-pro", "🏔️", "trail & pro"
        elif niche == "clothes":
            badge_class, def_icon, def_text = "badge-casual", "✨", "casual fashion"
        else:
            badge_class, def_icon, def_text = "badge-classic", "✦", "official brand"

        icon = (self.brand_signature_icon or "").strip() or def_icon
        text = (self.brand_signature_text or "").strip() or def_text

        return {
            "badge_class": badge_class,
            "class": badge_class,
            "icon": icon,
            "text": text,
            "is_custom": bool((self.brand_signature_text or "").strip() or (self.brand_signature_icon or "").strip()),
            "default_text": def_text,
            "default_icon": def_icon,
        }

    def get_theme_signature(self) -> dict:
        """Псевдоним для get_brand_signature для удобства работы с темами оформления."""
        return self.get_brand_signature()

    def get_theme_display_name(self) -> str:
        """Понятное название текущей темы оформления витрины."""
        preset = THEME_PRESETS.get(self.theme_style)
        if self.theme_style == "custom":
            return "🎨 Свой дизайн"
        if preset:
            return preset.get("short") or preset["name"]
        return self.theme_style or "Default"

    def get_theme(self) -> dict:
        """Итоговая тема витрины (CSS-переменные, раскладка, шрифт)."""
        return resolve_theme(self)

    @property
    def effective_category(self):
        """Возвращает категорию магазина (если еще не выбрана явно, берет из последнего товара)."""
        if self.category_id:
            return self.category
        last_product = self.products.filter(category__isnull=False).order_by("-id").first()
        return last_product.category if last_product else None

    def get_meta_verify_token(self) -> str:
        """Возвращает или генерирует уникальный Verify Token для проверки вебхука Meta."""
        if not self.meta_verify_token:
            token = f"bm_verify_{self.slug or self.id}_{secrets.token_hex(6)}"
            self.meta_verify_token = token
            if self.pk:
                self.save(update_fields=["meta_verify_token"])
        return self.meta_verify_token

    def generate_login_otp(self) -> str:
        """Генерирует и сохраняет в БД надёжный 6-значный код входа, доступный всем воркерам."""
        from django.utils import timezone
        import datetime, secrets
        code = f"{secrets.randbelow(900000) + 100000}"
        self.login_otp = code
        self.login_otp_expires_at = timezone.now() + datetime.timedelta(minutes=15)
        if self.pk:
            self.save(update_fields=["login_otp", "login_otp_expires_at"])
        return code

    def verify_login_otp(self, code: str) -> bool:
        """Проверяет совпадение кода и его срок действия."""
        from django.utils import timezone
        if not self.login_otp or not code:
            return False
        clean_code = str(code).replace(" ", "").strip()
        if self.login_otp == clean_code:
            if not self.login_otp_expires_at or self.login_otp_expires_at >= timezone.now():
                return True
        return False

    def clear_login_otp(self):
        """Очищает использованный код."""
        self.login_otp = ""
        self.login_otp_expires_at = None
        if self.pk:
            self.save(update_fields=["login_otp", "login_otp_expires_at"])

    def __str__(self):
        return self.name

    @property
    def is_subscription_active(self) -> bool:
        """Активна ли подписка магазина (включая 6 дней льготного периода)."""
        import datetime
        from django.utils import timezone
        today = timezone.localdate()
        if not self.subscription_paid_until:
            created_date = self.created_at.date() if self.created_at else today
            self.subscription_paid_until = created_date + datetime.timedelta(days=30)
            self.save(update_fields=["subscription_paid_until"])

        # Максимально допустимая дата = оплаченная дата + 6 дней льготного периода
        max_allowed_date = self.subscription_paid_until + datetime.timedelta(days=6)
        return today <= max_allowed_date

    @property
    def subscription_days_left(self) -> int:
        """Сколько дней осталось до даты оплаты (если отрицательно — дни просрочки)."""
        import datetime
        from django.utils import timezone
        today = timezone.localdate()
        if not self.subscription_paid_until:
            return 30
        return (self.subscription_paid_until - today).days

    def get_subscription_status_info(self):
        """Возвращает структурированную информацию о подписке для UI Dashboard."""
        days = self.subscription_days_left
        if days > 3:
            return {"status": "active", "badge": "success", "text": "Активна", "days": days}
        elif 0 <= days <= 3:
            return {"status": "expiring", "badge": "warning", "text": f"Заканчивается (осталось {days} дн.)", "days": days}
        elif -6 <= days < 0:
            overdue = abs(days)
            remaining_grace = 6 - overdue
            return {
                "status": "grace_period",
                "badge": "danger",
                "text": f"Льготный период ({overdue}-й день, осталось {remaining_grace} дн.)",
                "days": days,
                "overdue": overdue,
                "remaining_grace": remaining_grace
            }
        else:
            overdue = abs(days)
            return {"status": "suspended", "badge": "dark", "text": "Заморожен (просрочка > 6 дней)", "days": days, "overdue": overdue}

    def renew_subscription(self, months: int = 1, payment_method: str = "transfer", transaction_id: str = "", create_payment_record: bool = True):
        """Продлевает подписку на N месяцев с учётом просроченных дней льготного периода (6 дней)."""
        import datetime
        from django.utils import timezone
        today = timezone.localdate()

        # Если продление происходит во время 6 дней льготного периода,
        # новый период начинается от предыдущей даты окончания (например: 3 июня -> 3 июля)!
        if self.subscription_paid_until and 0 <= (today - self.subscription_paid_until).days <= 6:
            start_date = self.subscription_paid_until
        elif self.subscription_paid_until and today < self.subscription_paid_until:
            start_date = self.subscription_paid_until
        else:
            # Если магазин был заморожен дольше 6 дней, новый цикл начинается с даты оплаты
            start_date = today

        new_end_date = start_date + datetime.timedelta(days=30 * months)
        fee = self.current_tier_fee * months

        should_unfreeze = (
            not self.is_frozen_by_admin
            or self.subscription_status == "suspended"
            or "подписк" in (self.freeze_reason or "").lower()
        )
        self.subscription_paid_until = new_end_date
        self.subscription_status = "active"
        self.is_active = True
        if should_unfreeze:
            self.is_frozen_by_admin = False
            self.freeze_reason = ""
        self.last_subscription_payment = timezone.now()
        self.subscription_warning_sent_stage = ""
        self.save(update_fields=[
            "subscription_paid_until", "subscription_status", "is_active",
            "is_frozen_by_admin", "freeze_reason",
            "last_subscription_payment", "subscription_warning_sent_stage"
        ])

        if create_payment_record:
            SubscriptionPayment.objects.create(
                store=self,
                amount=fee,
                months=months,
                period_start=start_date,
                period_end=new_end_date,
                payment_method=payment_method,
                status="completed",
                transaction_id=transaction_id
            )
        return new_end_date

    def clean_slug(self, raw_value: str = None) -> str:
        """Формирует или очищает уникальный slug для поддомена магазина."""
        import re
        candidate = raw_value if (raw_value is not None and str(raw_value).strip()) else (self.slug or self.instagram_username or self.name or f"store-{self.pk or secrets.token_hex(4)}")
        base = str(candidate).strip().lower()

        # Транслитерация кириллицы и узбекских символов
        translit_map = {
            'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
            'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
            'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
            'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
            'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
            'ў': 'o', 'ғ': 'g', 'қ': 'q', 'ҳ': 'h'
        }
        for ru_char, lat_char in translit_map.items():
            base = base.replace(ru_char, lat_char)

        # Разрешаем только латинские буквы, цифры и дефис
        cleaned = re.sub(r'[^a-z0-9]+', '-', base).strip('-')
        if not cleaned:
            cleaned = f"store-{secrets.token_hex(3)}"
        # Резервированные системные поддомены платформы
        reserved = {"www", "admin", "api", "platform", "bot", "static", "media", "app", "dashboard", "mail", "dev"}
        if cleaned in reserved:
            cleaned = f"{cleaned}-shop"
        return cleaned

    def get_subdomain_url(self, request=None) -> str:
        """
        Возвращает персональный URL онлайн-витрины магазина на поддомене:
        https://<slug>.brainmart.uz/
        В dev-окружении: http://<slug>.localhost:8000/
        В продакшене порт :8000 ВСЕГДА исключается!
        """
        from django.conf import settings
        slug_val = self.slug or self.clean_slug()
        base_domain = getattr(settings, "SITE_DOMAIN", "brainmart.uz")

        if request:
            host_header = request.get_host().split(":")[0].lower()
            if "localhost" in host_header or "127.0.0.1" in host_header:
                port = f":{request.get_port()}" if request.get_port() not in ("80", "443", 80, 443) else ""
                return f"{request.scheme}://{slug_val}.localhost{port}/"
            # В продакшене всегда чистый https без портов gunicorn (:8000)
            return f"https://{slug_val}.{base_domain}/"

        return f"https://{slug_val}.{base_domain}/"

    def get_bot_url(self) -> str:
        """
        Возвращает прямую персональную ссылку на витрину магазина в Telegram-боте.
        Если подключен личный бот: https://t.me/<store_bot>
        Иначе ссылка через главный бот: https://t.me/<main_bot>?start=store_<id>
        """
        from django.conf import settings
        if self.telegram_bot_active and self.telegram_bot_username:
            clean_username = self.telegram_bot_username.strip().lstrip("@")
            return f"https://t.me/{clean_username}"
        main_bot = getattr(settings, "TELEGRAM_BOT_USERNAME", "BrainMart_bot") or "BrainMart_bot"
        clean_main = main_bot.strip().lstrip("@")
        return f"https://t.me/{clean_main}?start=store_{self.id}"

    def save(self, *args, **kwargs):
        expected_online = self.subscription_plan in (
            self.SubscriptionPlan.ONLINE_START,
            self.SubscriptionPlan.ONLINE_PRO,
        )
        update_fields = kwargs.get("update_fields")
        if update_fields is None:
            self.is_online_only = expected_online
        else:
            uf = set(update_fields)
            if "subscription_plan" in uf or "is_online_only" in uf:
                self.is_online_only = expected_online
                uf.add("is_online_only")
                kwargs["update_fields"] = list(uf)

        if not self.slug:
            self.slug = self.clean_slug()
        if not self.pk:
            if not self.subscription_paid_until:
                import datetime
                from django.utils import timezone
                self.subscription_paid_until = timezone.now().date() + datetime.timedelta(days=30)
        super().save(*args, **kwargs)


class StoreBranch(models.Model):
    """Филиал/Точка магазина. Каждый магазин может иметь несколько точек (база 1 + доп)."""
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="branches")
    name = models.CharField(max_length=255, verbose_name="Название точки")
    address = models.CharField(max_length=500, verbose_name="Адрес")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Точка/Филиал магазина"
        verbose_name_plural = "Точки/Филиалы магазина"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.name} ({self.store.name})"


class SubscriptionPayment(models.Model):
    """История и заявки на оплату подписки BrainMart."""
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="subscription_payments")
    target_plan = models.CharField(
        max_length=25,
        choices=Store.SubscriptionPlan.choices,
        blank=True,
        default="",
        verbose_name="Оплачиваемый тариф",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=400000.00, verbose_name="Сумма оплаты")
    months = models.PositiveIntegerField(default=1, verbose_name="Срок (мес.)")
    paid_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата оплаты")
    period_start = models.DateField(null=True, blank=True, verbose_name="Начало периода")
    period_end = models.DateField(null=True, blank=True, verbose_name="Конец периода")
    payment_method = models.CharField(max_length=30, default="transfer", verbose_name="Способ оплаты")
    status = models.CharField(
        max_length=20,
        choices=[("pending", "Ожидает проверки"), ("completed", "Подтверждена"), ("rejected", "Отклонена")],
        default="completed",
        verbose_name="Статус"
    )
    transaction_id = models.CharField(max_length=100, blank=True, verbose_name="ID транзакции / комментарий")
    receipt_image = models.ImageField(upload_to="subscription_receipts/", null=True, blank=True, verbose_name="Скан / Чек перевода")

    class Meta:
        verbose_name = "Оплата подписки CRM"
        verbose_name_plural = "Оплаты подписок CRM"
        ordering = ["-paid_at"]

    def __str__(self):
        return f"Подписка {self.store.name} ({int(self.amount):,} сум до {self.period_end or 'не указано'})"



class Category(models.Model):
    """Категория товара: Для мальчиков, Для девочек, Обувь, Аксессуары и пользовательские категории."""
    store = models.ForeignKey(
        'Store', on_delete=models.CASCADE, null=True, blank=True,
        related_name="custom_categories", verbose_name="Магазин (пусто = общая категория)"
    )
    name = models.CharField(max_length=100, verbose_name="Название (RU)")
    name_uz = models.CharField(max_length=100, blank=True, default="", verbose_name="Название (UZ)")
    name_en = models.CharField(max_length=100, blank=True, default="", verbose_name="Название (EN)")
    image = models.ImageField(upload_to="categories/", null=True, blank=True, verbose_name="Изображение категории")
    image_url_fallback = models.CharField(max_length=500, blank=True, default="", verbose_name="URL изображения по умолчанию")
    icon = models.CharField(max_length=50, blank=True, default="", verbose_name="Иконка / символ")
    order = models.PositiveIntegerField(default=0, verbose_name="Порядок сортировки")

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["order", "id"]

    def __str__(self):
        return self.name

    @property
    def display_name(self):
        from django.utils import translation
        lang = (translation.get_language() or "ru")[:2].lower()
        if lang == "uz" and self.name_uz:
            return self.name_uz
        if lang == "en" and self.name_en:
            return self.name_en
        return self.name

    @property
    def effective_image_url(self):
        if self.image:
            try:
                return self.image.url
            except Exception:
                pass
        if self.image_url_fallback:
            return self.image_url_fallback

        name_low = (self.name or "").lower()
        keyword_fallbacks = [
            (["авто", "шин", "диск", "мотор", "масл", "auto", "car", "avto"], "https://images.unsplash.com/photo-1503376780353-7e6692767b70?auto=format&fit=crop&w=800&q=80"),
            (["одежд", "мода", "стил", "костюм", "мужск", "kiyim", "fashion", "clothes"], "https://images.unsplash.com/photo-1441984904996-e0b6ba687e04?auto=format&fit=crop&w=800&q=80"),
            (["мальчик", "o'g'il", "ogil", "boys"], "/static/img/categories/boys.jpg"),
            (["девоч", "qiz", "girls"], "/static/img/categories/girls.jpg"),
            (["обув", "кроссов", "туфл", "ботин", "кед", "oyoq", "shoes", "sneaker"], "/static/img/categories/shoes.jpg"),
            (["аксессуар", "сумк", "часы", "очки", "ремн", "украш", "aksessuar", "bag", "watch"], "/static/img/categories/accessories.jpg"),
            (["продукт", "питан", "еда", "напит", "сладост", "кофе", "чай", "food", "oziq"], "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=800&q=80"),
            (["электрон", "техник", "гаджет", "телефон", "смартфон", "ноутбук", "компьютер", "наушник", "apple", "tech", "elektron"], "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=800&q=80"),
            (["мебел", "дом", "интерьер", "декор", "посуд", "текстил", "home", "mebel", "uy"], "https://images.unsplash.com/photo-1586023492125-27b2c045efd7?auto=format&fit=crop&w=800&q=80"),
            (["красот", "здоров", "косметик", "парфюм", "уход", "макияж", "beauty", "go'zallik"], "https://images.unsplash.com/photo-1522335789203-aabd1fc54bc9?auto=format&fit=crop&w=800&q=80"),
            (["детск", "ребен", "малыш", "игруш", "kids", "baby", "bolalar"], "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=800&q=80"),
            (["спорт", "отдых", "фитнес", "тренаж", "туризм", "sport"], "https://images.unsplash.com/photo-1517836357463-d25dfeac3438?auto=format&fit=crop&w=800&q=80"),
            (["худи", "толстов", "свитшот", "hoodie", "sweatshirt"], "https://images.unsplash.com/photo-1556821840-3a63f95609a7?auto=format&fit=crop&w=800&q=80"),
            (["куртк", "пальто", "пуховик", "ветровк", "верхн", "jacket", "coat"], "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=800&q=80"),
            (["плать", "юбк", "блуз", "женск", "dress", "ayol"], "https://images.unsplash.com/photo-1496747611176-843222e1e57c?auto=format&fit=crop&w=800&q=80"),
            (["брюк", "джинс", "штан", "шорт", "pants", "jeans", "shim"], "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?auto=format&fit=crop&w=800&q=80"),
            (["футболк", "поло", "рубаш", "t-shirt", "shirt", "futbolka"], "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=800&q=80"),
            (["одежд", "мода", "стил", "костюм", "мужск", "kiyim", "fashion", "clothes"], "https://images.unsplash.com/photo-1441984904996-e0b6ba687e04?auto=format&fit=crop&w=800&q=80"),
        ]

        # Если это категория конкретного магазина, сначала пробуем взять реальное фото товара из этой категории
        if self.pk and self.store_id:
            try:
                prod_with_img = self.products.filter(is_active=True).exclude(main_image="").exclude(main_image__isnull=True).first()
                if prod_with_img and prod_with_img.main_image:
                    return prod_with_img.main_image.url
            except Exception:
                pass

        for keywords, url in keyword_fallbacks:
            if any(k in name_low for k in keywords):
                return url

        if self.pk:
            try:
                prod_with_img = self.products.filter(is_active=True).exclude(main_image="").exclude(main_image__isnull=True).first()
                if prod_with_img and prod_with_img.main_image:
                    return prod_with_img.main_image.url
            except Exception:
                pass

        return "/static/img/categories/boys.jpg"


class Product(models.Model):
    """
    Товар внутри магазина. Сам по себе не имеет остатков и точных размеров —
    это описывают дочерние ProductVariant (см. ниже).
    """
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="products"
    )
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, related_name="products"
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    main_image = models.ImageField(upload_to=product_image_upload_path, blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"

    def __str__(self):
        return f"{self.name} ({self.store.name})"

    @property
    def main_image_url(self):
        try:
            if self.main_image:
                return self.main_image.url
        except Exception:
            pass
        return ""

    @property
    def average_rating(self):
        reviews = self.reviews.filter(is_visible=True)
        if not reviews.exists():
            return 4.9
        from django.db.models import Avg
        avg = reviews.aggregate(Avg("rating"))["rating__avg"]
        return round(float(avg), 1) if avg else 4.9

    @property
    def reviews_count(self):
        return self.reviews.filter(is_visible=True).count()

    @property
    def old_price(self):
        """Расчетная старая зачеркнутая цена для коммерческого вида витрины."""
        try:
            return int(float(self.base_price) * 1.20)
        except (ValueError, TypeError):
            return 0

    @property
    def discount_percent(self):
        return "17"

    @property
    def formatted_base_price(self):
        try:
            return f"{int(self.base_price):,}".replace(",", " ")
        except (ValueError, TypeError):
            return str(self.base_price)

    @property
    def formatted_old_price(self):
        try:
            return f"{self.old_price:,}".replace(",", " ")
        except (ValueError, TypeError):
            return ""

    @property
    def installment_price(self):
        """Ежемесячный платеж в рассрочку (12 мес, как в Uzum Nasiya)."""
        try:
            return int(float(self.base_price) / 12)
        except (ValueError, TypeError):
            return 0

    @property
    def formatted_installment(self):
        try:
            val = self.installment_price
            return f"{val:,}".replace(",", " ") if val else ""
        except (ValueError, TypeError):
            return ""


class ProductVariant(models.Model):
    """
    Конкретная вариация товара: цвет + размер + сколько штук на складе.
    Именно эту модель ИИ-агент проверяет, когда клиент спрашивает
    "есть черное худи размера L?"
    """
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="variants"
    )
    image = models.ImageField(upload_to=variant_image_upload_path, null=True, blank=True)
    color = models.CharField(max_length=100, blank=True, default="")
    size = models.CharField(max_length=100, blank=True, default="")  # S, M, L, XL, 42, 205/55 R16, 128GB, 1 кг и т.д.
    sku = models.CharField(
        max_length=64, unique=True, help_text="Уникальный артикул варианта"
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    price_override = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Если нужна цена, отличная от base_price товара",
    )
    cost_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Себестоимость",
        help_text="Закупочная цена товара для расчёта чистой прибыли",
    )
    barcode = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        verbose_name="Штрихкод",
        help_text="Штрихкод для сканера в POS-терминале",
    )

    class Meta:
        verbose_name = "Вариант товара"
        verbose_name_plural = "Варианты товара"
        unique_together = ("product", "color", "size")

    def __str__(self):
        if self.color or self.size:
            return f"{self.product.name} / {self.color or '—'} / {self.size or '—'}"
        return self.product.name


    @property
    def final_price(self):
        from decimal import Decimal
        price = self.price_override if self.price_override is not None else (self.product.base_price if self.product else Decimal("0.00"))
        return price if price is not None else Decimal("0.00")

    @property
    def image_url(self):
        try:
            if self.image:
                return self.image.url
        except Exception:
            pass
        return ""

    @property
    def in_stock(self):
        return self.stock_quantity > 0


class Customer(models.Model):
    """
    Конечный покупатель. Он не регистрируется отдельно — мы создаём
    его автоматически, как только он впервые написал в Instagram Direct
    или оформил заказ через Telegram Mini App.
    """
    instagram_scoped_id = models.CharField(
        max_length=100,
        unique=True,
        help_text="ID пользователя в Instagram (уникален в рамках Meta API)",
    )
    full_name = models.CharField(max_length=255, blank=True)
    phone_number = models.CharField(max_length=20, blank=True, db_index=True)
    delivery_address = models.CharField(max_length=500, blank=True)
    # Telegram-данные клиента — заполняются при заказе через Telegram бота.
    # Нужны для: (1) отправки уведомлений о доставке, (2) показа @username продавцу.
    telegram_chat_id = models.CharField(
        max_length=64, blank=True, null=True, db_index=True,
        help_text="Chat ID клиента в Telegram — для отправки уведомлений",
    )
    telegram_username = models.CharField(
        max_length=100, blank=True,
        help_text="Username клиента в Telegram (без @), например 'ivan_buyer'",
    )
    # Предпочтительный язык клиента — выбирается в Telegram боте командой /lang
    language = models.CharField(
        max_length=5,
        default="uz",
        choices=[("ru", "Русский"), ("uz", "O'zbekcha"), ("en", "English")],
        help_text="Язык общения: ru / uz / en",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"

    def __str__(self):
        return self.full_name or self.instagram_scoped_id


class Conversation(models.Model):
    """Одна переписка: конкретный клиент <-> конкретный магазин в Instagram."""
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="conversations"
    )
    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, related_name="conversations"
    )
    is_handled_by_ai = models.BooleanField(
        default=True,
        help_text="False — если менеджер магазина забрал диалог себе вручную",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Переписка"
        verbose_name_plural = "Переписки"
        unique_together = ("store", "customer")

    def __str__(self):
        return f"{self.customer} <-> {self.store}"


class Message(models.Model):
    """Одно сообщение внутри переписки — от клиента, от ИИ или от менеджера."""

    class Sender(models.TextChoices):
        CUSTOMER = "customer", "Клиент"
        AI_AGENT = "ai_agent", "ИИ-агент"
        MANAGER = "manager", "Менеджер магазина"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.CharField(max_length=20, choices=Sender.choices)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ["created_at"]

    def __str__(self):
        return f"[{self.sender}] {self.text[:40]}"


class Order(models.Model):
    """Заказ, оформленный клиентом на маркетплейсе."""

    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Ожидает оплаты"
        PAID = "paid", "Оплачен"
        HANDED_TO_COURIER = "handed_to_courier", "Передан курьеру"
        DELIVERED = "delivered", "Доставлен"
        CANCELLED = "cancelled", "Отменён"

    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="orders")
    branch = models.ForeignKey(StoreBranch, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders", verbose_name="Точка (Филиал)")
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="orders"
    )
    status = models.CharField(
        max_length=30, choices=Status.choices, default=Status.PENDING_PAYMENT, db_index=True
    )
    delivery_address = models.CharField(max_length=500, blank=True, default="")
    # Координаты точки доставки — если клиент разрешил геолокацию в браузере,
    # заполняются автоматически (см. product_detail.html). Необязательные:
    # если клиент не дал доступ к геолокации, курьер работает по текстовому адресу.
    delivery_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_landmark = models.CharField(max_length=300, blank=True, default="", verbose_name="Ориентир для такси/курьера")
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    promo_code = models.CharField(max_length=50, blank=True, default="", verbose_name="Применённый промокод")
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Сумма скидки по промокоду")
    payment_method = models.CharField(
        max_length=20, blank=True, help_text="click / payme"
    )
    payment_transaction_id = models.CharField(max_length=255, blank=True, db_index=True)
    # Ссылка на отслеживание доставки (Яндекс.Доставка, Fargo и т.д.)
    # Продавец вставляет при передаче курьеру → клиент получает в Telegram
    tracking_url = models.URLField(max_length=500, blank=True)
    payment_receipt = models.ImageField(
        upload_to=order_receipt_upload_path,
        null=True,
        blank=True,
        verbose_name="Чек об оплате",
        help_text="Скриншот или квитанция перевода от покупателя",
    )
    payment_confirmed_by_customer = models.BooleanField(
        default=False,
        verbose_name="Покупатель подтвердил перевод",
    )
    assigned_manager = models.ForeignKey(
        "StoreManager",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name="Ответственный менеджер",
    )

    # Финансовые выплаты продавцу (97% продавцу, 3% Click эквайринг)
    class PayoutStatus(models.TextChoices):
        HELD = "held", "В холде (доставка)"
        READY = "ready", "Готов к выводу"
        PAID_OUT = "paid_out", "Выплачен продавцу"
        REFUNDED = "refunded", "Возвращён клиенту"

    processing_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=3.00,
        verbose_name="Эквайринг и переводы (%)",
        help_text="Банковский эквайринг Click (2%) + перевод на карту (1%)"
    )
    processing_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0.00,
        verbose_name="Сумма эквайринга и перевода (сум)"
    )
    seller_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0.00,
        help_text="Сумма к зачислению продавцу (сум) за вычетом эквайринга"
    )
    payout_status = models.CharField(
        max_length=20, choices=PayoutStatus.choices, default=PayoutStatus.HELD
    )

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Заказ #{self.id} — {self.store.name}"
    def recalculate_total(self):
        """Пересчитывает total_price с учётом скидки промокода продавца. Продавец получает 100% напрямую на карту."""
        from decimal import Decimal
        subtotal = Decimal(str(sum(item.subtotal for item in self.items.all())))
        disc = Decimal(str(self.discount_amount or 0))
        if disc < 0:
            disc = Decimal("0.00")
        if disc > subtotal:
            disc = subtotal
        total = max(Decimal("0.00"), subtotal - disc)
        self.discount_amount = disc
        self.total_price = total
        self.processing_percent = Decimal("0.00")
        self.processing_amount = Decimal("0.00")
        self.seller_amount = total
        self.save(update_fields=["total_price", "discount_amount", "processing_percent", "processing_amount", "seller_amount"])


    @property
    def delivery_map_url(self):
        """
        Ссылка на Google Maps с точкой доставки — курьер открывает
        прямо с телефона и сразу видит маршрут. None, если координат нет
        (клиент не разрешил геолокацию) — тогда курьер работает по адресу.
        """
        if self.delivery_latitude is None or self.delivery_longitude is None:
            return None
        return f"https://google.com/maps?q={self.delivery_latitude},{self.delivery_longitude}"

    def get_dispatch_distance_km(self):
        """Расстояние (в км) между клиентом и филиалом отгрузки."""
        if not self.delivery_latitude or not self.delivery_longitude:
            return None
        from core.working_views.views_branches import calculate_distance_km
        target_branch = self.branch
        if target_branch and target_branch.latitude and target_branch.longitude:
            return calculate_distance_km(self.delivery_latitude, self.delivery_longitude, target_branch.latitude, target_branch.longitude)
        if self.store and self.store.latitude and self.store.longitude:
            return calculate_distance_km(self.delivery_latitude, self.delivery_longitude, self.store.latitude, self.store.longitude)
        return None

    def get_estimated_taxi_fare(self):
        """Ориентировочная стоимость доставки такси (сум)."""
        dist = self.get_dispatch_distance_km()
        if dist is None:
            return 18000
        # Базовая посадка ~10 000 + ~2 200 сум за км
        return max(12000, int(10000 + dist * 2200))

    def get_estimated_taxi_mins(self):
        """Ориентировочное время доставки (минут)."""
        dist = self.get_dispatch_distance_km()
        if dist is None:
            return 25
        return max(10, int(dist * 2.8) + 7)


class PayoutTransaction(models.Model):
    """История выплат денег продавцам на карты Uzcard/Humo."""

    class Status(models.TextChoices):
        PROCESSING = "processing", "В обработке"
        SUCCESS = "success", "Успешно выплачено"
        FAILED = "failed", "Ошибка выплаты"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="payout_transactions")
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name="payouts")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Сумма выплаты")
    card_number = models.CharField(max_length=20, verbose_name="Карта получения")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROCESSING)
    provider_tx_id = models.CharField(max_length=255, blank=True, verbose_name="ID транзакции шлюза")
    error_message = models.TextField(blank=True, verbose_name="Текст ошибки (если failed)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Выплата продавцу"
        verbose_name_plural = "Выплаты продавцам"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Выплата #{self.id} — {self.store.name} ({int(self.amount)} сум)"



class OrderItem(models.Model):
    """Одна позиция в заказе — конкретный вариант товара и его количество."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    # Цену фиксируем на момент покупки, чтобы будущее изменение цены товара
    # не поменяло задним числом сумму старого заказа
    price_at_purchase = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = "Позиция заказа"
        verbose_name_plural = "Позиции заказа"

    def __str__(self):
        return f"{self.variant} x{self.quantity}"

    @property
    def subtotal(self):
        from decimal import Decimal
        return (self.price_at_purchase or Decimal("0.00")) * (self.quantity or 1)

class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to=product_gallery_upload_path)
    # Цвет, к которому относится это фото (пусто = общее фото товара)
    color = models.CharField(
        max_length=50, blank=True, default="",
        help_text="Цвет вариации, к которому относится это фото"
    )

    def __str__(self):
        if self.color:
            return f"Фото ({self.color}) для {self.product.name}"
        return f"Фото для {self.product.name}"


class StoreManager(models.Model):
    """
    Менеджер магазина — дополнительный человек, который получает уведомления
    о новых заказах в Telegram. У магазина может быть несколько менеджеров.
    Владелец (Store.telegram_chat_id) всегда получает уведомления отдельно.
    """
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="managers"
    )
    name = models.CharField(
        max_length=100,
        help_text="Имя менеджера, например 'Ахмед' или 'Дильноза'",
    )
    telegram_chat_id = models.CharField(
        max_length=64, blank=True,
        help_text="Заполняется автоматически при привязке через бота",
    )
    telegram_username = models.CharField(
        max_length=100, blank=True, default="",
        verbose_name="Telegram @username менеджера",
        help_text="Сохраняется автоматически при привязке через бота",
    )
    language = models.CharField(
        max_length=5,
        default="uz",
        choices=[("uz", "O'zbekcha"), ("ru", "Русский"), ("en", "English")],
        verbose_name="Язык уведомлений",
        help_text="На каком языке менеджер получает уведомления о заказах в Telegram",
    )
    telegram_link_token = models.CharField(
        max_length=64, unique=True, default=secrets.token_hex,
        help_text="Одноразовый токен для привязки Telegram менеджера",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Менеджер магазина"
        verbose_name_plural = "Менеджеры магазина"

    @property
    def display_contact(self):
        if self.telegram_username:
            username = self.telegram_username.lstrip("@")
            return f"@{username}"
        return self.name

    def __str__(self):
        return f"{self.name} ({self.store.name})"


class BroadcastCampaign(models.Model):
    """
    Маркетинговые рассылки через Telegram-бота по базе покупателей магазина.
    Позволяет отправлять промокоды, скидки, анонсы новых коллекций по сегментам.
    """
    class TargetSegment(models.TextChoices):
        ALL = "all", "Все клиенты магазина"
        VIP = "vip", "VIP клиенты (LTV > 500k сум или > 2 заказов)"
        SLEEPING = "sleeping", "Спящие клиенты (нет заказов > 30 дней)"
        NEW = "new", "Новички (1 заказ)"

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        SENDING = "sending", "Отправляется"
        COMPLETED = "completed", "Завершена"
        FAILED = "failed", "Ошибка"

    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="broadcasts"
    )
    title = models.CharField(max_length=255, verbose_name="Тема рассылки")
    message_text = models.TextField(verbose_name="Текст сообщения")
    target_segment = models.CharField(
        max_length=20,
        choices=TargetSegment.choices,
        default=TargetSegment.ALL,
        verbose_name="Сегмент аудитории"
    )
    button_text = models.CharField(
        max_length=100, blank=True, default="🛍 Открыть каталог",
        verbose_name="Текст кнопки"
    )
    button_url = models.CharField(
        max_length=500, blank=True,
        verbose_name="Ссылка для перехода"
    )
    recipients_count = models.PositiveIntegerField(default=0, verbose_name="Всего получателей")
    delivered_count = models.PositiveIntegerField(default=0, verbose_name="Успешно доставлено")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="Статус рассылки"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Telegram-Рассылка"
        verbose_name_plural = "Telegram-Рассылки"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Рассылка '{self.title}' ({self.store.name})"




class CashierProfile(models.Model):
    """Профиль кассира/менеджера для работы в POS-терминале."""
    class Role(models.TextChoices):
        CASHIER = "cashier", "Кассир (только продажи)"
        MANAGER = "manager", "Менеджер (склад и отчеты)"
        OWNER = "owner", "Владелец (все права)"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="cashiers")
    name = models.CharField(max_length=100, verbose_name="Имя сотрудника")
    pin_code = models.CharField(max_length=4, verbose_name="PIN-код для входа")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CASHIER, verbose_name="Роль")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Сотрудник (Кассир)"
        verbose_name_plural = "Сотрудники (Кассиры)"
        unique_together = ("store", "pin_code")

    def __str__(self):
        return f"{self.name} ({self.get_role_display()})"


class CashShift(models.Model):
    """Кассовая смена."""
    class Status(models.TextChoices):
        OPEN = "open", "Открыта"
        CLOSED = "closed", "Закрыта"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="shifts")
    cashier = models.ForeignKey(CashierProfile, on_delete=models.SET_NULL, null=True, related_name="shifts")
    opened_at = models.DateTimeField(auto_now_add=True, verbose_name="Время открытия")
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name="Время закрытия")
    start_cash = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Наличные на начало")
    closing_cash_actual = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Фактические наличные при закрытии")
    difference = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Разница (Недостача/Излишек)")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name="Статус смены")

    class Meta:
        verbose_name = "Кассовая смена"
        verbose_name_plural = "Кассовые смены"
        ordering = ["-opened_at"]

    def __str__(self):
        return f"Смена {self.id} ({self.store.name})"


class StockMovement(models.Model):
    """Движение товаров на складе (Приход, Списание, Возврат)."""
    class MovementType(models.TextChoices):
        RECEIPT = "receipt", "Приход (Закупка)"
        WRITE_OFF = "write_off", "Списание (Брак/Утеря)"
        RETURN = "return", "Возврат от покупателя"
        SALE = "sale", "Продажа"

    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices, verbose_name="Тип операции")
    quantity = models.IntegerField(verbose_name="Количество (со знаком)")
    author = models.ForeignKey(CashierProfile, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Сотрудник")
    reason = models.CharField(max_length=255, blank=True, verbose_name="Основание/Причина")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Движение товара"
        verbose_name_plural = "Движения товаров"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_movement_type_display()} {self.quantity} шт. ({self.variant.product.name})"

class ProductReview(models.Model):
    """Отзыв покупателя на товар."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews", verbose_name="Товар")
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviews", verbose_name="Заказ")
    customer_name = models.CharField(max_length=120, default="Покупатель", verbose_name="Имя покупателя")
    customer_phone = models.CharField(max_length=30, blank=True, verbose_name="Телефон покупателя")
    rating = models.PositiveSmallIntegerField(default=5, verbose_name="Оценка (1-5)")
    text = models.TextField(verbose_name="Текст отзыва")
    is_visible = models.BooleanField(default=True, verbose_name="Отображать на сайте")
    seller_reply = models.TextField(blank=True, default="", verbose_name="Ответ продавца")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        verbose_name = "Отзыв о товаре"
        verbose_name_plural = "Отзывы о товарах"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.rating}★ {self.product.name} ({self.customer_name})"


class PlatformSettings(models.Model):
    """Глобальные настройки маркетплейса BrainMart и привязка супер-админа."""
    superadmin_telegram_chat_id = models.CharField(
        max_length=64, blank=True, null=True,
        verbose_name="Telegram Chat ID Главного Администратора",
        help_text="Сюда приходят уведомления о новых заявках на открытие магазинов",
    )
    superadmin_telegram_username = models.CharField(
        max_length=100, blank=True, default="",
        verbose_name="Telegram Username Администратора",
    )
    superadmin_telegram_link_token = models.CharField(
        max_length=64, unique=True, default=secrets.token_hex,
        help_text="Токен для безопасной привязки Telegram супер-админа через бота",
    )
    notify_on_new_store = models.BooleanField(
        default=True,
        verbose_name="Уведомлять в Telegram о новых заявках магазинов",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Настройки платформы"
        verbose_name_plural = "Настройки платформы"

    def __str__(self):
        return f"Настройки платформы (Admin: @{self.superadmin_telegram_username or 'Не привязан'})"

    @classmethod
    def get_settings(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create()
        return obj


class ProductWaitlist(models.Model):
    """
    Лист ожидания (Waitlist):
    Фиксирует запросы покупателей в Telegram или Instagram на отсутствующие товары.
    Когда продавец добавляет подходящий товар, система автоматически отправляет
    уведомление клиенту с фото, ценой и персональной ссылкой на оформление заказа.
    """
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает поступления"
        NOTIFIED = "notified", "Уведомлен"
        CANCELLED = "cancelled", "Отменен"

    store = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name="waitlist_entries",
        verbose_name="Магазин",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="waitlist_entries",
        verbose_name="Клиент",
    )
    query_text = models.CharField(
        max_length=500,
        verbose_name="Запрос клиента (товар/размер)",
        help_text="Оригинальный текст вопроса клиента (например 'etik bormi 42 razmer')",
    )
    telegram_chat_id = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        verbose_name="Telegram Chat ID",
    )
    instagram_scoped_id = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Instagram Scoped ID",
    )
    language = models.CharField(
        max_length=5,
        default="uz",
        choices=[("uz", "O'zbekcha"), ("ru", "Русский"), ("en", "English")],
        verbose_name="Язык общения",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Статус",
    )
    notified_product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notified_waitlist_entries",
        verbose_name="Поступивший товар",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    notified_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата уведомления")

    class Meta:
        verbose_name = "Лист ожидания"
        verbose_name_plural = "Листы ожидания"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.customer} ждет '{self.query_text[:30]}' ({self.store.name}) [{self.get_status_display()}]"





class PromoBanner(models.Model):
    """
    Рекламные баннеры для магазинов и глобального маркетплейса.
    Отображаются в слайдере на витрине магазина и главной странице brainmart.uz.
    """
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, null=True, blank=True,
        related_name="promo_banners", verbose_name="Магазин (пусто = общий маркетплейс)"
    )
    title = models.CharField(max_length=255, verbose_name="Заголовок баннера")
    subtitle = models.CharField(max_length=255, blank=True, default="", verbose_name="Подзаголовок / Описание акции")
    badge = models.CharField(max_length=60, blank=True, default="", verbose_name="Бейдж акции (напр. 'СКИДКИ ДО -70%', '0% ОФИЦИАЛЬНАЯ ГАРАНТИЯ')")
    image = models.ImageField(upload_to="banners/", null=True, blank=True, verbose_name="Изображение баннера")
    target_category = models.ForeignKey(
        'Category', on_delete=models.SET_NULL, null=True, blank=True,
        related_name="promo_banners", verbose_name="Целевая категория"
    )
    link_url = models.CharField(max_length=500, blank=True, default="", verbose_name="Ссылка при клике (URL)")
    button_text = models.CharField(max_length=60, blank=True, default="Перейти к покупкам", verbose_name="Текст кнопки")
    bg_gradient = models.CharField(
        max_length=255,
        default="linear-gradient(135deg, #060709 0%, #002244 50%, #0066FF 100%)",
        verbose_name="CSS-градиент фона"
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен (показывается)")
    order = models.PositiveIntegerField(default=0, verbose_name="Порядок показа (0 = первый)")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        verbose_name = "Рекламный баннер"
        verbose_name_plural = "Рекламные баннеры"
        ordering = ["order", "-id"]

    def __str__(self):
        return f"{self.title} [{'Активен' if self.is_active else 'Выключен'}]"

    @property
    def effective_link_url(self):
        if self.target_category_id:
            return f"?category={self.target_category_id}"
        if self.link_url:
            return self.link_url
        return "#products-section"

    @classmethod
    def get_banners_for_store(cls, store=None):
        """Возвращает активные баннеры магазина или глобального маркетплейса."""
        if store:
            return list(cls.objects.filter(store=store, is_active=True).order_by("order", "-id"))
        return cls.get_active_banners()

    @classmethod
    def get_active_banners(cls):
        """
        Возвращает активные баннеры для главной страницы.
        Если в базе данных еще нет ни одного баннера, автоматически создает
        4 профессиональных рекламных баннера в черно-электрическом синем стиле.
        """
        active = list(cls.objects.filter(is_active=True).order_by("order", "-id"))
        if not active and not cls.objects.exists():
            default_banners = [
                {
                    "title": "БОЛЬШАЯ РАСПРОДАЖА 2026",
                    "subtitle": "Скидки до -70% на трендовые коллекции одежды, обуви и аксессуаров от топовых брендов",
                    "badge": "⚡ СКИДКИ ДО -70%",
                    "button_text": "Купить со скидкой 🛒",
                    "link_url": "/?category=1",
                    "bg_gradient": "linear-gradient(135deg, #060709 0%, #001F54 40%, #0066FF 85%, #00F0FF 100%)",
                    "order": 1,
                },
                {
                    "title": "APPLE & PRO ГАДЖЕТЫ",
                    "subtitle": "Оригинальные смартфоны, смарт-часы и ультрабуки с гарантией и быстрой доставкой по Ташкенту",
                    "badge": "⚡ ОФИЦИАЛЬНАЯ ГАРАНТИЯ",
                    "button_text": "Выбрать гаджет 📱",
                    "link_url": "/?category=3",
                    "bg_gradient": "linear-gradient(135deg, #05050B 0%, #0C1E40 45%, #2563EB 85%, #38BDF8 100%)",
                    "order": 2,
                },
                {
                    "title": "СЕЗОН АВТОТОВАРОВ & ШИНЫ",
                    "subtitle": "Шины Michelin, Pirelli, масла Motul и автоаксессуары от проверенных магазинов",
                    "badge": "🏎️ ТОП СЕЗОНА",
                    "button_text": "Подобрать шины 🛠️",
                    "link_url": "/?category=2",
                    "bg_gradient": "linear-gradient(135deg, #08090C 0%, #162035 45%, #1D4ED8 85%, #60A5FA 100%)",
                    "order": 3,
                },
                {
                    "title": "ОТКРОЙ СВОЙ МАГАЗИН В BRAINMART",
                    "subtitle": "Telegram CRM + ИИ-продавец 24/7 + витрина для вашего бизнеса. Запуск за 2 минуты!",
                    "badge": "🚀 ДЛЯ БИЗНЕСА",
                    "button_text": "Стать продавцом ✨",
                    "link_url": "/become-seller/",
                    "bg_gradient": "linear-gradient(135deg, #030712 0%, #1E3A8A 50%, #0284C7 85%, #06B6D4 100%)",
                    "order": 4,
                },
            ]
            for b_data in default_banners:
                cls.objects.create(**b_data)
            active = list(cls.objects.filter(is_active=True).order_by("order", "-id"))
        return active


# ---------------------------------------------------------------------------
# BrainMart Vision AI: Модели видеонаблюдения и офлайн-аналитики магазинов
# ---------------------------------------------------------------------------

class StoreCamera(models.Model):
    """Камера видеонаблюдения, подключенная к магазину продавца."""
    class CameraType(models.TextChoices):
        P2P_HIKVISION = "p2p_hikvision", "Hikvision / HiWatch / Ezviz (P2P по QR-коду)"
        P2P_DAHUA = "p2p_dahua", "Dahua / Imou (P2P DMSS по QR-коду)"
        TAPO = "tapo", "TP-Link Tapo (Wi-Fi камера)"
        RTSP = "rtsp", "IP-камера (RTSP / H.264)"
        ONVIF = "onvif", "ONVIF сетевая камера"
        WEBCAM = "webcam", "USB веб-камера на кассе"
        TEST_STREAM = "test_stream", "Тестовый демо-поток"

    class Zone(models.TextChoices):
        ENTRANCE = "entrance", "Входная группа (Подсчет посетителей)"
        CHECKOUT = "checkout", "Кассовая зона (Очереди и диалоги)"
        SHOWROOM = "showroom", "Торговый зал (Тепловая карта)"
        FITTING = "fitting", "Примерочные (Воронка примерки)"

    class Status(models.TextChoices):
        ONLINE = "online", "В сети (Online)"
        OFFLINE = "offline", "Не в сети (Offline)"
        TESTING = "testing", "Калибровка / Тест"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="cameras", verbose_name="Магазин")
    branch = models.ForeignKey(StoreBranch, on_delete=models.SET_NULL, null=True, blank=True, related_name="cameras", verbose_name="Филиал")
    name = models.CharField(max_length=150, default="Камера на входе", verbose_name="Название камеры")
    camera_type = models.CharField(max_length=30, choices=CameraType.choices, default=CameraType.RTSP, verbose_name="Тип подключения")
    zone = models.CharField(max_length=50, choices=Zone.choices, default=Zone.ENTRANCE, verbose_name="Зона магазина")
    rtsp_url = models.CharField(max_length=500, blank=True, default="", verbose_name="RTSP / Ссылка на поток")
    stream_username = models.CharField(max_length=100, blank=True, default="", verbose_name="Логин камеры")
    stream_password = models.CharField(max_length=100, blank=True, default="", verbose_name="Пароль камеры")
    # Поля быстрого подключения P2P по QR-коду (Hikvision / HiWatch / Ezviz / Dahua)
    serial_number = models.CharField(
        max_length=64, blank=True, default="",
        verbose_name="Серийный номер (S/N)",
        help_text="9-значный серийный номер с наклейки (например: F12345678)"
    )
    verification_code = models.CharField(
        max_length=32, blank=True, default="",
        verbose_name="Код верификации (Verification Code)",
        help_text="6-буквенный проверочный код с наклейки (например: ABCDEF)"
    )
    cloud_provider = models.CharField(
        max_length=50, blank=True, default="hikvision",
        verbose_name="P2P Облачный провайдер"
    )
    p2p_device_channel = models.PositiveSmallIntegerField(
        default=1,
        verbose_name="Канал регистратора (камера №1, 2...)"
    )
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    has_audio = models.BooleanField(default=True, verbose_name="Анализ речи / микрофон")
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.ONLINE, verbose_name="Статус")
    last_ping_at = models.DateTimeField(null=True, blank=True, verbose_name="Последний отклик")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата добавления")

    class Meta:
        verbose_name = "Камера магазина (Vision AI)"
        verbose_name_plural = "Камеры магазинов (Vision AI)"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.store.name} — {self.name} ({self.get_zone_display()})"


class CameraTrafficEvent(models.Model):
    """Почасовая статистика посещаемости магазина с камер наблюдения."""
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="traffic_events", verbose_name="Магазин")
    camera = models.ForeignKey(StoreCamera, on_delete=models.SET_NULL, null=True, blank=True, related_name="traffic_events", verbose_name="Камера")
    date = models.DateField(db_index=True, verbose_name="Дата")
    hour = models.PositiveSmallIntegerField(default=12, verbose_name="Час (0-23)")
    entries_count = models.PositiveIntegerField(default=0, verbose_name="Вошедшие посетители")
    exits_count = models.PositiveIntegerField(default=0, verbose_name="Вышедшие посетители")
    avg_dwell_seconds = models.PositiveIntegerField(default=0, verbose_name="Среднее время в магазине (сек)")

    class Meta:
        verbose_name = "Трафик посетителей (Vision AI)"
        verbose_name_plural = "Трафик посетителей (Vision AI)"
        unique_together = ("store", "camera", "date", "hour")
        ordering = ["-date", "-hour"]

    def __str__(self):
        return f"{self.store.name} | {self.date} {self.hour:02d}:00 | +{self.entries_count} чел."


class CustomerSpeechLog(models.Model):
    """Транскрипт и семантический анализ реплик покупателей у витрины или кассы."""
    class Category(models.TextChoices):
        PRICE_EXPENSIVE = "price_expensive", "Жалоба: Высокая цена / Qimmat"
        MISSING_SIZE = "missing_size", "Вопрос: Нет нужного размера / цвета"
        STAFF_SERVICE = "staff_service", "Оценка работы персонала"
        PRODUCT_QUALITY = "product_quality", "Качество ткани / товара"
        GENERAL = "general", "Общие вопросы и примерка"

    class Sentiment(models.TextChoices):
        NEGATIVE = "negative", "Негативная / Жалоба"
        NEUTRAL = "neutral", "Нейтральная"
        POSITIVE = "positive", "Позитивная / Похвала"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="speech_logs", verbose_name="Магазин")
    camera = models.ForeignKey(StoreCamera, on_delete=models.SET_NULL, null=True, blank=True, related_name="speech_logs", verbose_name="Камера")
    transcript = models.TextField(verbose_name="Текст реплики покупателя")
    category = models.CharField(max_length=50, choices=Category.choices, default=Category.GENERAL, verbose_name="Категория")
    sentiment = models.CharField(max_length=20, choices=Sentiment.choices, default=Sentiment.NEUTRAL, verbose_name="Тональность")
    language = models.CharField(max_length=10, default="uz", verbose_name="Язык (uz/ru)")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="Время реплики")

    class Meta:
        verbose_name = "Реплика покупателя (Аудио AI)"
        verbose_name_plural = "Реплики покупателей (Аудио AI)"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.store.name} [{self.category}]: {self.transcript[:40]}"


class DailyVisionReport(models.Model):
    """Ежедневный сводный отчет и стратегический анализ директора по продажам Gemini Flash-Lite."""
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="vision_reports", verbose_name="Магазин")
    date = models.DateField(db_index=True, verbose_name="Дата отчета")
    total_visitors = models.PositiveIntegerField(default=0, verbose_name="Всего посетителей")
    total_orders = models.PositiveIntegerField(default=0, verbose_name="Оплаченных заказов")
    conversion_rate = models.FloatField(default=0.0, verbose_name="Реальная конверсия (%)")
    avg_dwell_minutes = models.FloatField(default=0.0, verbose_name="Среднее время в зале (мин)")
    peak_hour = models.CharField(max_length=50, blank=True, default="", verbose_name="Пиковый час")
    audio_summary = models.TextField(blank=True, default="", verbose_name="Сводка разговоров и жалоб")
    gemini_recommendations = models.TextField(blank=True, default="", verbose_name="Анализ и рекомендации Gemini 2.5 Flash-Lite")
    telegram_sent = models.BooleanField(default=False, verbose_name="Отправлен в Telegram")
    telegram_sent_at = models.DateTimeField(null=True, blank=True, verbose_name="Время отправки в Telegram")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создан")

    class Meta:
        verbose_name = "Ежедневный отчет Vision AI"
        verbose_name_plural = "Ежедневные отчеты Vision AI"
        unique_together = ("store", "date")
        ordering = ["-date"]

    def __str__(self):
        return f"{self.store.name} | Отчет за {self.date} (Конверсия: {self.conversion_rate}%)"


from django.db.models.signals import pre_save
from django.dispatch import receiver

@receiver(pre_save, sender=Store)
def auto_delete_old_store_logo(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        old_obj = sender.objects.get(pk=instance.pk)
        if old_obj.logo and old_obj.logo != instance.logo:
            old_obj.logo.storage.delete(old_obj.logo.name)
    except Exception:
        pass


class PromoCode(models.Model):
    """Промокод, который создаёт сам продавец в своём Dashboard для своего магазина."""
    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Процент (%)"
        FIXED = "fixed", "Фиксированная сумма (сум)"

    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="promo_codes", verbose_name="Магазин"
    )
    code = models.CharField(max_length=50, db_index=True, verbose_name="Код промокода (напр. OSEN20)")
    discount_type = models.CharField(
        max_length=15, choices=DiscountType.choices, default=DiscountType.PERCENT, verbose_name="Тип скидки"
    )
    discount_value = models.DecimalField(
        max_digits=12, decimal_places=2, default=10, verbose_name="Размер скидки (% или сум)"
    )
    min_order_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Мин. сумма заказа (сум)"
    )
    max_uses = models.PositiveIntegerField(
        default=0, verbose_name="Лимит активаций (0 = без лимита)"
    )
    used_count = models.PositiveIntegerField(default=0, verbose_name="Использовано раз")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name="Действует до")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        verbose_name = "Промокод продавца"
        verbose_name_plural = "Промокоды продавцов"
        unique_together = ("store", "code")
        ordering = ["-created_at"]

    def __str__(self):
        val = f"{int(self.discount_value)}%" if self.discount_type == self.DiscountType.PERCENT else f"{int(self.discount_value):,} сум"
        return f"{self.code} (-{val}) [{self.store.name}]"

    def is_valid_now(self, subtotal=0) -> tuple[bool, str]:
        from django.utils import timezone
        from decimal import Decimal
        if not self.is_active:
            return False, "Промокод отключён продавцом."
        if self.expires_at and timezone.now() > self.expires_at:
            return False, "Срок действия промокода истёк."
        if self.max_uses > 0 and self.used_count >= self.max_uses:
            return False, "Лимит активаций этого промокода исчерпан."
        if Decimal(str(subtotal or 0)) < self.min_order_amount:
            return False, f"Промокод действует при заказе от {int(self.min_order_amount):,} сум."
        return True, ""

    def calculate_discount(self, subtotal) -> int:
        from decimal import Decimal
        sub = Decimal(str(subtotal or 0))
        if sub <= 0:
            return 0
        if self.discount_type == self.DiscountType.PERCENT:
            pct = min(Decimal("95"), max(Decimal("0"), self.discount_value))
            disc = (sub * pct) / Decimal("100")
        else:
            disc = self.discount_value
        return int(min(sub, max(Decimal("0"), disc)))
