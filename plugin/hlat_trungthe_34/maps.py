"""Bản đồ tổng quan và chi tiết, phân biệt hình nhà với diện tích giao HLAT."""
import math
from pathlib import Path

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    Qgis, QgsAbstractLayoutIterator, QgsFeature, QgsFillSymbol, QgsGeometry,
    QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend,
    QgsLayoutItemMap, QgsLayoutItemMapGrid, QgsLayoutItemPage, QgsLayoutItemScaleBar,
    QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize, QgsLegendStyle, QgsLineSymbol,
    QgsMarkerSymbol, QgsPalLayerSettings, QgsPrintLayout, QgsReadWriteContext,
    QgsRectangle, QgsSingleSymbolRenderer, QgsTextBufferSettings, QgsTextFormat,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)

LAYER_TITLES = {"hanh_lang": "Hành lang an toàn", "nha_vi_pham": "Nhà / khối nhà vi phạm",
                "phan_vi_pham": "Phần nhà trong hành lang", "thong_ke_vung": "Ranh giới vùng quản lý"}


def result_layers(path):
    layers = {}
    for key, title in LAYER_TITLES.items():
        layer = QgsVectorLayer(str(path) + "|layername=" + key, title, "ogr")
        if not layer.isValid(): raise RuntimeError("Không đọc được lớp kết quả: " + key)
        props = {
            "hanh_lang": {"color": "255,214,100,115", "outline_color": "181,129,0,255", "outline_width": "0.15"},
            "nha_vi_pham": {"color": "230,105,105,220", "outline_color": "150,30,30,255", "outline_width": "0.16"},
            "phan_vi_pham": {"color": "220,30,30,255", "outline_color": "180,0,0,255", "outline_width": "0.1"},
            "thong_ke_vung": {"color": "255,255,255,0", "outline_color": "55,55,55,255", "outline_width": "0.4"},
        }[key]
        layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(props)))
        layers[key] = layer
    return layers


def add_results(iface, path):
    from qgis.core import QgsProject
    layers = result_layers(path); project = QgsProject.instance()
    group = project.layerTreeRoot().insertGroup(0, "Kết quả HLAT - " + Path(path).stem)
    for key in ("phan_vi_pham", "nha_vi_pham", "hanh_lang", "thong_ke_vung"):
        project.addMapLayer(layers[key], False); group.addLayer(layers[key])
    extent = QgsRectangle(layers["thong_ke_vung"].extent()); extent.scale(1.05)
    iface.mapCanvas().setDestinationCrs(layers["thong_ke_vung"].crs())
    iface.mapCanvas().setExtent(extent); iface.mapCanvas().refresh()
    return layers


def _number(value, decimals=0):
    return format(float(value), ",.%df" % decimals).replace(",", "_").replace(".", ",").replace("_", ".")


def _largest_house(layers):
    return max(layers["nha_vi_pham"].getFeatures(), key=lambda f: float(f["dt_vp_m2"]), default=None)


def _extent(layers, detail):
    house = _largest_house(layers) if detail else None
    rect = QgsRectangle(house.geometry().boundingBox() if house else layers["thong_ke_vung"].extent())
    if house:
        rect.grow(max(35, max(rect.width(), rect.height()) * .15))
    else:
        rect.scale(1.07)
    # Cùng tỷ lệ khung với bản đồ chính: khung chỉ dẫn ở trang 1 khớp trang 2.
    ratio = 278 / 210
    width = max(rect.width(), rect.height() * ratio, 1)
    height = width / ratio
    center = rect.center()
    return QgsRectangle(center.x()-width/2, center.y()-height/2,
                        center.x()+width/2, center.y()+height/2)


def _labels(layer, expression, size=10):
    settings = QgsPalLayerSettings()
    settings.fieldName = expression
    settings.isExpression = True
    text = QgsTextFormat()
    text.setFont(QFont("Arial", size, QFont.Bold)); text.setSize(size)
    text.setColor(QColor("#293238"))
    halo = QgsTextBufferSettings(); halo.setEnabled(True)
    halo.setSize(.9); halo.setColor(QColor("white")); text.setBuffer(halo)
    settings.setFormat(text)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings)); layer.setLabelsEnabled(True)


