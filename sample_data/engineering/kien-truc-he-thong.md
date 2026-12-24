# Kiến trúc hệ thống

## API gateway
Mọi yêu cầu từ client đi qua API gateway để xác thực token và giới hạn tần suất. Gateway giới hạn 600 yêu cầu mỗi phút cho mỗi địa chỉ IP. Dịch vụ nội bộ không được mở trực tiếp ra internet.

## Cơ sở dữ liệu vector
Hệ thống dùng PostgreSQL với tiện ích pgvector để lưu embedding tài liệu. Chỉ mục HNSW trên cột embedding tăng tốc truy vấn tương đồng cosine. Truy vấn luôn lọc theo phòng ban trước khi xếp hạng vector.

## Bộ nhớ đệm Redis
Redis cache kết quả truy vấn nóng với thời gian sống 15 phút. Cache bị xóa chủ động khi tài liệu nguồn được nạp lại. Không cache dữ liệu chứa thông tin cá nhân của người dùng.

## Triển khai Docker Compose
Toàn bộ hệ thống chạy bằng Docker Compose gồm api, postgres và ollama. Một lệnh docker compose up dựng toàn bộ môi trường. Biến môi trường nhạy cảm nằm trong file .env không commit lên git.

## Sao lưu dữ liệu
Sao lưu cơ sở dữ liệu chạy tự động lúc 2 giờ sáng mỗi ngày bằng pg_dump. Bản sao lưu được giữ 14 ngày trên ổ đĩa tách biệt. Khôi phục thử được kiểm chứng mỗi tháng một lần trên môi trường staging.

## Giám sát hệ thống
Prometheus thu thập chỉ số và Grafana hiển thị bảng điều khiển vận hành. Cảnh báo gửi vào kênh trực khi tỉ lệ lỗi vượt 2 phần trăm trong 5 phút. Log ứng dụng ghi dạng JSON có cấu trúc, không ghi mật khẩu hay token.
