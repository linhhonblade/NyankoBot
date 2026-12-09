import asyncio
import argparse
import datetime as dt
import os
import re
from tempfile import TemporaryDirectory
from typing import TypedDict

import requests
from copilot import CopilotClient, RuntimeConnection
from copilot.session_events import AssistantMessageData

from bazi_daily import VIETNAM, build_message, month_period

PROMPT = """Bạn là chuyên gia bát tự. Luận chi tiết vận hôm nay bằng tiếng Việt.

Thông tin lá số và hoàn cảnh:
{profile}

Dữ liệu đã tính sẵn lúc 07:00 giờ Việt Nam (KHÔNG tính lại):
{facts}

Yêu cầu:
1. Phân tích công việc, tiền bạc, quan hệ/tình cảm, sức khỏe/tinh thần.
2. Nêu việc nên làm và nên tránh, kèm khung giờ nếu hợp lý.
3. Giữ giọng thẳng thắn, không an ủi quá mức; phần luận ngày dưới 400 từ.
4. Không tự khẳng định các dữ liệu lịch chưa được cung cấp; xem đây là
   nội dung tham khảo, không thay thế tư vấn y tế hay tài chính.
5. Để định dạng Telegram, chỉ dùng **chữ đậm** cho tiêu đề; không dùng các
   cú pháp Markdown khác. Dùng gạch đầu dòng và xuống dòng cho nội dung."""

MONTHLY_INSTRUCTIONS = """

Bổ sung mục **Luận tháng Bát tự**, tách rõ với phần luận ngày ở trên.
Đây là lần đầu gửi luận cho tháng Bát tự hiện tại, bắt đầu từ ngày {period}
theo tiết khí và giờ Việt Nam. Phân tích xu hướng trong cả tháng về công việc,
tài chính, quan hệ và sức khỏe/tinh thần; nêu điều nên làm, nên tránh.
Chỉ dùng trụ năm, tháng đã cho và lá số được cung cấp; không tự tính can chi
hoặc khẳng định chính xác ngày kết thúc tháng. Mục luận tháng dưới 400 từ."""


class BoldEntity(TypedDict):
    type: str
    offset: int
    length: int


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Thiếu biến môi trường {name}")
    return value


async def ask_copilot(prompt: str, github_token: str) -> str:
    with TemporaryDirectory(prefix="nyanko-copilot-") as directory:
        runtime = RuntimeConnection.for_default(base_directory=directory)
        async with CopilotClient(
            mode="empty", runtime=runtime,
            github={"token": github_token, "use_logged_in_user": False},
        ) as client:
            async with await client.create_session(
                model="auto", tools={"available_tools": []}
            ) as session:
                response = await session.send_and_wait(prompt, timeout=180)
    if not response or not isinstance(response.data, AssistantMessageData):
        raise RuntimeError("Copilot không trả về nội dung")
    answer = response.data.content.strip()
    if not answer:
        raise RuntimeError("Copilot trả về nội dung trống")
    return answer


def split_message(text: str, limit: int = 4000):
    chunk = []
    size = 0
    for char in text:
        units = len(char.encode("utf-16-le")) // 2
        if size + units > limit:
            yield "".join(chunk)
            chunk, size = [], 0
        chunk.append(char)
        size += units
    if chunk:
        yield "".join(chunk)


def bold_entities(text: str) -> tuple[str, list[BoldEntity]]:
    parts = []
    entities: list[BoldEntity] = []
    offset = 0
    last_end = 0
    for match in re.finditer(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", text):
        prefix = text[last_end:match.start()]
        bold = match.group(1)
        parts.extend((prefix, bold))
        offset += len(prefix.encode("utf-16-le")) // 2
        length = len(bold.encode("utf-16-le")) // 2
        entities.append({"type": "bold", "offset": offset, "length": length})
        offset += length
        last_end = match.end()
    parts.append(text[last_end:])
    return "".join(parts), entities


def send_telegram(text: str, token: str, chat_id: str, thread_id: int) -> None:
    text, entities = bold_entities(text)
    chunk_start = 0
    for chunk in split_message(text):
        chunk_size = len(chunk.encode("utf-16-le")) // 2
        chunk_end = chunk_start + chunk_size
        chunk_entities = []
        for entity in entities:
            start = max(chunk_start, entity["offset"])
            end = min(chunk_end, entity["offset"] + entity["length"])
            if start < end:
                chunk_entities.append({"type": "bold", "offset": start - chunk_start, "length": end - start})
        chunk_start = chunk_end
        try:
            response = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "message_thread_id": thread_id,
                      "text": chunk, "entities": chunk_entities},
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException:
            # Requests exceptions may contain the bot token in the URL.
            raise RuntimeError("Gửi Telegram thất bại (lỗi HTTP hoặc kết nối)") from None
        except ValueError:
            raise RuntimeError("Telegram trả về JSON không hợp lệ") from None
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            raise RuntimeError("Telegram từ chối tin nhắn")


async def main(day: dt.date | None = None, include_monthly: bool = False) -> None:
    profile = required_env("BAZI_PROFILE")
    token = required_env("TG_TOKEN")
    chat_id = required_env("TG_CHAT_ID")
    github_token = required_env("COPILOT_GITHUB_TOKEN")
    try:
        thread_id = int(required_env("TG_THREAD_ID"))
    except ValueError:
        raise RuntimeError("TG_THREAD_ID phải là số nguyên") from None
    if thread_id <= 0:
        raise RuntimeError("TG_THREAD_ID phải là số nguyên dương")
    day = day or dt.datetime.now(VIETNAM).date()
    facts = build_message(day)
    prompt = PROMPT.format(profile=profile, facts=facts)
    if include_monthly:
        prompt += MONTHLY_INSTRUCTIONS.format(period=month_period(day))
    answer = await ask_copilot(prompt, github_token)
    send_telegram(f"{facts}\n\n{answer}", token, chat_id, thread_id)
    print("Telegram message sent.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", type=dt.date.fromisoformat)
    parser.add_argument("--monthly", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.date, args.monthly))