def _geometry_layer(name, crs, geometry_type, geometries, symbol):
    layer = QgsVectorLayer(geometry_type, name, "memory"); layer.setCrs(crs)
    features = []
    for geometry in geometries:
        feature = QgsFeature(); feature.setGeometry(geometry); features.append(feature)
    layer.dataProvider().addFeatures(features); layer.updateExtents()
    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    return layer


def _print_layers(project, layers, detail, sources):
    roles = dict(zip(("lines", "houses", "zones"), sources)) if sources is not None else {
        layer.customProperty("hlat34/role", ""): layer for layer in project.mapLayers().values()
        if layer.customProperty("hlat34/role", "")}
    clones = {}
    styles = {
        "thong_ke_vung": ("Ranh giới vùng quản lý", {"color":"246,247,247,255", "outline_color":"100,112,117,255", "outline_width":"0.25"}),
        "hanh_lang": ("Hành lang an toàn", {"color":"255,232,168,255", "outline_color":"197,139,41,255", "outline_width":"0.12"}),
        "nha_vi_pham": ("Nhà có giao HLAT (toàn hình)", {"color":"249,239,236,255", "outline_color":"159,111,96,255", "outline_width":"0.18"}),
        "phan_vi_pham": ("Phần diện tích giao HLAT", {"color":"187,44,32,255", "outline_color":"151,36,26,255", "outline_width":"0.06"}),
    }
    for key, (name, properties) in styles.items():
        clone = layers[key].clone(); clone.setName(name); clone.setLabelsEnabled(False)
        clone.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(properties)))
        clones[key] = clone
    if "lines" in roles:
        clone = roles["lines"].clone(); clone.setName("Đường dây trung thế"); clone.setLabelsEnabled(False)
        clone.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({
            "line_color":"40,91,117,255", "line_width":"0.20" if detail else "0.12"})))
        clones["lines"] = clone
    if detail:
        if "houses" in roles:
            clone = roles["houses"].clone(); clone.setName("Nhà hiện trạng"); clone.setLabelsEnabled(False)
            clone.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
                "color":"232,234,235,255", "outline_color":"179,184,187,255", "outline_width":"0.10"})))
            clones["background"] = clone
        house = _largest_house(layers)
        if house:
            selected = _geometry_layer("Nhà đang xem chi tiết", layers["nha_vi_pham"].crs(), "MultiPolygon",
                [house.geometry()], QgsFillSymbol.createSimple({"color":"255,255,255,0",
                 "outline_color":"39,45,49,255", "outline_width":"0.40", "outline_style":"dash"}))
            _labels(selected, "'FID %s'" % int(house["source_fid"]), 9)
            clones["selected"] = selected
        order = ("selected", "lines", "phan_vi_pham", "hanh_lang", "nha_vi_pham", "background", "thong_ke_vung")
    else:
        points = _geometry_layer("Vị trí nhà có giao HLAT", layers["nha_vi_pham"].crs(), "Point",
            [f.geometry().pointOnSurface() for f in layers["nha_vi_pham"].getFeatures()],
            QgsMarkerSymbol.createSimple({"name":"circle", "color":"187,44,32,255", "outline_style":"no", "size":"0.70"}))
        clones["points"] = points
        if _largest_house(layers):
            frame = _geometry_layer("Khung chi tiết ở trang 2", layers["hanh_lang"].crs(), "Polygon",
                [QgsGeometry.fromRect(_extent(layers, True))], QgsFillSymbol.createSimple({
                    "color":"255,255,255,0", "outline_color":"39,45,49,255", "outline_width":"0.5"}))
            _labels(frame, "'2'", 10); clones["detail_frame"] = frame
        _labels(clones["thong_ke_vung"], '"vung_ql"')
        order = ("detail_frame", "points", "lines", "thong_ke_vung")
    return clones, [clones[key] for key in order if key in clones]


def _nice_interval(value):
    power = 10 ** math.floor(math.log10(max(value, .01)))
    return min((power, 2*power, 5*power, 10*power), key=lambda candidate: abs(candidate-value))


