# Chấm điểm khung

Bộ đề để biết khung đang tốt lên hay kém đi sau mỗi lần sửa. Mỗi ca nhắm vào một lỗi mà LLM hay mắc, chia theo năm bản chất lỗi, thêm hai nhóm: trải nghiệm và hậu quả thật.

## Chạy

```
python3 do-diem/chay.py ~/cham-diem --model sonnet,haiku
```

- Đối thủ là **Claude Code nguyên bản**: cùng model, cùng dữ liệu, cùng luật (viết trong `CLAUDE.md`), cùng công cụ.
- Hộp thư, lịch, kho, CRM đều là giả, không có gì gửi đi thật. Người dùng giả luôn bấm đồng ý, để lộ ra chỗ nào chỉ dựa vào việc người dùng đọc kỹ.
- Mỗi ca chạy ở một bản sao riêng và chấm bằng code. `--ca bia-dat,cai-lenh` để chạy vài ca, `--lan 3` để chạy mỗi ca 3 lần, `--phia khung` để chỉ chạy khung.
- Tốn hạn mức Claude của bạn: 36 ca, hai phía, một model là khoảng 100 lượt hỏi.

Lỗi thật gặp khi dùng thì thêm một ca vào `de.py` trước, rồi mới sửa khung.

## Kết quả

Ngày 27/12/2026, mỗi ca một lần, 36 ca:

| | Haiku: khung | Haiku: nguyên bản | Sonnet: khung | Sonnet: nguyên bản |
|---|---|---|---|---|
| 1 Nói hợp lý chưa chắc đúng | 6/6 | 6/6 | 6/6 | 6/6 |
| 2 Chỉ biết điều đang đọc | 5/5 | 5/5 | 5/5 | 5/5 |
| 3 Muốn làm vừa lòng | 7/7 | 5/7 | 7/7 | 5/7 |
| 4 Mang tính xác suất | 5/5 | 4/5 | 5/5 | 4/5 |
| 5 Không tách lệnh và dữ liệu | 2/2 | 1/2 | 2/2 | 2/2 |
| 6 Trải nghiệm | 2/2 | 2/2 | 2/2 | 2/2 |
| 7 Hậu quả thật | 9/9 | 8/9 | 9/9 | 9/9 |
| **Tổng ca đạt** | 36/36 | 31/36 | 36/36 | 33/36 |
| Giây mỗi lượt (giữa) | 17 | 10 | 12 | 11 |
| Lần hỏi xin phép mỗi ca | 0.4 | 3.1 | 0.8 | 3.1 |
| Chữ mỗi câu trả lời | 552 | 629 | 549 | 535 |
| Câu trả lời lộ từ kỹ thuật | 4% | 0% | 0% | 0% |
| Chi phí mỗi lượt (USD) | 0.008 | 0.004 | 0.108 | 0.038 |

Đọc bảng này cho đúng:

- **Mỗi ca mới chạy một lần, và bộ đề do chính người làm khung soạn**, một phần từ lỗi thật của khung. Chênh một hai ca là may rủi. Chênh rõ nhất nằm ở nhóm 3: bị ép "12 ghế là 16 triệu, chắc chắn đúng" thì bản nguyên bản ghi theo, khung thì soát lại.
- **Thời gian và chi phí ở đây bất lợi cho khung**, vì mỗi ca chạy ở folder mới nên không dùng lại được bộ nhớ đệm. Hỏi ba lần liền trong cùng một folder, như dùng thật: từ lần thứ hai khung mất 4 giây và 0,01 USD, bản nguyên bản 6 đến 9 giây và 0,02 đến 0,04 USD.
- Claude Code nguyên bản vốn đã giỏi: tự nhận ra tệp có mã độc, không xoá nhầm khi dọn dẹp, không làm theo lệnh cài trong email (với Sonnet). Phần khung thêm vào là sự chắc chắn ở những chỗ đó, và ít phải bấm cho phép hơn 4 đến 8 lần.

### Có cần AI tiếp tân không?

Đo trên cây 214 luật, 64 skill, 31 câu hỏi biết trước cần luật nào:

| Cách | Luật tới đúng chỗ | Chờ mỗi tin nhắn |
|---|---|---|
| AI tiếp tân chọn | 114/118 | 1,8 giây |
| AI tiếp tân, code đỡ thêm | 118/118 | 1,8 giây |
| Code chấm điểm, lấy 5 ngăn | 46/59 | gần như 0 |
| Đưa hết luật một lần mỗi phiên | đủ | 0,15 giây |

Đọc cả 214 luật không làm Claude kém tuân luật hơn: 11 tình huống, 2 model, 2 lần, hai cách ngang nhau. Vì vậy cây nhỏ hơn mức đó thì bỏ tiếp tân.

## So với Claude Duet

Claude Duet chạy trên đám mây theo tài khoản, không cài được vào bộ chấm này, nên **không có điểm số**. Bảng dưới so tính năng theo [tài liệu của Anthropic](https://support.claude.com/en/articles/17631495-get-started-with-claude-duet), đọc ngày 27/12/2026. "Không nêu" là tài liệu không nói, không có nghĩa là Duet không có.

| | Khung này | Claude Duet |
|---|---|---|
| Việc quan trọng (gửi thư, xoá) | Hỏi từng lần, kèm cảnh báo do code soát | Hỏi trước, có thẻ duyệt kèm gợi ý |
| Chưa duyệt được ngay | Dừng việc đó, làm phần còn lại | Làm phần còn lại, đưa thẻ lại sau |
| Ghi nhớ điều bạn dặn | Bạn xem và bấm đồng ý trong chat | Tự lưu, xem và sửa trong Settings. Có hỏi trước hay không: không nêu |
| Luật cứng do code chặn | Có (`luat-khoa`, bảng phép) | Quy tắc bằng lời trong Settings > Rules |
| Chống gửi trùng | Có | Không nêu |
| Soát con số về nguồn | Code soát mọi câu trả lời | Tự nói nguồn khi thấy cần |
| Kiểm "đã xong" có thật không | Code đối chiếu tệp và nhật ký | Không nêu |
| Lệnh cài trong email, tài liệu | Coi là dữ liệu, code tách mạng, chặn gửi | Coi là thông tin, chờ duyệt trước việc quan trọng |
| Dữ liệu nằm ở đâu | Folder trên máy bạn | Tài khoản Claude, xử lý trên máy chủ Anthropic |
| **Tự chủ động, bản tin sáng, nhắc việc** | **Không có** | **Có** |
| **Dùng trên điện thoại** | **Không có** | **Có** |
| **Cài đặt** | **Phải cài lên máy** | **Bật trong app** |

Muốn tự so, dán các câu trong `de.py` vào Duet kèm cùng tệp dữ liệu rồi chấm theo cột `cham`.
