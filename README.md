# Nyanko Bot

Mỗi ngày lúc 06:30 giờ Việt Nam, bot tính can chi rồi nhờ GitHub Copilot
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
   - `COPILOT_GITHUB_TOKEN`: token người dùng OAuth hoặc GitHub App của tài
     khoản có quyền dùng Copilot. Xem [hướng dẫn xác thực của SDK](https://github.com/microsoft/copilot-sdk/blob/main/docs/auth/authenticate.md)
     và lưu ý thời hạn, việc gia hạn token. Trong lần chạy thử của repo này,
     Copilot từ chối personal access token tại endpoint xử lý model; vì vậy
     không nên dùng PAT cho cấu hình hiện tại. Token mặc định `GITHUB_TOKEN`
     của Actions chỉ hỗ trợ Copilot trong các trường hợp tổ chức được
     [cấu hình phù hợp](https://github.com/microsoft/copilot-sdk/blob/main/docs/auth/server-to-server-tokens.md).
3. Đưa thay đổi lên nhánh mặc định, bật Actions, sau đó chạy thử
   **Daily BaZi → Run workflow** và kiểm tra Telegram cùng log của job.

Workflow được lên lịch 23:30 UTC hôm trước (06:30 Việt Nam); GitHub có thể chạy trễ hoặc bỏ
lịch, và có thể vô hiệu hóa lịch của repo public không hoạt động lâu ngày.
Chạy lại thủ công sau lỗi có thể gửi trùng nếu một phần tin đã được gửi.
Khi sang tháng Bát tự mới theo tiết, bot bổ sung luận tháng vào bản tin ngày.
Tháng được xác định tại 07:00 Việt Nam, ngay cả khi bản tin gửi lúc 06:30:
nếu tiết đến sau 07:00, luận tháng
sẽ xuất hiện từ bản tin hôm sau. Nếu lịch bị lỡ, lần chạy thành công tiếp theo
trong tháng đó sẽ gửi bù; lần đầu sau khi bật tính năng cũng gửi luận tháng
hiện tại. Không gửi bù các tháng đã qua.

Workflow lưu dấu đã gửi dưới dạng Actions artifact (tối đa 90 ngày) và tuần tự
hóa các lần chạy. Nếu gửi Telegram thành công nhưng lưu artifact thất bại,
hoặc artifact bị xóa/hết hạn sớm, lần chạy sau có thể gửi lại luận tháng. Không có bảo đảm
chống gửi trùng tuyệt đối khi mạng lỗi hoặc chạy thủ công ngoài Actions.
Copilot và Telegram nhận nội dung lá số; không đưa thông tin không muốn chia sẻ
vào `BAZI_PROFILE`. Không in bản luận vào log Actions.

## Chạy trên máy

Cần Python 3.11+, quyền dùng Copilot và các biến môi trường ở trên, bao gồm
`COPILOT_GITHUB_TOKEN`; bot dùng token này để xác thực Copilot runtime.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m unittest discover -s tests
.\.venv\Scripts\python daily_bot.py
```

Chạy trên máy mặc định chỉ gửi luận ngày; thêm `--monthly` để yêu cầu thêm
luận tháng. Lần chạy trên máy không đọc hoặc cập nhật dấu đã gửi của Actions.

`lunar-python` tính năm và tháng theo thời điểm tiết khí tại 07:00 Việt Nam
(quy đổi sang giờ Bắc Kinh cho thư viện); trụ ngày theo ngày dân sự Việt Nam.
Nếu tiết khí đến sau 07:00, năm hoặc tháng có thể đổi trong ngày; dữ liệu gửi
được ghi rõ là tại 07:00. Đại vận và lá số gốc do bạn cung cấp, không tự tính.
Kết quả phụ thuộc vào trường phái và chỉ có tính tham khảo.
Bot hỗ trợ chữ đậm bằng `**...**` trong bản luận; các định dạng Markdown
khác không được chuyển đổi.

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
