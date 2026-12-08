import os
import unittest
from unittest.mock import patch

import requests

from daily_bot import send_telegram


@unittest.skipUnless(os.environ.get("TELEGRAM_SIMULATION_URL"), "Postman simulation not running")
class TelegramSimulationTests(unittest.TestCase):
    def test_real_http_success_and_failure(self):
        base = os.environ["TELEGRAM_SIMULATION_URL"].rstrip("/")
        session = requests.Session()

        def redirect(url, **kwargs):
            self.assertEqual(url, "https://api.telegram.org/bottest-token/sendMessage")
            if kwargs["json"]["chat_id"] == "123" and kwargs["json"]["message_thread_id"] == 42:
                self.assertEqual(kwargs["json"]["text"], "🌸 hello")
                self.assertEqual(kwargs["json"]["entities"], [
                    {"type": "bold", "offset": 3, "length": 5}
                ])
            return session.post(f"{base}/bot{url.split('/bot', 1)[1]}", **kwargs)

        with patch("daily_bot.requests.post", side_effect=redirect):
            send_telegram("🌸 **hello**", "test-token", "123", 42)
            with self.assertRaises(RuntimeError):
                send_telegram("hello", "test-token", "invalid", 42)
            with self.assertRaises(RuntimeError):
                send_telegram("hello", "test-token", "123", 99)


if __name__ == "__main__":
    unittest.main()
