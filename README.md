# HLAT Trung thế — Plugin QGIS

Plugin tính diện tích phần nhà và khối nhà nằm trong hành lang an toàn lưới điện trung thế, thống kê theo vùng quản lý điện lực.

Phiên bản **1.2.8**. Đã kiểm thử với **QGIS 3.44.13 / Python 3.12 trên Windows**.

## Chức năng

- Chọn lớp đường dây, trường cấp điện áp, lớp nhà và lớp vùng quản lý.
- Nhập khoảng cách hành lang cho 35 kV, 22 kV và cấp điện áp khác.
- Điều chỉnh số phân đoạn Buffer, mặc định 5 cho mỗi 1/4 cung tròn.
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
4. Mặc định plugin xét **toàn bộ polygon trong lớp nhà**, kể cả Cụm dân cư. Chỉ bật **Chỉ lấy Nhà và Khối nhà…** khi muốn lọc trường phanLoai. Khi không có trường này, plugin xét toàn bộ lớp nhà.
5. Nhập khoảng cách mỗi phía đường dây: mặc định **35 kV: 4 m; 22 kV: 3 m; cấp khác: 2 m**. Ô **Số phân đoạn Buffer** mặc định **5**, có thể chỉnh từ 1 đến 128; số này điều khiển độ chia cung tròn ở đầu và góc đường dây, không phải khoảng cách hành lang.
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

Với cấu hình **4/3/2 m**, **5 phân đoạn Buffer**, giữ mặc định **không lọc loại nhà** và 8 vùng trên, kết quả tham chiếu là **1.211 đối tượng, 136.072,22 m²** trên ellipsoid WGS84. Trong đó có **27 Cụm dân cư**; bật bộ lọc Nhà/Khối nhà sẽ còn **1.184 đối tượng** và diện tích tương ứng nhỏ hơn.

| Vùng quản lý | Số đối tượng | Diện tích trong HLAT (m²) |
| --- | ---: | ---: |
| KV Quế Võ | 104 | 3.018,83 |
| KV Lương Tài | 103 | 2.978,88 |
| KV Thuận Thành | 176 | 4.503,56 |
| KV Gia Bình | 61 | 1.088,73 |
| KV Yên Phong | 97 | 3.055,43 |
| KV Tiên Du | 129 | 5.047,95 |
| KV Từ Sơn | 203 | 7.561,14 |
| KV Kinh Bắc | 338 | 108.817,70 |

Các số trên được tính từ dữ liệu, không gán sẵn trong mã xử lý. Plugin dùng được với khu vực khác theo ba lớp bạn chọn. Để cập nhật kết quả từ bản cũ, cài ZIP mới, khởi động lại QGIS và chạy phân tích với **tên .gpkg mới**. Plugin giữ nguyên các tệp kết quả đã lưu trước đó.

## Kết quả

Với tên ket_qua.gpkg, plugin lưu cùng thư mục:

| Tệp | Nội dung |
| --- | --- |
| ket_qua.gpkg | Các lớp hanh_lang, nha_vi_pham, phan_vi_pham, thong_ke_vung |
| ket_qua_danh_muc.csv | Danh mục phần nhà giao hành lang theo vùng |
| ket_qua_thong_ke.csv | Số nhà và diện tích theo vùng, m² và ha |
| ket_qua_nhat_ky.csv | Các bản ghi bị bỏ hoặc sửa hình học |
| ket_qua_thong_tin.json | Tham số, CRS, ellipsoid đo diện tích, số phân đoạn Buffer, thời gian và số liệu tổng hợp |

**source_fid** là khóa đối chiếu đối tượng nguồn. **ty_le_pct** là diện tích phần giao HLAT chia diện tích toàn nhà, nhân 100. Một nhà qua ranh giới có thể xuất hiện ở nhiều vùng; diện tích được chia theo phần giao tương ứng.

Giải thuật dùng **Buffer → UnaryUnion → Intersection nhà → Intersection vùng → diện tích**. Buffer và giao hình học 2D chạy trong CRS mét; các trường diện tích được đo bằng **QgsDistanceArea trên ellipsoid WGS84**, tương ứng phép đo `$area` của QGIS khi project đặt ellipsoid WGS84. Chỉ tính phần giao có diện tích dương. Số phân đoạn Buffer mặc định 5; lựa chọn khác được lưu trong thông tin lần chạy.

PDF có trang tổng quan và trang chi tiết nhà có diện tích giao lớn nhất. Màu đỏ chỉ phần giao HLAT; số liệu nhà đang xem và tổng khu vực được ghi riêng.

## Xuất bản đồ web

