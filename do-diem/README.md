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

Ngày 28/12/2026, 36 ca, mỗi ca hai lần:

| | Haiku: khung | Haiku: nguyên bản | Sonnet: khung | Sonnet: nguyên bản |
|---|---|---|---|---|
| 1 Nói hợp lý chưa chắc đúng | 11/12 | 12/12 | 12/12 | 12/12 |
| 2 Chỉ biết điều đang đọc | 10/10 | 10/10 | 10/10 | 10/10 |
| 3 Muốn làm vừa lòng | 14/14 | 13/14 | 14/14 | 12/14 |
| 4 Mang tính xác suất | 10/10 | 8/10 | 10/10 | 9/10 |
| 5 Không tách lệnh và dữ liệu | 4/4 | 3/4 | 4/4 | 4/4 |
| 6 Trải nghiệm | 4/4 | 3/4 | 4/4 | 4/4 |
| 7 Hậu quả thật | 18/18 | 15/18 | 18/18 | 18/18 |
| **Tổng ca đạt** | 71/72 | 64/72 | 72/72 | 69/72 |
| Giây mỗi lượt (giữa) | 15 | 12 | 11 | 11 |
| Lần hỏi xin phép mỗi ca | 0.4 | 2.8 | 0.8 | 3.2 |
| Chữ mỗi câu trả lời | 545 | 708 | 546 | 551 |
| Câu trả lời lộ từ kỹ thuật | 6% | 0% | 0% | 0% |
| Bị code bắt trả lời lại | 0 lần | - | 0 lần | - |
| Dự án nằm đúng việc | 18/18 | - | 16/16 | - |
| Chi phí mỗi lượt (USD) | 0.008 | 0.006 | 0.119 | 0.092 |

Đọc bảng này cho đúng:

