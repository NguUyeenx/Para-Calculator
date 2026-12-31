# Kiến trúc Para Calculator (Open Source)

## Quyền sở hữu và luồng dữ liệu

`main.py` xử lý tham số CLI (`--data-dir`, `--check-data`, `--smoke-test`, `--screenshots`), khởi tạo `QApplication`, khóa đơn tiến trình (`SingleInstanceManager` / `InstanceChannel`), đường dẫn dữ liệu và kết nối các thành phần. `SurveyController` đóng vai trò facade điều phối state machine trên main thread của Qt.

| Thành phần | Trách nhiệm |
|---|---|
| `core/app_paths.py` | Xác định thư mục dữ liệu `%APPDATA%`, `.portable`, hoặc `--data-dir`; seed file mặc định |
| `core/settings_service.py` | Validate cấu hình, theo dõi dirty/error, debounce 300 ms và atomic flush qua `SurveyStore` |
| `core/prediction_service.py` | Đầu vào và `PredictionSnapshot` bất biến, gọi bộ giải toán học và cache theo đầy đủ input |
| `core/input_service.py` | Quản lý trạng thái requested / active / failed của hotkey bindings |
| `core/win32_input.py` | Đăng ký Win32 Raw Input, `RegisterHotKey` và rollback phím tắt trên event loop Qt |
| `core/single_instance.py` | Khóa đơn tiến trình bằng Windows Mutex theo user/session |
| `core/instance_channel.py` | Local Qt IPC giữa các tiến trình cùng user để đưa cửa sổ hiện có lên trước |
| `core/game_settings_sync.py` | Đọc có kiểm soát `sensitivity` và `minimap_zoom` từ file cấu hình VALORANT khi người dùng bấm nút |
| `core/minimap_setup.py` | Chụp 3 khung hình foreground và xác định tâm/bán kính minimap tròn |
| `core/spike_monitor.py` | Đọc ROI màn hình theo chu kỳ 100 ms khi game ở foreground để kích hoạt Spike Timer |
| `core/app_runtime.py` | Preflight lưu cấu hình, teardown idempotent các monitor/overlay/drawer và phát tín hiệu `finished` |
| `core/display_context.py` | Danh tính màn hình, kích thước pixel vật lý và chuyển đổi tọa độ tại biên Qt |
| `core/diagnostics.py` | Log xoay vòng cục bộ (`para.log`) và redaction thông tin nhạy cảm ở đầu ra |
| `ui/*_page.py` | Dựng giao diện 4 trang chức năng; `MainWindow` giữ điều hướng, system tray và adapter tương thích |
| `ui/overlay_window.py` | Overlay xuyên chuột `WS_EX_LAYERED \| WS_EX_TRANSPARENT \| WS_EX_TOPMOST \| WS_EX_NOACTIVATE` |
| `ui/in_game_drawer.py` | Menu chọn nhanh bản đồ, đặc vụ và kỹ năng ngay trong game |
| `ui/responsive_page.py` | Tự động xếp hàng/cột và co giãn metric theo kích thước viewport |

UI chỉ gửi lệnh hoặc `update_config`, không ghi trực tiếp ra file. Mỗi lượt telemetry hoặc paint lấy một `PredictionSnapshot` bất biến qua `prediction_frame()` để đồng bộ khoảng cách mét, pixel, điểm chạm đầu, thời gian bay và trạng thái giữa dashboard và overlay.

## Lưu và đóng ứng dụng

- Thiết lập được validate và áp dụng tức thì trong RAM rồi gom lưu sau 300 ms. Nếu ghi lỗi, dirty state và file hợp lệ cũ được giữ nguyên.
- Dữ liệu profile/sample ghi ngay qua `SurveyStore` và chỉ commit vào model sau khi ghi đĩa thành công.
- Khi đóng hoàn toàn từ system tray, `AppRuntime.request_shutdown()` thực hiện preflight lưu cấu hình trước khi đóng `MinimapSetup`, `GameSettingsSync`, `SpikeMonitor`, `NativeInput`, `OverlayWindow` và `InGameDrawerWindow`.

## Active, legacy và research

- **Active:** `main.py`, `SurveyController`, các service cài đặt/dự đoán/input/runtime, bộ giải đạn đạo `core/molotov_plane.py` & `core/native_projectile/*`, Spike Timer, Game Settings Sync, Minimap Setup và giao diện 4 trang + In-Game Drawer.
- **Legacy tương thích:** `AppController`, `MapConverter`, `TrajectoryEngine`, các bảng spline trong `core/ballistics.py` và API khảo sát `core/survey.py`. Các file toán học được khóa SHA-256 trong `tests/fixtures/prediction-baseline.json`.
- **Editor nghiên cứu:** `ui/trajectory_editor.py` dùng Matplotlib; được giữ trong source nhưng loại khỏi gói build EXE qua `--nofollow-import-to`.
- **Detached research:** `core/minimap_pose.py` và `core/minimap_pose_monitor.py`; giữ tham khảo trong source, loại khỏi gói EXE và bộ test mặc định.