### Web HLAT

Trong tab kết quả, chọn **Xuất bản đồ web… → Web HLAT (tra cứu, so sánh A/B)…**, rồi chọn thư mục lưu. Plugin xuất dữ liệu và mở máy chủ cục bộ; giữ QGIS mở trong khi sử dụng.

Web hỗ trợ kéo/zoom, bật/tắt lớp, nhấp nhà xem thông tin, tìm FID/mã, lọc vùng/điện áp, thống kê, tải CSV và so sánh hai cấu hình khoảng cách A/B. Khi zoom từ 16, có thể tra cứu cả nhà nguồn ngoài tập vi phạm. Chọn **Tất cả vùng quản lý** hoặc **Xem toàn bộ** để bỏ lọc.

Tính lại trên web dùng GEOS-WASM trong CRS mét, giữ số phân đoạn Buffer đã chọn trong QGIS và đo diện tích WGS84 bằng GeographicLib. Web xuất từ kết quả cũ vẫn giữ cấu hình đo của lần chạy cũ. Web Worker cần HTTP/HTTPS; nền OpenStreetMap cần Internet. Thư mục xuất có MoBanDoWeb.bat để mở lại bằng máy chủ cục bộ.

### QGIS2Web

1. Cài **qgis2web** trong **Plugins → Manage and Install Plugins → All**, cùng profile QGIS đang dùng HLAT.
2. Chạy phân tích HLAT → **Xuất bản đồ web… → Xuất qua QGIS2Web…**.
3. Giữ **Leaflet** và **Appearance → Template → hlat34-interactive**. Plugin chọn sẵn bốn lớp kết quả của lần chạy hiện tại.
4. Bấm **Local Export…**, chọn thư mục lưu. Chia sẻ toàn bộ thư mục xuất gồm index.html và tài nguyên.
5. Trong HLAT, chọn **Xuất bản đồ web… → Mở lại bản đồ web…**, chọn **index.html** vừa xuất. Plugin mở qua `http://127.0.0.1:…` để trình duyệt gửi Referer khi tải nền. Giữ QGIS mở trong lúc xem.

Mẫu QGIS2Web có nền OpenStreetMap, tìm FID/mã, lọc vùng, danh mục, thống kê, CSV và thông tin khi nhấp nhà. Bộ chuyển tiếp đã kiểm thử với **QGIS2Web 5.0.0 / QGIS 3.44.13**. Nếu danh sách lớp cũ vẫn hiện, đóng QGIS2Web rồi mở lại từ HLAT.

### Mở lại bản đồ và xử lý nền 403

**Xuất bản đồ web… → Mở lại bản đồ web…** mở được cả Web HLAT và kết quả QGIS2Web đã lưu, kể cả khi chưa chạy phân tích trong phiên QGIS hiện tại. Chọn `index.html` của bản đồ; plugin khởi động máy chủ chỉ trên máy bạn và mở trình duyệt. Có thể dùng cách này với bản xuất cũ mà không phải tính lại dữ liệu.

Nhấp đúp `index.html` mở bằng `file://`, không gửi Referer HTTP. [OpenStreetMap yêu cầu Referer cho bản đồ trên web](https://operations.osmfoundation.org/policies/tiles/); cách mở trực tiếp có thể làm nền xuất hiện **403 Access blocked**. Bản xuất mới tắt nền trực tuyến khi mở bằng file và hiển thị hướng dẫn; các lớp kết quả, tìm kiếm và thống kê QGIS2Web vẫn sử dụng được.

Nếu muốn mở độc lập với QGIS, tại thư mục chứa `index.html`, mở Terminal và chạy:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Mở **http://127.0.0.1:8000/** trong trình duyệt và giữ Terminal đang chạy. Nếu cổng 8000 đang dùng, chọn cổng khác và đổi địa chỉ tương ứng. Không tải lại liên tục khi dịch vụ từ chối; có thể chọn **Nền trắng** để tiếp tục tra cứu các lớp kết quả.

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

Thư viện kèm plugin: Leaflet 1.9.4 (BSD-2-Clause), GEOS-WASM 3.1.1 / GEOS 3.13.0 (LGPL-3.0-or-later), Proj4js 2.12.1 (MIT), [GeographicLib Geodesic 2.2.0](https://github.com/geographiclib/geographiclib-js/tree/v2.2.0) (MIT). Xem [thông báo thư viện](plugin/hlat_trungthe_34/web/vendor/NOTICE.txt).

QGIS2Web được cài riêng và dùng GPL-2.0-or-later: [mã nguồn QGIS2Web](https://github.com/qgis2web/qgis2web).
