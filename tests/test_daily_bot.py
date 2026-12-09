import datetime as dt
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import requests
from copilot import CopilotClient
from copilot.session_events import AssistantMessageData

from bazi_daily import build_message, month_period
from daily_bot import ask_copilot, main, send_telegram, split_message


class CalendarTests(unittest.TestCase):
    def test_solar_term_boundaries_at_7am(self):
        before = build_message(dt.date(2026, 2, 3))
        after = build_message(dt.date(2026, 2, 4))
        self.assertIn("Năm: Ất Tỵ\nTháng: Kỷ Sửu\nNgày: Mậu Thân", before)
        self.assertIn("Năm: Bính Ngọ\nTháng: Canh Dần\nNgày: Kỷ Dậu", after)
        self.assertIn("Tháng: Canh Dần", build_message(dt.date(2026, 3, 5)))
        self.assertIn("Tháng: Tân Mão", build_message(dt.date(2026, 3, 6)))

    def test_beijing_time_is_used_for_solar_terms(self):
        # Lập Hạ is 07:12 Beijing time on this date, before 07:00 in Vietnam.
        self.assertIn("Tháng: Đinh Tỵ", build_message(dt.date(2028, 5, 5)))

    def test_month_period_uses_actual_solar_term_and_vietnam_time(self):
        self.assertEqual(month_period(dt.date(2026, 3, 5)), "2026-02-04")
        self.assertEqual(month_period(dt.date(2026, 3, 6)), "2026-03-05")
        self.assertEqual(month_period(dt.date(2026, 3, 20)), "2026-03-05")
        self.assertEqual(month_period(dt.date(2028, 5, 5)), "2028-05-05")
        self.assertEqual(month_period(dt.date(2026, 2, 4)), "2026-02-04")
        self.assertEqual(month_period(dt.date(2031, 5, 5)), "2031-04-05")
        self.assertEqual(month_period(dt.date(2031, 5, 6)), "2031-05-05")


