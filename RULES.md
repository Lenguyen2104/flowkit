# Luật chung của flowkit

Áp dụng cho mọi lệnh `/flowkit:*`. Mỗi luật có lý do để bạn tự phán đoán khi gặp trường hợp luật không nói tới.

- **Chạy `flow.py` từ thư mục dự án** (nơi có `.flow/`). Trạng thái của mọi thay đổi nằm ở đó. Khi runner chạy trong worktree, `FLOWKIT_HOME` đã trỏ về dự án gốc nên chạy ở đâu cũng được.
- **Duyệt, yêu cầu sửa, đánh dấu merged, phân loại sự cố, hạ mức soát là việc của người**: `flow.py approve`, `reject`, `merged`, `triage`, `night approve`, `night reject`, `pick` (chọn phương án trong choices.md), mọi lệnh có `--lower`, `metrics --save-baseline`. Các cổng này là chỗ người kiểm soát hướng đi của thay đổi; deny rule trong `.claude/settings.json` cũng chặn chúng. Tới cổng thì nói người dùng đang chờ duyệt gì và cách duyệt (board, hoặc gõ `! python3 <plugin>/scripts/flow.py approve ...`).
- **Không dùng `--force`** trừ khi người dùng nói rõ: nó bỏ qua các cổng mà flow.py kiểm.
- **Mức rủi ro (exploration / routine / critical) quyết định người soát kỹ tới đâu.** Không chắc thì chọn mức cao hơn, và nâng lên (`flow.py risk critical`) ngay khi thấy thay đổi chạm tiền, xác thực, dữ liệu người dùng hay thứ khó đảo ngược. Soát nhẹ cho việc rủi ro thấp là để người dành thời gian cho việc rủi ro cao; đặt sai mức thì cả hai đều hỏng.
- **Tài liệu và code của dự án ở lại trên máy.** Không đăng lên artifact, tài liệu chia sẻ hay dịch vụ ngoài nào, kể cả artifact riêng tư, trừ khi người dùng gõ `/flowkit:share`. Trang flowkit sinh ra (board, brief, choices, queue) là file HTML trên máy; người dùng quyết định cái gì được chia sẻ và cho ai. Rule ask trong `.claude/settings.json` hỏi người mỗi lần đăng; runner đêm chặn hẳn.
- **Commit, push, mở PR chỉ khi người dùng yêu cầu** (trong lượt chạy đêm, prompt của runner nói rõ được commit lên nhánh riêng nào). Đây là những thao tác đưa code ra ngoài máy và khó rút lại.
- **Constitution (`.flow/constitution.md`) là quy ước của nhóm.** Đọc trước khi viết tài liệu hay code. Nếu yêu cầu của người dùng trái với constitution thì hỏi lại thay vì tự chọn bên nào.
- **Viết code theo code xung quanh**: mật độ comment, cách đặt tên, idiom của file và module đang sửa, trừ khi constitution nói khác.
- **Chỗ `[[...]]` trong template là chỗ phải điền.** flow.py không cho qua bước khi còn `[[`.
- **Bị chặn thật thì dừng và nói rõ**, đừng đoán: thiếu quyết định nghiệp vụ, thiếu quyền, môi trường hỏng. Sự cố người phải gỡ (thiếu file, credential không chạy, tool lỗi mà không báo, lệnh bị chặn) thì ghi thêm vào sổ vấn đề để không bị quên: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" issue "<chuyện gì>" --kind "<loại>" --need "<người cần làm gì>"`.
