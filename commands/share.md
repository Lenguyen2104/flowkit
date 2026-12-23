---
description: (Người dùng) đăng một trang của flowkit lên artifact riêng tư để có thể chia sẻ khi cần
argument-hint: "<brief|choices|queue|board> [id thay đổi]"
disable-model-invocation: true
---

Người dùng muốn đăng một trang lên artifact. Đối số: `$ARGUMENTS`. Chỉ lệnh này được phép đưa tài liệu flowkit ra ngoài máy; nó chỉ chạy khi người dùng tự gõ.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" share <loại> [--change <id>]`. Lệnh sinh một file HTML trong `.flow/share/`, in ra trang gồm những gì, và slug của lần đăng trước nếu có.
2. Nói lại cho người dùng, trước khi đăng: trang gồm những gì (theo dòng "Gồm:"), và artifact mới **chỉ họ xem được** cho tới khi họ tự bấm Share trên claude.ai. Loại `board` chứa toàn bộ tài liệu của mọi thay đổi: hỏi lại họ có chắc không.
3. Đăng đúng file đó bằng công cụ đăng artifact (đọc hướng dẫn của server artifact trước lần đăng đầu trong phiên). Có slug cũ thì đăng phiên bản mới vào artifact đó (lấy version hiện tại trước), để người đã được share vẫn dùng cùng URL. Không đổi quyền xem, không đăng file nào khác. Claude Code sẽ hỏi người dùng đồng ý (rule ask trong `.claude/settings.json`); họ từ chối thì dừng.
4. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" share <loại> [--change <id>] --slug <slug> --url <url>` để lần sau đăng vào cùng chỗ.
5. Báo link. Nhắc: muốn người khác xem thì họ mở link trên claude.ai và bấm Share; trang không tự cập nhật, chạy lại `/flowkit:share` khi cần bản mới.