class TelegramTests(unittest.TestCase):
    def test_split_preserves_text_and_utf16_limit(self):
        text = "a" * 3999 + "😀" * 3000
        chunks = list(split_message(text))
        self.assertEqual("".join(chunks), text)
        self.assertTrue(all(len(chunk.encode("utf-16-le")) // 2 <= 4000 for chunk in chunks))

    @patch("daily_bot.requests.post")
    def test_bold_uses_utf16_entities_and_preserves_special_characters(self, post):
        post.return_value.json.return_value = {"ok": True}
        send_telegram("🌸 **Công việc:** A & B < 2. **lỗi", "test-token", "123", 42)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["text"], "🌸 Công việc: A & B < 2. **lỗi")
        self.assertEqual(payload["entities"], [{"type": "bold", "offset": 3, "length": 10}])

    @patch("daily_bot.requests.post")
    def test_bold_crossing_message_boundary_stays_bold(self, post):
        post.return_value.json.return_value = {"ok": True}
        send_telegram("a" * 3999 + "**😀xy**!", "test-token", "123", 42)
        first, second = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual(first["text"], "a" * 3999)
        self.assertEqual(first["entities"], [])
        self.assertEqual(second["text"], "😀xy!")
        self.assertEqual(second["entities"], [{"type": "bold", "offset": 0, "length": 4}])

        post.reset_mock()
        send_telegram("a" * 3999 + "**xyz**!", "test-token", "123", 42)
        first, second = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual(first["entities"], [{"type": "bold", "offset": 3999, "length": 1}])
        self.assertEqual(second["entities"], [{"type": "bold", "offset": 0, "length": 2}])

    @patch("daily_bot.requests.post")
    def test_every_chunk_targets_the_topic(self, post):
        post.return_value.json.return_value = {"ok": True}
        send_telegram("x" * 8001, "test-token", "123", 42)
        self.assertEqual(post.call_count, 3)
        for call in post.call_args_list:
            self.assertEqual(call.kwargs["json"]["chat_id"], "123")
            self.assertEqual(call.kwargs["json"]["message_thread_id"], 42)
        self.assertEqual("".join(call.kwargs["json"]["text"] for call in post.call_args_list), "x" * 8001)

    @patch("daily_bot.requests.post")
    def test_failed_chunk_stops_sending(self, post):
        ok = MagicMock()
        ok.json.return_value = {"ok": True}
        failed = MagicMock()
        failed.json.return_value = {"ok": False}
        post.side_effect = [ok, failed]
        with self.assertRaisesRegex(RuntimeError, "Telegram"):
            send_telegram("x" * 9000, "test-token", "123", 42)
        self.assertEqual(post.call_count, 2)

    @patch("daily_bot.requests.post")
    def test_request_error_does_not_expose_token(self, post):
        post.side_effect = requests.ConnectionError("https://example/botsecret")
        with self.assertRaises(RuntimeError) as error:
            send_telegram("hello", "secret", "123", 42)
        self.assertNotIn("secret", str(error.exception))
        self.assertIsNone(error.exception.__cause__)


class CopilotTests(unittest.IsolatedAsyncioTestCase):
    async def test_thread_id_is_required_and_validated_before_copilot(self):
        env = {"BAZI_PROFILE": "profile", "TG_TOKEN": "token", "TG_CHAT_ID": "123",
               "COPILOT_GITHUB_TOKEN": "copilot-token"}
        with patch("daily_bot.ask_copilot", new_callable=AsyncMock) as ask:
            for value in (None, "", "abc", "0", "-1"):
                with self.subTest(value=value), patch.dict("os.environ", env, clear=True):
                    if value is not None:
                        os.environ["TG_THREAD_ID"] = value
                    with self.assertRaisesRegex(RuntimeError, "TG_THREAD_ID"):
                        await main()
            ask.assert_not_awaited()

    async def test_main_passes_topic_id_to_telegram(self):
        env = {"BAZI_PROFILE": "profile", "TG_TOKEN": "token", "TG_CHAT_ID": "123",
               "TG_THREAD_ID": "42", "COPILOT_GITHUB_TOKEN": "copilot-token"}
        with patch.dict("os.environ", env, clear=True), \
             patch("daily_bot.ask_copilot", new_callable=AsyncMock, return_value="answer"), \
             patch("daily_bot.send_telegram") as send:
            await main()
            self.assertEqual(send.call_args.args[1:], ("token", "123", 42))

    async def test_monthly_reading_is_added_only_when_requested(self):
        env = {"BAZI_PROFILE": "profile", "TG_TOKEN": "token", "TG_CHAT_ID": "123",
               "TG_THREAD_ID": "42", "COPILOT_GITHUB_TOKEN": "copilot-token"}
        with patch.dict("os.environ", env, clear=True), \
             patch("daily_bot.ask_copilot", new_callable=AsyncMock, return_value="answer") as ask, \
             patch("daily_bot.send_telegram") as send:
            await main(dt.date(2026, 3, 6), include_monthly=True)
            prompt = ask.call_args.args[0]
            self.assertIn("Luận tháng Bát tự", prompt)
            self.assertIn("2026-03-05", prompt)
            self.assertIn("Tháng: Tân Mão", prompt)
            self.assertEqual(send.call_count, 1)
            await main(dt.date(2026, 3, 7))
            self.assertNotIn("Luận tháng Bát tự", ask.call_args.args[0])

    async def test_response_and_empty_response(self):
        session = AsyncMock()
        session.send_and_wait.return_value = SimpleNamespace(
            data=AssistantMessageData(content="  answer  ", message_id="1")
        )
        session.__aenter__.return_value = session
        async def enter(client):
            return client

        with patch.object(CopilotClient, "__aenter__", enter), \
             patch.object(CopilotClient, "__aexit__", new_callable=AsyncMock), \
             patch.object(CopilotClient, "create_session", new_callable=AsyncMock,
                          return_value=session) as create_session:
            self.assertEqual(await ask_copilot("prompt", "test-token"), "answer")
            create_session.assert_awaited_once_with(
                model="auto", tools={"available_tools": []}
            )
            session.send_and_wait.return_value = None
            with self.assertRaisesRegex(RuntimeError, "Copilot"):
                await ask_copilot("prompt", "test-token")


if __name__ == "__main__":
    unittest.main()
