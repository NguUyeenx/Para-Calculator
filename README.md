# Para Calculator

Ứng dụng open-source trên desktop Windows (`PyQt6`) tính và hiển thị điểm rơi kỹ năng trên radar **VALORANT** theo thời gian thực qua lớp overlay xuyên chuột, đi kèm **Spike Timer** và menu chọn nhanh trong game (**In-Game Drawer**). Phiên bản hiện tại: **3.5.5**.

Ứng dụng hoạt động hoàn toàn độc lập ở mức giao diện hệ điều hành (Win32 Raw Input & GDI/Qt Overlay), không đọc/ghi bộ nhớ hoặc can thiệp tiến trình game. Bộ giải mặt phẳng dùng tư thế đứng ném, cao độ mục tiêu đã chọn (`ΔZ`) và địa hình không có vật cản; không tự nhận diện tường hoặc độ cao địa hình trong game. Các nhóm spline/khảo sát cũ vẫn được giữ để tương thích.

## Chạy từ source

Môi trường được kiểm chứng: Windows x64, Python 3.13. Cài đặt môi trường ảo và các thư viện phụ thuộc từ file khóa hoặc `requirements.txt`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.lock.txt
.\launch.ps1
```

Hoặc dùng nhanh `.\launch.ps1 -Setup` để tự động tạo `.venv` và cài gói từ `requirements-runtime.lock.txt`. Các thư viện vẽ/đọc ảnh phục vụ nghiên cứu cũ (`requirements-research.txt`) không thuộc runtime chính.

## Dữ liệu & Cấu hình

- **Mặc định:** `%APPDATA%\ParaCalculator\data`
- **Portable:** tạo file `.portable` cạnh file chạy (`.exe`), hoặc trong thư mục `data` cạnh file chạy.
- **Chỉ định riêng:** `python main.py --data-dir "D:\ParaData"`

`settings.json` chứa thiết lập ứng dụng; `profiles.json` chứa các bộ khảo sát. Thiết lập được áp dụng ngay trong RAM, gom lưu nguyên tử (atomic write) sau 300 ms; nút lưu và khi thoát ứng dụng sẽ flush ngay.

## Hướng dẫn sử dụng

1. **Trang Lineup:** Chọn bản đồ, đặc vụ/kỹ năng, cao độ mục tiêu (`ΔZ`) và zoom radar. Với Sova có thêm mức tụ lực (0–3 vạch) và số lần nảy (0–2).
2. **Trang Căn chỉnh Radar:** Nhập sensitivity trong game, căn tâm/bán kính radar và chọn màn hình hiển thị.
3. **Đồng bộ góc ngắm:** Nhìn xuống hết cỡ trong game rồi bấm phím tắt **Đồng bộ góc chân**. Vùng kẹp góc dọc native khoảng `-89.9°` đến `+89.9°`. Hiệu chuẩn lại khi thay đổi sensitivity, màn hình hoặc mất tham chiếu góc.
4. **Bật Overlay:** Radar trong game cần thiết lập xoay theo hướng nhìn, giữ người chơi ở tâm và hướng nhìn ở phía trên.

### Phím tắt mặc định
`Alt+2` đồng bộ góc xuống chân · `Alt+F8` bật/tắt overlay · `Alt+F9` bật/tắt vòng căn radar · `Alt+M` mở menu nhanh trong game · `Alt+]` đổi kỹ năng · `Alt+B` đổi số lần nảy Sova. Có thể tùy biến trực tiếp trong ứng dụng; phím tắt xung đột với phần mềm khác sẽ được báo rõ và phục hồi bộ trước đó.

### Đồng bộ setting từ file game & Nhận diện minimap tự động
- **Đồng bộ setting game** (trang **Căn chỉnh Radar**): Chỉ khi bấm nút, app mới đọc `sensitivity` và `minimap_zoom` đã lưu trong `%LOCALAPPDATA%\VALORANT\Saved\Config` (hoặc thư mục do người dùng chọn qua nút **Chọn thư mục cấu hình…** / **Dùng mặc định**). Nếu có nhiều tài khoản/cấu hình, chọn nguồn trong danh sách rồi bấm đồng bộ lại.
- **Nhận diện minimap (thử nghiệm):** Bấm nút rồi chuyển sang cửa sổ VALORANT trong 15 giây, giữ minimap hiển thị rõ. App tạm ẩn overlay/menu nhanh và đo qua 3 ảnh; khi ổn định sẽ tự áp dụng tâm/bán kính, bật overlay và vòng căn chỉnh. Chỉ áp dụng cho minimap tròn, xoay theo hướng nhìn, giữ người chơi ở tâm trên màn hình 16:9.

### Spike Timer & Tùy biến hiển thị
- **Spike Timer:** Đọc một vùng ảnh nhỏ (ROI) khi cửa sổ game ở foreground. Khi icon Spike đạt ngưỡng sẽ bắt đầu đếm ngược 45 giây, giữ `0` thêm 5 giây rồi chờ chu kỳ mới.
- **Tùy biến Hiển thị:** Điều chỉnh màu sắc, độ mờ, đường dẫn hướng và 8 kiểu tâm điểm rơi (chữ thập, vòng tròn rỗng, dot mặc định 3 px, hình thoi, chữ X, hình vuông, tam giác, vòng tròn có chấm) với kích thước 1–32 pixel vật lý nhớ riêng cho từng kiểu kèm khung xem trước 1× / 4×.
- Đóng cửa sổ chính sẽ thu gọn ứng dụng xuống system tray; chọn **Thoát hoàn toàn** trong tray menu để kết thúc tiến trình.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m pytest tests -m native --native-desktop -q
.\.venv\Scripts\python.exe scripts\verify_protected_sources.py
```

- Bộ mặc định kiểm tra logic và widget bằng offscreen/adapters.
- Bộ `native` kiểm tra đăng ký Win32 Raw Input, hotkey, GDI capture và click-through trên desktop Windows thực.
- `verify_protected_sources.py` đối chiếu SHA-256 của 12 file toán học và 480 baseline case trong `tests/fixtures/prediction-baseline.json`.
- Test nghiên cứu tự định vị cũ chỉ thu thập khi truyền `--research`.

## Build file thực thi (.exe) với Nuitka

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_nuitka.py --dry-run
.\.venv\Scripts\python.exe build_nuitka.py
.\.venv\Scripts\python.exe scripts\verify_release.py artifacts\release\manifest.json
```

Yêu cầu MSVC x64. Kết quả đóng gói xuất ra `artifacts\release\ParaCalculator.exe` kèm `manifest.json` ghi SHA-256 và danh sách thư viện. Script `verify_release.py` chạy kiểm tra `--check-data` và `--smoke-test` ở DPI 100%, 150%, 200% cũng như chế độ `.portable`.

Chi tiết kiến trúc: [docs/architecture.md](docs/architecture.md).
