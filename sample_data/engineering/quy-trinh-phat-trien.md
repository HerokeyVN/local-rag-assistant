# Quy trình phát triển phần mềm

## Code review
Mọi pull request cần ít nhất 2 người phê duyệt trước khi merge vào nhánh main. Người viết code không tự phê duyệt pull request của mình. Nhận xét review phải được giải quyết hoặc ghi rõ lý do bỏ qua.

## Quy ước nhánh git
Nhánh tính năng đặt tên theo dạng feature/ten-tinh-nang, nhánh sửa lỗi dạng fix/ten-loi. Commit message theo dạng TYPE(scope): summary với TYPE viết hoa. Không force push lên nhánh main.

## Kiểm thử tự động CI
CI chạy toàn bộ bộ test và kiểm tra lint cho mỗi pull request. Bộ test phải hoàn thành dưới 10 phút để không chặn tiến độ merge. Pull request đỏ CI không được merge trong mọi trường hợp.

## Xử lý sự cố P1
Sự cố P1 là sự cố làm ngừng dịch vụ cho toàn bộ người dùng. Đội trực phải phản hồi sự cố P1 trong vòng 15 phút kể từ khi nhận cảnh báo. Sau sự cố phải viết báo cáo nguyên nhân gốc trong vòng 3 ngày làm việc.

## Lịch phát hành
Phát hành phiên bản mới vào thứ Năm hằng tuần sau khi đóng băng tính năng từ thứ Ba. Bản vá khẩn cấp được phát hành ngoài lịch khi có lỗi bảo mật nghiêm trọng. Mỗi bản phát hành có ghi chú thay đổi cho người dùng.

## Quản lý bí mật
Bí mật hệ thống lưu trong vault, tuyệt đối không commit file .env chứa khóa thật lên git. Khóa API được xoay vòng mỗi 90 ngày. Quyền truy cập production chỉ cấp cho kỹ sư trực và quản lý kỹ thuật.
