# HLAT Trung thế — Plugin QGIS

Plugin tính diện tích phần nhà và khối nhà nằm trong hành lang an toàn lưới điện trung thế, thống kê theo vùng quản lý điện lực.

Phiên bản **1.2.6**. Đã kiểm thử với **QGIS 3.44.13 / Python 3.12 trên Windows**.

## Chức năng

- Chọn lớp đường dây, trường cấp điện áp, lớp nhà và lớp vùng quản lý.
- Nhập khoảng cách hành lang cho 35 kV, 22 kV và cấp điện áp khác.
- Tạo buffer, hợp nhất phần chồng nhau, giao với nhà và chia diện tích theo vùng.
- Hiển thị các lớp kết quả trên bản đồ QGIS đang mở.
- Xem thống kê, biểu đồ; tìm nhà bằng FID, mã nhận dạng hoặc tên vùng, hỗ trợ gõ không dấu và lọc vùng quản lý.
- Nhấp đúp bản ghi trong danh mục để chọn và phóng tới nhà trên bản đồ.
- Lưu GeoPackage, danh mục CSV, thống kê CSV, nhật ký và cấu hình lần chạy.
- Xuất PDF tổng quan/chi tiết hai trang A3, bản đồ Web HLAT hoặc xuất qua QGIS2Web.
- Chạy nền, hiển thị tiến độ và hỗ trợ hủy.

## Cài đặt

1. Tải [hlat_trungthe_34.zip](hlat_trungthe_34.zip).
2. Mở QGIS → **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Chọn ZIP plugin, bấm **Install Plugin** và bật **HLAT Trung thế**.
4. Mở từ biểu tượng cột điện hoặc menu **Plugins → HLAT Trung thế**.

ZIP tải toàn bộ repository bằng **Code → Download ZIP** chứa mã nguồn; tệp cài plugin là hlat_trungthe_34.zip bên trong. Plugin dùng PyQGIS và Qt có sẵn trong QGIS.

## Sử dụng

1. Thêm ba lớp vector vào QGIS bằng **Layer → Add Layer → Add Vector Layer…**, hoặc nút **Thêm lớp dữ liệu…** trong plugin.
2. Chọn lớp đường dây dạng đường, lớp nhà dạng polygon và lớp vùng quản lý dạng polygon.
3. Chọn trường cấp điện áp và trường tên vùng của dữ liệu. Tên lớp và tên trường có thể khác giữa các bộ dữ liệu.
4. Chọn **Chỉ lấy Nhà và Khối nhà…** để lọc trường phanLoai; bỏ chọn để xét toàn bộ polygon. Khi không có trường này, plugin xét toàn bộ lớp nhà.
5. Nhập khoảng cách mỗi phía đường dây: mặc định **35 kV: 4 m; 22 kV: 3 m; cấp khác: 2 m**, có thể chỉnh.
6. Chọn CRS phẳng có đơn vị mét phù hợp khu vực. Plugin gợi ý CRS mét của lớp đường dây hoặc project và giữ lựa chọn khi bạn đổi thủ công.
7. Trong **Lưu kết quả**, bấm **Chọn tệp…**, đặt tên .gpkg mới rồi bấm **Phân tích vi phạm**.
8. Mở tab **Kết quả và thống kê** để xem bảng, tìm nhà, xuất PDF hoặc web.

### Với bộ dữ liệu thực hành QGIS 2026

Chuẩn bị dữ liệu riêng. Trong thư mục **Data Goc**, nạp:

| Vai trò | Tệp / thư mục con | Trường cần chọn |
| --- | --- | --- |
| Đường dây | DuLieuDienLuc/HienTrangMangLuoiDien/LuoiDienTrungThe/DuongDayTrungThe_Noi.shp | capDienAp |
| Nhà | DuLieuNenDiaLy/HaTangDanCu/KhoiNhaVaNha.shp | — |
| Vùng quản lý | DuLieuDienLuc/DonViQuanLyDienLuc/BacNinh2025_KhuVucQLDienLuc.shp | TenKVQLDL |

Bộ dữ liệu này dùng **EPSG:32648**. Để chỉ xét 8 vùng Bắc Ninh, nhấp phải lớp vùng → **Filter…** rồi nhập:

    "tentinh" = 'Tỉnh Bắc Ninh'

Với cấu hình 4/3/2 m, lọc Nhà/Khối nhà và 8 vùng trên, kết quả tham chiếu là **1.184 nhà/khối nhà, 42.425,06 m²**. Đây là kết quả tính từ dữ liệu. Plugin dùng được với khu vực khác theo ba lớp bạn chọn.

## Kết quả

Với tên ket_qua.gpkg, plugin lưu cùng thư mục:

