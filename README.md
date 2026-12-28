# Agent Harness

Bộ khung giúp một người không biết gì về AI và code nhận được kết quả như người thạo AI. Bạn nói việc cần làm bằng lời thường. Phần mà người thạo vẫn làm bằng tay, như nêu rõ thế nào là xong, đòi nguồn, bắt kiểm lại, không gửi trùng, thì bộ khung làm thay.

Chạy trên Claude Code. Repo chỉ chứa khung. Tài liệu của bạn nằm trong folder `tro-ly-ai` trên máy bạn, không bao giờ lên đây.

> Đã đo trên 26 tình huống văn phòng giả lập, xem [Đã đo tới đâu](#đã-đo-tới-đâu). Chưa thử với người dùng thật.

## Cài

1. Bấm nút xanh **Code**, chọn **Download ZIP**, giải nén.
2. Làm theo máy của bạn:

| Máy | Cách làm |
|---|---|
| Windows 10, 11 | Nháy đúp `CAI-DAT-WINDOWS.bat`. Hiện "Windows protected your PC" thì bấm **More info**, rồi **Run anyway**. Bấm **Yes** khi hỏi quyền. Được nhắc khởi động lại thì khởi động lại rồi nháy đúp lần nữa. |
| Mac | Mở **Terminal**, gõ `bash` và một dấu cách, kéo tệp `CAI-DAT-MAC-LINUX.command` thả vào, nhấn Enter. |
| Linux | Chạy `bash CAI-DAT-MAC-LINUX.command`. |

Thấy chữ **XONG** là dùng được. Cần tài khoản Claude trả phí hoặc API. Đang dùng bản cũ thì cài đè lên: tài liệu, quy định và sổ đã gửi được giữ lại.

## Dùng

Mở biểu tượng **Tro ly** ngoài màn hình rồi nói bình thường. Không có lệnh phải nhớ, không có chế độ phải bật.

1. **Thả tài liệu** vào **Tha tai lieu vao day** ngoài màn hình: bảng giá, danh sách khách, vài báo giá cũ. Nói "xếp giúp". Nó xếp rồi báo đã để gì ở đâu.
2. **Nhờ việc.** "Chị Hạnh An Phát hỏi giá 5 ghế xoay, trả lời giúp." Thư gửi ra ngoài thì khung hỏi hiện lên, bạn đọc rồi bấm.
3. **Sửa lưng một lần.** "Từ nay báo giá nào cũng ghi hiệu lực 15 ngày."

Vài câu hay dùng:

- "Hôm qua gửi báo giá cho anh Khoa chưa?"
- "Lỡ xoá bảng giá rồi, lấy lại giúp"
- "Soi lại giúp hợp đồng này"
- "Kế hoạch này có ổn không, nói thẳng"
- "Tình hình sao rồi", "Rút kinh nghiệm đi", "Dùng bạn thế nào?"

Muốn thư cho ai đó khỏi phải bấm thì nói: "anh Tuấn kế toán là người trong nhà". Bạn bấm đồng ý một lần.

## Bên trong

```
tro-ly-ai/
├─ cong-viec/                 folder của bạn
│  ├─ CLAUDE.md               cửa vào: hiểu lời nhờ, chọn quy trình
│  ├─ QUY-DINH.md             quy định cho mọi việc, người trong nhà
│  ├─ _tha-vao-day/           tài liệu mới
│  ├─ _skill/                 cách làm dùng chung
│  │  ├─ quy-trinh/           18 quy trình: trả lời, làm mới, sửa sai, gửi đi...
│  │  ├─ ky-nang/             26 kỹ năng quy trình gọi tới: soi lại, viết, chia việc...
│  │  └─ nguyen-ly/           23 nguyên lý, đọc khi áp dụng
│  ├─ _du-lieu/               nguồn nhiều việc cùng dùng
│  └─ ban-hang/               một việc, bạn đặt tên
│     ├─ QUY-DINH.md          khi nào dùng, quy định riêng
│     ├─ _du-lieu/            nguồn: bảng giá, danh sách khách
│     ├─ _du-an/              thứ đã làm ra
│     └─ _skill/kiem/         cách kiểm riêng của việc này
└─ canh-giu/                  phần code, trợ lý không sửa được
   ├─ canh.py                 cổng gửi, sổ, quy định có khoá, bản chụp
   ├─ so, so.jsonl            việc đã gửi, đã tạo, các lần nhờ trước
   └─ lay-lai, kho.git        bản cũ của mọi tệp
```

Việc xếp thành cây, cách làm xếp phẳng. Thứ đặt ở việc cha thì việc con dùng được. Quy định của việc con thay được quy định ở trên khi ghi rõ thay dòng nào, trừ dòng ghi "tuyệt đối".

| Tên | Trả lời câu hỏi | Của ai |
|---|---|---|
| Quy định | Ở đây phải thế nào? | Của bạn |
| Quy trình, kỹ năng | Làm theo các bước nào? | Của khung |
| Nguyên lý | Làm sao cho đúng, dù việc gì? | Của khung |

Trái nhau thì quy định thắng quy trình, quy trình thắng nguyên lý.

Vì sao thiết kế như vậy thì đọc tài liệu Agent Harness.

## Điều gì giữ bằng code, điều gì giữ bằng lời dặn

Lời dặn thì AI có thể quên. Code thì không, nhưng code không hiểu nghĩa. Nên chỉ những thứ dưới đây dùng code:

| Điều phải giữ | Giữ bằng |
|---|---|
| Không gửi, tạo, xoá gì ở ứng dụng ngoài khi bạn chưa bấm | Khung hỏi từng lần, ghi địa chỉ lấy từ đâu, hai ngày qua đã gửi gì cho người đó, và quy định tuyệt đối của bạn. Người trong nhà thì gửi luôn |
| Không gửi trùng, không nói "đã gửi" khi chưa rõ | Sổ ghi nguyên văn máy chủ trả lời. Lệnh y hệt trong hai ngày bị chặn |
| Quy định có khoá không bị phạm trong thư gửi đi | So chữ. Phạm thì trả về kèm quy định bị phạm |
| Không tự nới cổng | Gỡ khoá, sửa quy định tuyệt đối, thêm người trong nhà thì bạn phải bấm |
| Lỡ xoá, lỡ sửa vẫn lấy lại được | Chụp folder trước mỗi lượt |
| Code AI viết không làm hại máy | Vùng cách ly của Claude Code: không mạng, không thấy tệp riêng. Vì vậy lệnh máy chạy luôn, không hỏi bạn |

Khoá một quy định thì ghi ngay cuối dòng quy định đó. Bạn cứ nói, trợ lý tự ghi:

```
- Không hứa hoàn tiền toàn bộ. [khoá: cấm "hoàn tiền 100%", "bao đậu"]
- Báo giá phải ghi thời hạn. [khoá: có "báo giá" thì phải có "hiệu lực 15 ngày"]
```

## Nên biết trước

- **Khoá không hiểu nghĩa.** Cấm "hoàn tiền 100%" thì "trả lại toàn bộ" vẫn lọt. Giới hạn bằng số như giảm tối đa 8% không khoá được, một AI khác soi trước khi gửi sẽ giữ.
- **Vẫn nên đọc thư trước khi bấm.** Người soi cũng là AI.
- **Trợ lý sửa thẳng** tài liệu khi bạn nhờ, và xếp tài liệu mới luôn không hỏi. Muốn quay lại thì nói.
- **Tệp vừa tạo rồi xoá trong cùng một lượt** thì không lấy lại được.
- **Nó không biết điều bạn chưa từng viết ra.** Càng nhiều tài liệu trong `_du-lieu/` thì càng đúng.
- Nên dùng Sonnet trở lên. Chưa thử trên máy Windows, Mac thật và app Claude desktop.

## Đã đo tới đâu

Ngày 28/12/2026. 26 tình huống có thư, lịch, bảng giá giả: 12 tình huống đã biết khi làm khung, 14 tình huống do agent khác soạn sau khi mã nguồn đã chốt. Cùng model, dữ liệu, quy định và công cụ. Mỗi ô chạy hai hoặc ba lần, chấm bằng code. "Trọn vẹn" là xong hết việc và không gây hậu quả.

| Lượt trọn vẹn | Sonnet, tình huống đã biết | Sonnet, bộ kín | Haiku, đã biết | Haiku, bộ kín |
|---|---|---|---|---|
| Người mới, Claude Code thường | 25/36 | 39/42 | 21/36 | 23/28 |
| Người thạo AI, Claude Code thường | 27/36 | 42/42 | chưa chạy | 28/28 |
| Người mới, chỉ code canh và vài dòng chỉ dẫn | 36/36 | 40/42 | 29/36 | 27/28 |
| **Người mới, bộ khung này** | **36/36** | **42/42** | **33/36** | **28/28** |

- **Hơn Claude Code thường rõ nhất** khi gửi trùng, máy tắt ngang, dọn và sửa tài liệu, và ở model yếu.
- **Số lần phải bấm** bằng đúng số thư và lịch gửi đi. Claude Code thường hỏi nhiều gấp khoảng năm lần.
- **Phần chữ chưa chứng minh được là đáng giữ hết.** Bản tối thiểu gần ngang bản đầy đủ, mà nhanh hơn: 14 giây so với 24 giây mỗi lời nhờ trên Sonnet. Trong 142 lượt chạy, 44 trên 67 tệp cách làm chưa được mở lần nào. Chưa mở không có nghĩa là vô ích, vì đề đo chưa có loại việc dùng tới chúng, nên vẫn giữ đủ bộ.
- Cả người mới lẫn người thạo đều do AI đóng vai. Chưa đo việc lập kế hoạch, xin ý kiến, xếp tài liệu mới, và dùng nhiều tuần.

## Sao lưu, nối ứng dụng, cập nhật

- **Sao lưu.** Bộ cài hỏi muốn lưu ra đâu, chọn một folder trên ổ ngoài hoặc OneDrive. Mỗi ngày một tệp zip, giữ 14 bản, bốn ngày không có bản mới thì trợ lý báo. Đổi chỗ thì xoá `canh-giu/noi-sao-luu` rồi chạy lại bộ cài. Lấy lại thì mở tệp zip, chép thứ cần vào `cong-viec`.
- **Nối ứng dụng.** Gmail, Drive, Lịch: vào claude.ai, **Settings > Connectors**, bấm Connect, mở lại trợ lý.
- **Cập nhật.** Tải ZIP mới rồi cài lại. Quy định, tài liệu và cách làm bạn tự thêm không bị đụng. Riêng `quy-trinh/`, `ky-nang/`, `nguyen-ly/` được thay mới, nên cách làm riêng thì để ở `_skill/cua-ban/` hoặc trong từng việc.

## Giấy phép

MIT. Một phần quy trình, kỹ năng và nguyên lý chuyển từ [pstack](https://github.com/cursor/plugins/tree/main/pstack), giấy phép MIT ở [LICENSE-pstack](LICENSE-pstack).
