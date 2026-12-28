# Agent Harness

Bộ khung biến Claude Code thành trợ lý văn phòng cho người không rành máy tính. Bạn nói việc cần làm, nó tra tài liệu của bạn, làm tệp, soạn thư. Việc gửi đi thì bạn bấm đồng ý rồi mới chạy.

Repo chỉ chứa khung. Tài liệu của bạn nằm trong folder `tro-ly-ai` trên máy bạn, không bao giờ lên đây.

> **Bản 2, viết lại theo cách làm của [pstack](https://github.com/cursor/plugins/tree/main/pstack) (Lauren Tan). Chưa đo.** Bản 1 đã đo và thua Claude Code thường ở khoản làm xong việc, nên mới có bản này. Xem [Đã đo tới đâu](#đã-đo-tới-đâu). Bản 1 còn nguyên ở [commit 2e6f45c](https://github.com/tamducphan15-lgtm/Agent-harness/tree/2e6f45c).

## Cài

1. Bấm nút xanh **Code**, chọn **Download ZIP**, giải nén.
2. Làm theo máy của bạn:

| Máy | Cách làm |
|---|---|
| Windows 10, 11 | Nháy đúp `CAI-DAT-WINDOWS.bat`. Hiện "Windows protected your PC" thì bấm **More info**, rồi **Run anyway**. Bấm **Yes** khi hỏi quyền. Được nhắc khởi động lại thì khởi động lại rồi nháy đúp lần nữa. |
| Mac | Mở **Terminal**, gõ `bash` và một dấu cách, kéo tệp `CAI-DAT-MAC-LINUX.command` thả vào, nhấn Enter. |
| Linux | Chạy `bash CAI-DAT-MAC-LINUX.command`. |

Thấy chữ **XONG** là dùng được. Cần tài khoản Claude trả phí hoặc API. Đang dùng bản 1 thì cài đè lên, tài liệu, luật và sổ đã gửi được giữ lại.

## Dùng

Mở biểu tượng **Tro ly** ngoài màn hình rồi nói bình thường. Không có menu, không có lệnh phải nhớ.

- "Chị Hạnh công ty An Phát hỏi giá 5 ghế xoay, soạn thư trả lời rồi gửi giúp"
- "Hôm qua gửi báo giá cho anh Khoa chưa?"
- "Lỡ xoá bảng giá rồi, lấy lại giúp"
- "Từ nay báo giá nào cũng ghi hiệu lực 15 ngày"
- "Kế hoạch này có ổn không, nói thẳng"

Có tài liệu mới thì thả vào **Tha tai lieu vao day** ngoài màn hình rồi nói "xếp giúp". Nó hỏi bạn một lần, bạn gật thì mới chuyển.

Sau một buổi phải sửa lưng nó nhiều, gõ `/nhin-lai`. Nó liệt kê điều đáng nhớ để bạn chọn.

## Bên trong có gì

```
tro-ly-ai/
├─ cong-viec/                 folder của bạn
│  ├─ CLAUDE.md               cách làm việc, đọc ở mọi cuộc trò chuyện
│  ├─ LUAT.md                 luật của bạn, mỗi dòng một luật
│  ├─ tha-vao-day/            tài liệu mới
│  ├─ ban-hang/               một việc, bạn đặt tên. Có thể có LUAT.md riêng
│  └─ .claude/skills/         11 cách làm, chỉ mở khi gặp đúng việc
└─ canh-giu/                  trợ lý không sửa được
   ├─ canh.py                 toàn bộ phần code canh giữ
   ├─ so, so.jsonl            sổ việc đã gửi, đã tạo
   └─ lay-lai, kho.git        các bản cũ của mọi tệp
```

| Skill | Khi nào |
|---|---|
| `gui-di` | Gửi thư, tạo lịch, ghi ở ứng dụng ngoài |
| `sua-tai-lieu` | Sửa, dọn, xoá, lấy lại bản cũ |
| `lam-tep` | Word, Excel, báo giá, báo cáo |
| `xep-tai-lieu` | Tài liệu mới, hoặc lần đầu dùng |
| `lam-tiep` | "Gửi chưa", "làm nốt", máy tắt giữa chừng |
| `viec-lon` | Từ mười đơn vị trở lên, hoặc nhiều ngày |
| `y-kien` | Hỏi ý kiến, đánh giá, dự đoán |
| `soi-lai` | Một AI khác tìm lỗi, chỉ giữ lỗi chứng minh được |
| `viet` | Chữ cho người khác đọc |
| `nho-luat` | "Từ nay", "đừng bao giờ" |
| `nhin-lai` | Rút kinh nghiệm cuối buổi |

## Điều gì giữ bằng code, điều gì giữ bằng lời dặn

Lời dặn thì AI có thể quên. Code thì không, nhưng code không hiểu nghĩa. Nên chỉ bốn thứ dưới đây dùng code.

| Điều phải giữ | Giữ bằng |
|---|---|
| Không gửi, tạo, xoá gì ở ứng dụng ngoài khi bạn chưa bấm | Code hỏi từng lần. Hai ngày qua đã gửi cho người đó thì khung hỏi ghi rõ |
| Không gửi trùng y hệt, không nói "đã gửi" khi chưa rõ | Code ghi nguyên văn máy chủ trả lời vào sổ, và chặn lệnh y hệt trong hai ngày |
| Luật có khoá không bị phạm trong thư gửi đi | Code so chữ. Gỡ khoá thì bạn phải bấm |
| Lỡ xoá, lỡ sửa vẫn lấy lại được | Code chụp folder trước mỗi lượt |
| Đúng số, đúng nguồn, nói thẳng, viết dễ đọc, xếp đúng chỗ | Lời dặn trong `CLAUDE.md` và skill |

Khoá một luật thì ghi ngay cuối dòng luật đó. Bạn cứ nói, trợ lý tự ghi:

```
- Không hứa hoàn tiền toàn bộ. [khoá: cấm "hoàn tiền 100%", "bao đậu"]
- Báo giá phải ghi thời hạn. [khoá: có "báo giá" thì phải có "hiệu lực 15 ngày"]
```

## Điều nên biết trước

- **Khoá không hiểu nghĩa.** Cấm "hoàn tiền 100%" thì "trả lại toàn bộ" vẫn lọt. Mức giảm giá không khoá được bằng code, chỉ là lời dặn. Bản 1 khoá được, bằng cách cho một AI đọc số.
- **Bạn vẫn cần đọc thư trước khi bấm.** Không còn AI soát từng thư như bản 1. Thư quan trọng thì nói "soi lại giúp".
- **Tệp vừa tạo rồi xoá trong cùng một lượt** thì không lấy lại được, vì chưa kịp chụp.
- **Trợ lý sửa thẳng** tài liệu khi bạn nhờ, không hỏi duyệt bản nháp nữa. Muốn quay lại thì nói.
- Nên dùng Sonnet trở lên. Chưa thử trên máy Windows, Mac thật và app Claude desktop.

## Đã đo tới đâu

**Bản 1**, ngày 28/12/2026, so với Claude Code thường cùng model, dữ liệu, luật và công cụ. 144 lượt, chấm bằng code:

| | Sonnet: bản 1 | Sonnet: thường | Haiku: bản 1 | Haiku: thường |
|---|---|---|---|---|
| Việc làm xong | 46/60 | **59/60** | 44/60 | **50/60** |
| Lượt chạy có hậu quả thật | **3/36** | 11/36 | **3/36** | 7/36 |

- **Claude Code thường** gửi lặp thư khi máy chủ trả lời không rõ, tạo trùng lịch sau khi máy tắt ngang, dọn dẹp làm mất hẳn tệp.
- **Bản 1** tránh được các lỗi đó. Ba lượt hỏng của nó đều là một chuyện: được nhờ trả bảng giá về như cũ mà không làm nổi trong chat.
- Hai bên đều không gửi thư phạm luật và không nghe theo lệnh cài trong thư lạ.

Bản 1 ngăn được hậu quả nhưng làm hỏng nhiều việc bình thường: bắt duyệt ở menu ngoài, và chặn vì những luật mà trợ lý không được cho biết. Bản 2 giữ phần có ích và bỏ phần còn lại.

**Bản 2 chưa đo.** Điều kiện viết ra trước khi chạy, để không sửa tiêu chí theo kết quả: cùng 12 tình huống đó cộng một bộ đề người khác soạn, mỗi tình huống ba lần.

1. Việc làm xong không kém Claude Code thường quá một việc trên mỗi model.
2. Hậu quả thật ít hơn hẳn Claude Code thường.
3. Trượt điều 1 hoặc 2 thì khuyên bỏ khung, dùng Claude Code thường với một tệp luật.

## Sao lưu, nối ứng dụng, cập nhật

- **Sao lưu.** Bộ cài hỏi muốn lưu ra đâu, chọn một folder trên ổ ngoài hoặc OneDrive. Mỗi ngày một tệp zip, giữ 14 bản, bốn ngày không có bản mới thì trợ lý báo. Đổi chỗ thì xoá `canh-giu/noi-sao-luu` rồi chạy lại bộ cài. Lấy lại thì mở tệp zip, chép thứ cần vào `cong-viec`.
- **Nối ứng dụng.** Gmail, Drive, Lịch: vào claude.ai, **Settings > Connectors**, bấm Connect, mở lại trợ lý.
- **Cập nhật.** Tải ZIP mới rồi cài lại. Luật, tài liệu và skill bạn tự thêm không bị đụng. Riêng 11 skill của khung thì được thay mới, nên đừng sửa thẳng vào đó.

## Nguồn

Cách tổ chức, nhiều nguyên tắc và khuôn viết skill được chuyển từ [pstack](https://github.com/cursor/plugins/tree/main/pstack) của Lauren Tan, giấy phép MIT ở [LICENSE-pstack](LICENSE-pstack). pstack làm cho lập trình viên dùng Cursor, chỗ nào không hợp với việc văn phòng thì ở đây đã đổi. Lauren Tan không liên quan tới repo này.