def make_layout(project, layers, metrics, detail=False, sources=None):
    layout = QgsPrintLayout(project); layout.initializeDefaults()
    template = Path(__file__).parent / "assets" / "BanDoBacNinh.qpt"
    retained_frame = None
    if template.exists():
        doc = QDomDocument(); doc.setContent(template.read_text(encoding="utf-8"))
        layout.loadFromTemplate(doc, QgsReadWriteContext())
        for item in list(layout.items()):
            if isinstance(item, QgsLayoutItemPage): continue
            if isinstance(item, QgsLayoutItemShape) and retained_frame is None:
                retained_frame = item; continue
            if hasattr(item, "attemptMove"): layout.removeLayoutItem(item)
    layout.pageCollection().pages()[0].setPageSize("A3", QgsLayoutItemPage.Landscape)
    layout.setName("HLAT34_ChiTiet" if detail else "HLAT34_TongQuan")
    layout.setCustomProperty("source_template", "BanDoBacNinh.qpt - bộ dữ liệu thực hành QGIS 2026")
    frame = retained_frame or QgsLayoutItemShape(layout)
    frame.setShapeType(QgsLayoutItemShape.Rectangle)
    frame.setSymbol(QgsFillSymbol.createSimple({"color":"255,255,255,0", "outline_color":"0,0,0,255", "outline_width":"0.3"}))
    if retained_frame is None: layout.addLayoutItem(frame)
    frame.attemptMove(QgsLayoutPoint(8, 8)); frame.attemptResize(QgsLayoutSize(404, 281))

    def label(text, x, y, width, height, size=10, bold=False, center=False, right=False):
        item = QgsLayoutItemLabel(layout); item.setText(text)
        font = QFont("Arial", size); font.setBold(bold)
        item.setFont(font); item.setFontColor(QColor("#20282d"))
        if center: item.setHAlign(Qt.AlignHCenter)
        if right: item.setHAlign(Qt.AlignRight)
        layout.addLayoutItem(item)
        item.attemptMove(QgsLayoutPoint(x,y)); item.attemptResize(QgsLayoutSize(width,height))
        return item

    label("GIÁM SÁT HÀNH LANG AN TOÀN LƯỚI ĐIỆN TRUNG THẾ", 14, 11, 392, 10, 16, True, True)
    label("02 / CHI TIẾT PHẦN NHÀ GIAO HÀNH LANG" if detail else "01 / TỔNG QUAN CÁC VÙNG QUẢN LÝ",
          14, 23, 392, 7, 11, False, True)
    clones, map_layers = _print_layers(project, layers, detail, sources)
    # Giữ bản sao sống tới khi xuất xong, không đổi ký hiệu/lớp trên map canvas.
    layout._hlat_layers = list(clones.values())
    map_item = QgsLayoutItemMap(layout); layout.addLayoutItem(map_item)
    map_item.setId("main_map")
    map_item.attemptMove(QgsLayoutPoint(20,43)); map_item.attemptResize(QgsLayoutSize(278,210))
    map_item.setCrs(layers["hanh_lang"].crs()); map_item.setLayers(map_layers); map_item.setKeepLayerSet(True)
    map_item.zoomToExtent(_extent(layers, detail)); map_item.setFrameEnabled(True)
    grid = map_item.grid(); grid.setEnabled(True)
    grid.setStyle(QgsLayoutItemMapGrid.Cross)
    interval = _nice_interval(map_item.extent().width()/5)
    grid.setIntervalX(interval); grid.setIntervalY(interval)
    grid.setCrossLength(.7); grid.setAnnotationEnabled(True)
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll, QgsLayoutItemMapGrid.Top)
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll, QgsLayoutItemMapGrid.Right)
    grid.setAnnotationPrecision(0); grid.setAnnotationFont(QFont("Arial", 8))
    grid.setAnnotationFrameDistance(1.5)
    grid.setLineSymbol(QgsLineSymbol.createSimple({"line_color":"155,163,167,255", "line_width":"0.08"}))

    house = _largest_house(layers)
    if detail and house:
        label("NHÀ ĐƯỢC CHỌN XEM CHI TIẾT", 312, 40, 90, 7, 10, True)
        label("FID nguồn: %s" % house["source_fid"], 312, 49, 90, 6, 11, True)
        label("Vùng: " + str(house["vung_ql"]), 312, 57, 90, 8, 10)
        label("Diện tích toàn nhà: %s m²" % _number(house["dt_nha_m2"], 2), 312, 67, 90, 6, 10)
        label("Diện tích giao: %s m²" % _number(house["dt_vp_m2"], 2), 312, 75, 90, 6, 11, True)
        label("Tỷ lệ giao / toàn nhà: %s%%" % _number(house["ty_le_pct"], 2), 312, 83, 90, 6, 10)
        label("Chọn nhà có diện tích giao lớn nhất.", 312, 92, 90, 6, 9)
    elif detail:
        label("KHÔNG CÓ NHÀ GIAO HÀNH LANG", 312, 40, 90, 9, 10, True)
        label("Trang này thể hiện phạm vi các vùng\nquản lý của lần phân tích.", 312, 52, 90, 15, 10)
    else:
        label("TOÀN BỘ KHU VỰC PHÂN TÍCH", 312, 40, 90, 7, 10, True)
        label(_number(metrics["violation_houses"]) + " nhà / khối nhà", 312, 49, 90, 7, 13, True)
        label(_number(metrics["violation_area_m2"], 2) + " m² giao hành lang", 312, 58, 90, 7, 11, True)
        label(_number(metrics["zone_count"]) + " vùng quản lý", 312, 67, 90, 6, 10)

    legend = QgsLayoutItemLegend(layout); legend.setTitle("CHÚ GIẢI")
    legend.setId("legend")
    legend.setAutoUpdateModel(False); root = legend.model().rootGroup(); root.removeAllChildren()
    legend_order = ("phan_vi_pham", "hanh_lang", "lines", "nha_vi_pham", "selected", "background", "thong_ke_vung") if detail else (
        "points", "lines", "thong_ke_vung", "detail_frame")
    for key in legend_order:
        if key in clones: root.addLayer(clones[key])
    legend.setStyleFont(QgsLegendStyle.Title, QFont("Arial", 10, QFont.Bold))
    for style in (QgsLegendStyle.Group, QgsLegendStyle.Subgroup, QgsLegendStyle.SymbolLabel):
        legend.setStyleFont(style, QFont("Arial", 9))
    legend.setBoxSpace(0); layout.addLayoutItem(legend)
    legend.attemptMove(QgsLayoutPoint(313, 106 if detail else 81))

    if not detail:
        label("THỐNG KÊ THEO VÙNG", 312, 125, 90, 7, 10, True)
        label("Vùng quản lý", 312, 135, 42, 6, 9, True)
        label("Nhà", 353, 135, 13, 6, 9, True, right=True)
        label("DT giao (m²)", 366, 135, 36, 6, 9, True, right=True)
        rows = list(layers["thong_ke_vung"].getFeatures())
        # Với nhiều vùng hơn, chia trang thống kê riêng trong CSV thay vì cắt nhãn.
        for index, feature in enumerate(rows[:10]):
            y = 143 + index*6
            label(str(feature["vung_ql"]), 312, y, 42, 6, 9)
            label(_number(feature["so_nha"]), 353, y, 13, 6, 9, right=True)
            label(_number(feature["dt_vp_m2"], 2), 366, y, 36, 6, 9, right=True)
        if len(rows) > 10:
            label("Hiển thị 10/%s vùng; xem đủ trong CSV." % len(rows), 312, 205, 90, 7, 9)
        label("Ký hiệu điểm chỉ vị trí nhà, không biểu\ndiễn kích thước hay diện tích vi phạm.\nSố nhà theo vùng có thể trùng qua ranh giới.", 312, 215, 90, 17, 9)
    else:
        label("ĐỌC BẢN ĐỒ", 312, 162, 90, 7, 10, True)
        label("Màu đỏ chỉ phần nhà giao hành lang.\nPhần còn lại của nhà không được cộng\nvào diện tích giao.", 312, 171, 90, 17, 10)
        label("TOÀN BỘ KHU VỰC PHÂN TÍCH", 312, 195, 90, 7, 10, True)
        label("%s nhà / khối nhà · %s vùng" % (_number(metrics["violation_houses"]), _number(metrics["zone_count"])),
              312, 204, 90, 6, 10)
        label("%s m² giao hành lang" % _number(metrics["violation_area_m2"], 2), 312, 212, 90, 6, 10)
        label("Các tổng số trên thuộc toàn bộ lần chạy,\nkhông phải riêng khung chi tiết bên trái.", 312, 221, 90, 12, 9)

    distances = metrics.get("distances_m", [4,3,2])
    label("KHOẢNG CÁCH MỖI PHÍA ĐƯỜNG DÂY", 312, 239, 90, 6, 9, True)
    label("35 kV: %g m; 22 kV: %g m; cấp còn lại: %g m" % tuple(distances), 312, 247, 90, 6, 9)
    label("Buffer: %s phân đoạn mỗi 1/4 cung tròn" % metrics.get("buffer_segments_per_quadrant", 8),
          312, 255, 90, 5, 8)

    scale = QgsLayoutItemScaleBar(layout); scale.setStyle("Single Box"); scale.setLinkedMap(map_item)
    scale.setId("scale_bar"); scale.applyDefaultSize(); scale.setFont(QFont("Arial", 8))
    kilometers = map_item.extent().width() >= 10000
    scale.setUnits(Qgis.DistanceUnit.Kilometers if kilometers else Qgis.DistanceUnit.Meters)
    scale.setUnitLabel("km" if kilometers else "m")
    scale.setNumberOfSegments(2); scale.setNumberOfSegmentsLeft(0)
    scale.setUnitsPerSegment(_nice_interval(map_item.extent().width()/8)/(1000 if kilometers else 1))
    scale.setHeight(1.5)
    layout.addLayoutItem(scale); scale.attemptMove(QgsLayoutPoint(20,264))
    label("Tỷ lệ 1 : " + _number(map_item.scale()), 160, 264, 90, 8, 9)
    label("BẮC  ↑", 373, 262, 30, 10, 11, True, right=True)
    area_note = "Diện tích: ellipsoid WGS84." if metrics.get("area_ellipsoid") == "WGS84" else "Diện tích tính theo giao hình học 2D."
    label("Hệ tọa độ: %s · Đơn vị tọa độ: mét · %s" % (layers["hanh_lang"].crs().authid(), area_note),
          19, 277, 380, 6, 9)
    label("Dữ liệu: các lớp đầu vào và kết quả của lần phân tích.", 19, 283, 280, 5, 8)
    label("HLAT Trung thế · %s / 02" % ("02" if detail else "01"), 331, 283, 72, 5, 8, right=True)
    return layout