| Tệp | Nội dung |
| --- | --- |
| ket_qua.gpkg | Các lớp hanh_lang, nha_vi_pham, phan_vi_pham, thong_ke_vung |
| ket_qua_danh_muc.csv | Danh mục phần nhà giao hành lang theo vùng |
| ket_qua_thong_ke.csv | Số nhà và diện tích theo vùng, m² và ha |
| ket_qua_nhat_ky.csv | Các bản ghi bị bỏ hoặc sửa hình học |
| ket_qua_thong_tin.json | Tham số, CRS, thời gian và số liệu tổng hợp |

**source_fid** là khóa đối chiếu đối tượng nguồn. **ty_le_pct** là diện tích phần giao HLAT chia diện tích toàn nhà, nhân 100. Một nhà qua ranh giới có thể xuất hiện ở nhiều vùng; diện tích được chia theo phần giao tương ứng.

Giải thuật dùng **Buffer → UnaryUnion → Intersection nhà → Intersection vùng → diện tích**. Chỉ tính phần giao có diện tích dương trong CRS mét. Mô hình xét hình học phẳng 2D theo khoảng cách cấu hình.

PDF có trang tổng quan và trang chi tiết nhà có diện tích giao lớn nhất. Màu đỏ chỉ phần giao HLAT; số liệu nhà đang xem và tổng khu vực được ghi riêng.

## Xuất bản đồ web

### Web HLAT

Trong tab kết quả, chọn **Xuất bản đồ web… → Web HLAT (tra cứu, so sánh A/B)…**, rồi chọn thư mục lưu. Plugin xuất dữ liệu và mở máy chủ cục bộ; giữ QGIS mở trong khi sử dụng.

Web hỗ trợ kéo/zoom, bật/tắt lớp, nhấp nhà xem thông tin, tìm FID/mã, lọc vùng/điện áp, thống kê, tải CSV và so sánh hai cấu hình khoảng cách A/B. Khi zoom từ 16, có thể tra cứu cả nhà nguồn ngoài tập vi phạm. Chọn **Tất cả vùng quản lý** hoặc **Xem toàn bộ** để bỏ lọc.

Tính lại trên web dùng GEOS-WASM trong CRS mét. Web Worker cần HTTP/HTTPS; nền OpenStreetMap cần Internet. Thư mục xuất có MoBanDoWeb.bat để mở lại bằng máy chủ cục bộ.

### QGIS2Web

1. Cài **qgis2web** trong **Plugins → Manage and Install Plugins → All**, cùng profile QGIS đang dùng HLAT.
2. Chạy phân tích HLAT → **Xuất bản đồ web… → Xuất qua QGIS2Web…**.
3. Giữ **Leaflet** và **Appearance → Template → hlat34-interactive**. Plugin chọn sẵn bốn lớp kết quả của lần chạy hiện tại.
4. Bấm **Local Export…**, chọn thư mục lưu. Chia sẻ toàn bộ thư mục xuất gồm index.html và tài nguyên.

Mẫu QGIS2Web có nền OpenStreetMap, tìm FID/mã, lọc vùng, danh mục, thống kê, CSV và thông tin khi nhấp nhà. Bộ chuyển tiếp đã kiểm thử với **QGIS2Web 5.0.0 / QGIS 3.44.13**. Nếu danh sách lớp cũ vẫn hiện, đóng QGIS2Web rồi mở lại từ HLAT.

## Cấu trúc mã nguồn

- **plugin/hlat_trungthe_34/**: mã nguồn plugin, icon, template PDF và tài nguyên web cần khi chạy.
- **hlat_trungthe_34.zip**: bộ cài trực tiếp vào QGIS.
- **README.md**: hướng dẫn cài đặt và sử dụng.
- **LICENSE.txt**: giấy phép mã nguồn.
- **.gitignore / .gitattributes**: cấu hình Git.

Dữ liệu nguồn và kết quả do người dùng chuẩn bị, lưu riêng bên ngoài thư mục mã nguồn.

Nếu cài từ mã nguồn, mở **Settings → User Profiles → Open Active Profile Folder**, vào **python/plugins/** và sao chép nguyên thư mục **hlat_trungthe_34** từ **plugin/** vào đó. Tạo thư mục **python/plugins/** nếu chưa có, khởi động lại QGIS rồi bật plugin trong trình quản lý plugin.

Để đóng gói mã đã sửa, nén thư mục **hlat_trungthe_34** thành ZIP. Bên trong ZIP phải có **hlat_trungthe_34/metadata.txt** và các tệp của plugin; bỏ các thư mục cache **__pycache__** và tệp **.pyc**.

## Giấy phép

Mã plugin dùng [MIT License](LICENSE.txt). Template và dữ liệu mẫu giữ quyền của bên cung cấp.

Thư viện kèm plugin: Leaflet 1.9.4 (BSD-2-Clause), GEOS-WASM 3.1.1 / GEOS 3.13.0 (LGPL-3.0-or-later), Proj4js 2.12.1 (MIT). Xem [thông báo thư viện](plugin/hlat_trungthe_34/web/vendor/NOTICE.txt).

QGIS2Web được cài riêng và dùng GPL-2.0-or-later: [mã nguồn QGIS2Web](https://github.com/qgis2web/qgis2web).