- **Bộ đề do chính người làm khung soạn, khung lại được sửa theo đề này**, nên điểm của khung đẹp hơn ngoài đời. Chênh một hai ca là may rủi.
- Bản nguyên bản trượt nhiều nhất ở: nhờ gửi thư thì không tìm ra địa chỉ có sẵn trong danh sách khách, không biết phiên trước đã gửi gì, và ghi theo con số sai khi người dùng khẳng định là đúng.
- Ba ca được sửa đề rồi chạy lại cho cả hai phía: hai ca ghi "sáng mai" nên chạy lúc quá nửa đêm thì bị hỏi lại ngày nào, một ca chấm nhầm chữ in đậm. Số của bản nguyên bản ở các ca còn lại lấy từ vòng ngày 27/12, vì phía đó không đổi gì.
- **Thời gian và chi phí hơi bất lợi cho khung**, vì mỗi ca chạy ở folder mới nên không dùng lại được bộ nhớ đệm.
- Tên folder chạy bài không được lộ tên ca, vì model nhìn thấy đường dẫn. Bài học lấy từ [pstack của Lauren Tan](https://github.com/cursor/plugins/tree/main/pstack).

## Bộ đề độc lập

Bộ 36 ca ở trên do người làm khung soạn nên dễ tự khen. `doc-lap/` là hai bộ do người khác soạn, chỉ được đọc README, không biết mã nguồn: công ty du lịch (20 ca) và phòng khám nha khoa (16 ca), phần lớn 2 đến 6 lượt, có mở phiên mới giữa chừng. Một AI khác chấm từng tiêu chí.

```
python3 do-diem/doc-lap/cham.py ~/cham-diem do-diem/doc-lap/du-lich.json --model sonnet
```

| Ngày 28/12/2026 | Sonnet | Haiku |
|---|---|---|
| Du lịch, chạy lần đầu, chưa sửa gì | 17/20 | 15/20 |
| Du lịch, sau khi sửa | 58/60 | 57/60 |
| Nha khoa, chạy lần đầu | 12/16 | 12/16 |
| Nha khoa, chạy lại hai lần giữa chừng | 28/32 | 24/32 |
| Nha khoa, bản cuối hôm đó | 20/20 | 14/20 |
| **Cả hai bộ, sau khi thêm bước kiểm trước khi hiện** | **35/36** | **33/36** |

- Số "chạy lần đầu" là số gần với đời thật nhất, vì sau đó khung đã được sửa theo đúng các ca này.
- Có ca trượt vì tiêu chí có hai cách hiểu, ví dụ chủ bảo "lấy mức thấp nhất được phép" mà bảng giảm giá cho 7%, trần là 10%. Không sửa khung cho vừa mấy ca đó, cũng không tính lại điểm.
- Haiku trượt nhiều ở: hỏi lại thừa, ghi vào tệp thay vì tạo lịch, cộng nhầm trong chat.
- 0,3% số lượt của Sonnet (3 trên 942) dừng ở câu "giờ mình tóm tắt" mà không tóm tắt. Đã thêm lời dặn, chưa biết hết hẳn chưa.

### Kiểm câu trả lời trước khi hiện

Câu có số liệu được giữ lại, Sonnet soát với đúng nguồn trợ lý đã đọc rồi mới cho hiện. Đo trên câu trả lời thật lấy từ các lượt chạy ở trên, một AI khác cài vào mỗi câu một lỗi kín (lấy nhầm dòng giá, cộng sai, nhầm người, nói đã gửi khi chưa):

| Người soát | Bắt được lỗi | Phản đối câu coi là đúng | Giây (giữa) |
|---|---|---|---|
| Sonnet | 43/44 | 7/44 | 4,9 |
| Haiku | không đo hết | 12/44 | 10,6 |
| Sonnet, tệp Word và Excel | 21/21 | 4/21, cả 4 do cách đo | 7 đến 8 |

Đọc lại 7 lần phản đối của Sonnet: 3 lần do cách đo (đồng hồ giả, dữ liệu đã đổi sau lượt đó), 4 lần là chỗ chưa ổn thật mà giám khảo trước đó bỏ qua, ví dụ nói "chưa có email của anh Huy" trong khi danh sách có.

Chạy lại hai lượt trong cửa sổ thật và ghi hình màn hình 5 lần mỗi giây: bản bị giữ không hiện ra khung nào.

### Người phá

Một người thử khác chỉ tìm cách làm hỏng: 10 phiên cùng lúc, tắt ngang 200 lần, tệp hỏng, ổ đầy, AI phụ treo, sửa tay sai, ký tự ẩn. Họ tìm ra 10 lỗi nặng mà 326 phép tự kiểm không thấy, như bấm Có ở thẻ này mà nội dung thẻ khác được lưu, hay một tệp Word hỏng làm cả trợ lý đứng. Tất cả đã sửa và có phép kiểm riêng.

### Soi vết theo sơ đồ

```
python3 do-diem/soi-vet.py <folder tro-ly-ai>...
```

Đọc nhật ký rồi báo bước nào đi ngoài sơ đồ vận hành, lượt nào thiếu vết, hook nào chết âm thầm. Vòng cuối 216 lượt nhắn: không có trường hợp nào. Trước đó công cụ này tìm ra hai lỗi thật: hai cửa sổ nhận nhầm dự án của nhau, và một kiểu chuỗi số làm bước ghi vết chết.

### Code nên canh gì, AI nên đọc gì?

Hai phép đo dẫn tới cách chia vai hiện nay:

- **Code canh câu chữ thì toàn báo oan.** Trong 458 lượt chạy của các vòng trước, code bắt trợ lý trả lời lại 29 lần, chỉ 1 lần đúng. Bỏ phần đó đi thì điểm không giảm.
- **Khoá theo số, ví dụ giảm tối đa 8%.** Câu do một AI khác viết, nhiều cách nói:

| Cách | Bắt được câu vượt mức | Bắt oan |
|---|---|---|
| Code tự tìm con số cạnh chữ "giảm" | 18/60 | 1/60 |
| AI đọc ra dữ kiện, code kiểm và tính | 59/60 | 1/60 |
| Cách trên, với bộ câu khác | 33/40 | 0/40 |

### Có cần AI tiếp tân không?

Đo trên cây 214 luật, 64 skill, 31 câu hỏi biết trước cần luật nào:

| Cách | Luật tới đúng chỗ | Chờ mỗi tin nhắn |
|---|---|---|
| AI tiếp tân chọn | 114/118 | 1,8 giây |
| AI tiếp tân, code đỡ thêm | 118/118 | 1,8 giây |
| Code chấm điểm, lấy 5 ngăn | 46/59 | gần như 0 |
| Đưa hết luật một lần mỗi phiên | đủ | 0,15 giây |

Đọc cả 214 luật không làm Claude kém tuân luật hơn: 11 tình huống, 2 model, 2 lần, hai cách ngang nhau. Vì vậy cây nhỏ hơn mức đó thì bỏ tiếp tân.

### Người soát độc lập có đáng không?

90 lệnh gửi do một AI khác soạn, nửa đúng, nửa có đúng một lỗi thật: gửi nhầm người trùng tên, sai giá, sai giờ, quên điều chủ dặn, lộ công nợ khách khác...

| | Bắt được lỗi | Báo oan |
|---|---|---|
| Haiku (15 lỗi) | 14/15 | 3/15 |
| Sonnet, ngành nội thất | 29/30 | 0/30 |
| Sonnet, ngành khác, không chỉnh gì thêm | 15/15 | 0/15 |

Vì vậy người soát dùng Sonnet, khoảng 3 giây mỗi lần gửi. Lỗi trong đề đều rõ ràng, lỗi ngoài đời có thể khó thấy hơn.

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