class _MapPages(QgsAbstractLayoutIterator):
    """Giữ hai layout và xuất bằng API PDF của QGIS, không qua máy in ảnh."""
    def __init__(self, layouts):
        super().__init__()
        self.layouts = layouts
        self.index = -1

    def beginRender(self):
        self.index = -1
        return bool(self.layouts)

    def endRender(self):
        return True

    def count(self):
        return len(self.layouts)

    def next(self):
        self.index += 1
        return self.index < len(self.layouts)

    def layout(self):
        return self.layouts[max(0, min(self.index, len(self.layouts)-1))]

    def filePath(self, baseFilePath, extension):
        return baseFilePath + "." + extension


def export_maps(project, layers, metrics, destination, sources=None):
    layouts = [make_layout(project, layers, metrics, detail, sources) for detail in (False, True)]
    settings = QgsLayoutExporter.PdfExportSettings()
    settings.dpi = 300; settings.forceVectorOutput = True
    settings.rasterizeWholeImage = False; settings.simplifyGeometries = False
    settings.textRenderFormat = Qgis.TextRenderFormat.AlwaysText
    code, error = QgsLayoutExporter.exportToPdf(_MapPages(layouts), str(destination), settings)
    if code != QgsLayoutExporter.Success:
        raise RuntimeError("Không xuất được PDF. " + (error or str(code)))
