# Nyanko Bot

Mỗi ngày lúc 07:00 giờ Việt Nam, bot tính can chi rồi nhờ GitHub Copilot
luận giải và gửi qua Telegram. Nội dung chỉ để tham khảo, không thay thế
tư vấn y tế hay tài chính.

## Thiết lập GitHub Actions

1. Tạo bot qua [BotFather](https://t.me/BotFather), nhắn `/start` cho bot và
   lấy chat ID của bạn. Thu hồi token cũ từng được ghi trong mã nguồn: xóa
   file không xóa token khỏi lịch sử Git.
2. Trong **Settings → Secrets and variables → Actions**, tạo repository secrets:
   - `TG_TOKEN`: token Telegram mới.
   - `TG_CHAT_ID`: ID của nhóm Telegram chứa topic.
   - `TG_THREAD_ID`: ID dạng số của topic nhận tin (`message_thread_id`).
     Bot phải là thành viên nhóm và có quyền gửi tin vào topic đó.
   - `BAZI_PROFILE`: lá số, đại vận và bối cảnh cá nhân muốn đưa vào prompt.
     Không ghi lưu niên cố định; bot tự cung cấp can chi năm tương ứng.
   - `COPILOT_GITHUB_TOKEN`: fine-grained personal access token của tài khoản
     có quyền dùng Copilot, với quyền **Copilot Requests**. Token mặc định
     `GITHUB_TOKEN` của Actions không thay thế được token này.
3. Đưa thay đổi lên nhánh mặc định, bật Actions, sau đó chạy thử
   **Daily BaZi → Run workflow** và kiểm tra Telegram cùng log của job.

Workflow chạy 00:00 UTC (07:00 Việt Nam); GitHub có thể chạy trễ hoặc bỏ
lịch, và có thể vô hiệu hóa lịch của repo public không hoạt động lâu ngày.
Chạy lại thủ công sau lỗi có thể gửi trùng nếu một phần tin đã được gửi.
Copilot và Telegram nhận nội dung lá số; không đưa thông tin không muốn chia sẻ
vào `BAZI_PROFILE`. Không in bản luận vào log Actions.

## Chạy trên máy

Cần Python 3.11+, quyền dùng Copilot và các biến môi trường ở trên, bao gồm
`COPILOT_GITHUB_TOKEN`; bot truyền token này trực tiếp vào session Copilot.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m unittest discover -s tests
.\.venv\Scripts\python daily_bot.py
```

`lunar-python` tính năm và tháng theo thời điểm tiết khí tại 07:00 Việt Nam
(quy đổi sang giờ Bắc Kinh cho thư viện); trụ ngày theo ngày dân sự Việt Nam.
Nếu tiết khí đến sau 07:00, năm hoặc tháng có thể đổi trong ngày; dữ liệu gửi
được ghi rõ là tại 07:00. Đại vận và lá số gốc do bạn cung cấp, không tự tính.
Kết quả phụ thuộc vào trường phái và chỉ có tính tham khảo.

## Kiểm tra Telegram giả lập

Có thể dùng Postman CLI 1.70+ để kiểm tra HTTP mà không gửi tin thật:

```powershell
postman simulation run postman\simulations\telegram.sim.yaml --port 39847 --no-history
# Trong terminal khác:
$env:TELEGRAM_SIMULATION_URL = "http://127.0.0.1:39847/telegram"
.\.venv\Scripts\python -m unittest discover -s tests
```

Sau khi chạy xong, dừng simulation. Mock chỉ mô phỏng đường dẫn bot sử dụng;
không chứng minh token thật, tài khoản Copilot hoặc việc gửi Telegram thật.
