import json
import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import (
    BroadcastCampaign,
    Customer,
    Order,
    OrderItem,
    PlatformSettings,
    Product,
    ProductVariant,
    Store,
    StoreBranch,
    SubscriptionPayment,
)
from core.working_views.subscription_service import check_and_notify_all_subscriptions
from core.working_views.telegram_bot import TelegramWebhookView, _build_delivery_text
from core.working_views.views_branches import find_nearest_branch

User = get_user_model()


class BrainMartSubscriptionAndOnlineSellerTests(TestCase):
    def setUp(self):
        self.user_offline = User.objects.create_user(username="offline_owner", password="Password123!")
        self.offline_store = Store.objects.create(
            owner=self.user_offline,
            name="Offline Boutique",
            slug="offline-boutique",
            instagram_username="offline_boutique",
            phone_number="+998901112233",
            address="Ташкент, ул. Навои, 1",
            latitude=Decimal("41.299500"),
            longitude=Decimal("69.240100"),
            telegram_chat_id="555001",
            subscription_plan=Store.SubscriptionPlan.OFFLINE_SHOP,
        )
        self.branch1 = StoreBranch.objects.create(
            store=self.offline_store,
            name="Главный шоурум",
            address="Ташкент, ул. Навои, 1",
            latitude=Decimal("41.299500"),
            longitude=Decimal("69.240100"),
        )

        self.user_online_start = User.objects.create_user(username="online_start_owner", password="Password123!")
        self.online_start_store = Store.objects.create(
            owner=self.user_online_start,
            name="Insta Home Shop",
            slug="insta-home-shop",
            instagram_username="insta_home_shop",
            phone_number="+998901112244",
            telegram_chat_id="555002",
            subscription_plan=Store.SubscriptionPlan.ONLINE_START,
        )

        self.user_online_pro = User.objects.create_user(username="online_pro_owner", password="Password123!")
        self.online_pro_store = Store.objects.create(
            owner=self.user_online_pro,
            name="Pro Online Brand",
            slug="pro-online-brand",
            instagram_username="pro_online_brand",
            phone_number="+998901112255",
            telegram_chat_id="555003",
            subscription_plan=Store.SubscriptionPlan.ONLINE_PRO,
        )

    def test_broadcasts_get_and_post_work_without_field_error(self):
        cust = Customer.objects.create(
            instagram_scoped_id="tg_999111",
            telegram_chat_id="999111",
            full_name="Алишер",
            telegram_username="alisher_buyer",
        )
        Order.objects.create(
            store=self.online_start_store,
            customer=cust,
            total_price=Decimal("100000"),
            delivery_address="Ташкент",
        )

        self.client.force_login(self.user_online_start)
        get_resp = self.client.get(reverse("seller-broadcasts"))
        self.assertEqual(get_resp.status_code, 200)

        with patch("core.working_views.telegram_bot._send_telegram_message", return_value=True) as mock_send:
            post_resp = self.client.post(
                reverse("seller-broadcasts"),
                {
                    "action": "standard_broadcast",
                    "title": "Весенняя скидка",
                    "message_text": "Скидка 15% сегодня!",
                    "target_segment": "all",
                },
            )
        self.assertEqual(post_resp.status_code, 302)
        self.assertEqual(BroadcastCampaign.objects.filter(store=self.online_start_store).count(), 1)
        mock_send.assert_called_once()

    def test_telegram_quick_buy_callback_creates_customer_and_order(self):
        product = Product.objects.create(
            store=self.online_start_store,
            name="Худи Черный",
            base_price=Decimal("250000"),
            is_active=True,
        )
        variant = ProductVariant.objects.create(
            product=product,
            color="Black",
            size="L",
            stock_quantity=5,
        )

        callback = {
            "id": "cbq-1",
            "data": f"quick_buy_{variant.id}",
            "from": {"id": 888777, "first_name": "Тимур", "last_name": "Каримов", "username": "timur_k"},
            "message": {"chat": {"id": 888777}},
        }

        view = TelegramWebhookView()
        with patch("core.working_views.telegram_bot.requests.post"), patch(
            "core.working_views.telegram_bot._send_telegram_message", return_value=True
        ):
            view._handle_callback(callback)

        cust = Customer.objects.get(telegram_chat_id="888777")
        self.assertEqual(cust.full_name, "Тимур Каримов")
        self.assertEqual(cust.telegram_username, "timur_k")

        order = Order.objects.get(store=self.online_start_store, customer=cust)
        self.assertIsNone(order.branch)
        self.assertEqual(order.total_price, Decimal("250000"))
        self.assertEqual(OrderItem.objects.filter(order=order, variant=variant).count(), 1)

    def test_fee_breakdowns_and_subscription_reminders_for_all_plans(self):
        # 1. online_start -> 30 000
        bd_start = self.online_start_store.get_subscription_fee_breakdown()
        self.assertEqual(bd_start["total_fee"], 30000)
        self.assertTrue(self.online_start_store.is_online_only)

        # 2. online_pro -> 50 000
        bd_pro = self.online_pro_store.get_subscription_fee_breakdown()
        self.assertEqual(bd_pro["total_fee"], 50000)
        self.assertTrue(self.online_pro_store.is_online_only)

        # 3. offline_shop 1 branch -> 400 000; 3 branches -> 700 000
        self.assertEqual(self.offline_store.get_subscription_fee_breakdown()["total_fee"], 400000)
        StoreBranch.objects.create(store=self.offline_store, name="Филиал 2", address="Чиланзар")
        StoreBranch.objects.create(store=self.offline_store, name="Филиал 3", address="Юнусабад")
        bd_off3 = self.offline_store.get_subscription_fee_breakdown()
        self.assertEqual(bd_off3["total_fee"], 700000)

        target_date = timezone.now().date() + timedelta(days=3)
        Store.objects.update(subscription_paid_until=target_date, subscription_warning_sent_stage="")

        sent = {}

        def _capture_send(cid, text, **kwargs):
            sent[str(cid)] = text
            return True

        with patch("core.working_views.subscription_service._send_telegram_message", side_effect=_capture_send):
            res = check_and_notify_all_subscriptions()

        self.assertEqual(res["checked"], 3)
        self.assertIn("30 000", sent["555002"])
        self.assertNotIn("точка", sent["555002"].lower())
        self.assertIn("50 000", sent["555003"])
        self.assertIn("700 000", sent["555001"])
        self.assertIn("150 000", sent["555001"])

    def test_online_only_registration_skips_branches_and_delivery_hides_filial(self):
        with tempfile.TemporaryDirectory() as tmp_media, override_settings(MEDIA_ROOT=tmp_media):
            receipt = SimpleUploadedFile("reg_receipt.jpg", b"\xff\xd8\xff\xe0regreceipt", content_type="image/jpeg")
            with patch("core.working_views.telegram_bot._send_telegram_photo", return_value=True), patch(
                "core.tasks.notify_superadmin_about_new_store_task.delay"
            ):
                resp = self.client.post(
                    reverse("seller-register"),
                    {
                        "username": "new_online_seller",
                        "password": "StrongPassword123",
                        "store_name": "Domashniy Brend",
                        "slug": "domashniy-brend",
                        "phone_number": "+998907778899",
                        "payout_card": "8600123456789012",
                        "payout_card_holder": "TEST SELLER",
                        "is_online_only": "1",
                        "subscription_plan": "online_start",
                        "address": "",
                        "subscription_receipt": receipt,
                    },
                )

        self.assertEqual(resp.status_code, 302)
        new_store = Store.objects.get(slug="domashniy-brend")
        self.assertTrue(new_store.is_online_only)
        self.assertEqual(new_store.subscription_plan, Store.SubscriptionPlan.ONLINE_START)
        self.assertEqual(new_store.branches.count(), 0)
        self.assertEqual(int(new_store.current_tier_fee), 30000)
        self.assertEqual(SubscriptionPayment.objects.filter(store=new_store, status="pending").count(), 1)

        # find_nearest_branch must NOT auto-create branches for online-only stores
        branch, dist = find_nearest_branch(new_store, delivery_latitude=41.3, delivery_longitude=69.2)
        self.assertIsNone(branch)
        self.assertIsNone(dist)
        self.assertEqual(new_store.branches.count(), 0)

        cust = Customer.objects.create(instagram_scoped_id="tg_cust_online", telegram_chat_id="123456")
        order = Order.objects.create(
            store=new_store,
            customer=cust,
            total_price=Decimal("100000"),
            delivery_address="ул. Шота Руставели, 10",
            delivery_latitude=41.29,
            delivery_longitude=69.25,
        )
        delivery_txt = _build_delivery_text(order, "ru")
        self.assertNotIn("филиал", delivery_txt.lower())

        # Branches dashboard shows online info without creating any StoreBranch
        self.client.force_login(new_store.owner)
        br_resp = self.client.get(reverse("seller-branches"))
        self.assertEqual(br_resp.status_code, 200)
        self.assertEqual(new_store.branches.count(), 0)

    def test_plan_feature_gating_receipt_mandatory_and_upgrade_approval(self):
        # online_start blocks custom bot & custom design (403)
        self.client.force_login(self.user_online_start)
        theme_resp = self.client.post(
            reverse("api-set-store-theme"),
            data=json.dumps({"theme_style": "apple_clean"}),
            content_type="application/json",
        )
        self.assertEqual(theme_resp.status_code, 403)

        with patch("core.working_views.telegram_bot.setup_store_telegram_bot") as mock_bot:
            bot_resp = self.client.post(
                reverse("seller-settings"),
                {"action": "connect_custom_bot", "telegram_bot_token": "123456:FAKE"},
            )
            self.assertEqual(bot_resp.status_code, 302)
            mock_bot.assert_not_called()

        # online_pro allows custom theme change
        self.client.force_login(self.user_online_pro)
        pro_theme_resp = self.client.post(
            reverse("api-set-store-theme"),
            data=json.dumps({"theme_style": "apple_clean"}),
            content_type="application/json",
        )
        self.assertEqual(pro_theme_resp.status_code, 200)

        # Finance pay_subscription_transfer rejects missing receipt_image
        self.client.force_login(self.user_online_start)
        no_receipt_resp = self.client.post(
            reverse("seller-finance"),
            {
                "action": "pay_subscription_transfer",
                "target_plan": "online_pro",
                "months": "1",
                "transaction_id": "TX1",
            },
        )
        self.assertEqual(no_receipt_resp.status_code, 302)
        self.assertEqual(SubscriptionPayment.objects.filter(store=self.online_start_store).count(), 0)

        # Uploading receipt_image succeeds and notifies superadmin, then sub_approve_ upgrades plan
        with tempfile.TemporaryDirectory() as tmp_media, override_settings(MEDIA_ROOT=tmp_media):
            receipt = SimpleUploadedFile("upgrade_check.jpg", b"\xff\xd8\xff\xe0upgradecheck", content_type="image/jpeg")
            with patch("core.working_views.telegram_bot._send_telegram_photo", return_value=True) as mock_photo:
                ok_resp = self.client.post(
                    reverse("seller-finance"),
                    {
                        "action": "pay_subscription_transfer",
                        "target_plan": "online_pro",
                        "months": "1",
                        "transaction_id": "UPGRADE-50K",
                        "receipt_image": receipt,
                    },
                )
            self.assertEqual(ok_resp.status_code, 302)
            mock_photo.assert_called_once()

            payment = SubscriptionPayment.objects.get(store=self.online_start_store, target_plan="online_pro")
            self.assertEqual(payment.amount, Decimal("50000"))
            self.assertEqual(payment.status, "pending")

            PlatformSettings.get_settings()
            view = TelegramWebhookView()
            with patch("core.working_views.telegram_bot.requests.post"), patch(
                "core.working_views.telegram_bot._send_telegram_message", return_value=True
            ):
                view._handle_callback(
                    {
                        "id": "cbq-approve",
                        "data": f"sub_approve_{payment.id}",
                        "from": {"id": 1821219115},
                        "message": {"chat": {"id": 1821219115}},
                    }
                )

            self.online_start_store.refresh_from_db()
            payment.refresh_from_db()
            self.assertEqual(payment.status, "completed")
            self.assertEqual(self.online_start_store.subscription_plan, Store.SubscriptionPlan.ONLINE_PRO)
            self.assertTrue(self.online_start_store.can_use_custom_bot)
            self.assertTrue(self.online_start_store.can_use_custom_design)
            self.assertTrue(self.online_start_store.is_online_only)

    def test_become_seller_page_displays_new_tariffs_only(self):
        resp = self.client.get("/ru/become-seller/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("30 000", html)
        self.assertIn("50 000", html)
        self.assertIn("400 000", html)
        self.assertIn("150 000", html)
        self.assertNotIn("590 000", html)
        self.assertNotIn("990 000", html)
        self.assertNotIn("1 690 000", html)
