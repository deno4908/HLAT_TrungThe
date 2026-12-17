"""Mở QGIS2Web đã cài trong profile, chuẩn bị bốn lớp kết quả HLAT.

QGIS2Web là phụ thuộc tùy chọn. Bộ chuyển tiếp giao diện này được kiểm tra
với QGIS2Web 5.0.0; không gọi trực tiếp các hàm writer nội bộ của plugin đó.
"""
import json
from pathlib import Path
import sys
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QTreeWidgetItemIterator
from qgis.core import QgsApplication, QgsProject, QgsSettings


class Qgis2WebNotInstalled(RuntimeError):
    pass


def prepare_template(layers):
    """Tạo template trong profile từ full-screen của QGIS2Web đang cài.

    Chỉ phân phối CSS/JS do nhóm viết. Template gốc được đọc từ QGIS2Web
    lúc chạy; HTML xuất ra chứa sẵn tiện ích, không cần nạp thêm qua CDN.
    """
    source = Path(sys.modules['qgis2web'].__file__).parent / 'templates/full-screen.html'
    template = source.read_text(encoding='utf-8')
    assets = Path(__file__).parent / 'qgis2web_web'
    config = json.dumps({'names': {key: layer.name() for key, layer in layers.items()}}, ensure_ascii=True)
    config = config.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    css = assets.joinpath('style.css').read_text(encoding='utf-8')
    js = 'window.HLAT_Q2W_CONFIG=' + config + ';\n' + assets.joinpath('app.js').read_text(encoding='utf-8')
    if '</head>' not in template or '</body>' not in template:
        raise RuntimeError('Template full-screen của QGIS2Web không hợp lệ.')
    template = template.replace('lang="en"', 'lang="vi"').replace(
        'initial-scale=1,user-scalable=no,maximum-scale=1,width=device-width', 'width=device-width,initial-scale=1')
    template = template.replace('</head>', '<meta name="referrer" content="strict-origin-when-cross-origin">\n</head>')
    template = template.replace('</head>', '<!-- HLAT34 generated interactive template -->\n<style>\n' + css + '\n</style>\n</head>')
    # QGIS2Web 5.0 đọc template bằng encoding mặc định của Windows. JS dùng
    # Unicode escapes để tiếng Việt đúng cả trên máy dùng code page ANSI.
    script = js.encode('ascii', 'backslashreplace').decode('ascii')
    template = template.replace('</body>', '<script>\n' + script + '\n</script>\n</body>')
    target = Path(QgsApplication.qgisSettingsDirPath()) / 'qgis2web/templates/hlat34-interactive.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(template, encoding='ascii')
    return target.stem


def open_qgis2web(layers):
    """Trả về cửa sổ xuất chính thức; giữ nguyên cây lớp/map canvas QGIS."""
    import qgis.utils as utils

    required = ("hanh_lang", "nha_vi_pham", "phan_vi_pham", "thong_ke_vung")
    project = QgsProject.instance()
    selected = set()
    for key in required:
        layer = layers.get(key)
        try:
            valid = layer is not None and layer.isValid() and project.mapLayer(layer.id()) is layer
        except RuntimeError:
            valid = False
        if not valid:
            raise RuntimeError("Lớp kết quả đã bị xóa hoặc không hợp lệ: " + key + ". Chạy lại phân tích trước khi xuất.")
        selected.add(layer.id())

    plugin = utils.plugins.get("qgis2web")
    if plugin is None:
        utils.updateAvailablePlugins()
        if "qgis2web" not in utils.available_plugins:
            raise Qgis2WebNotInstalled(
                "Cài QGIS2Web trong profile QGIS đang mở: Plugins → Manage and Install Plugins → All, "
                "tìm qgis2web và bấm Install Plugin. Sau đó trở lại HLAT và chọn xuất qua QGIS2Web."
            )
        if not utils.loadPlugin("qgis2web") or not utils.startPlugin("qgis2web"):
            raise RuntimeError("Không khởi động được QGIS2Web. Kiểm tra thông báo của QGIS hoặc cập nhật QGIS2Web trong trình quản lý plugin.")
        QgsSettings().setValue("/PythonPlugins/qgis2web", True)
        plugin = utils.plugins["qgis2web"]

    template_name = prepare_template(layers)
    plugin.run()
    window = getattr(plugin, "dlg", None)
    tree = getattr(window, "layersTree", None)
    if tree is None:
        raise RuntimeError("Phiên bản QGIS2Web này không hỗ trợ chuẩn bị lớp tự động. Dùng QGIS2Web 5.0.0 hoặc chọn bốn lớp kết quả thủ công trong cửa sổ vừa mở.")

    # Chỉ sửa lựa chọn trong cửa sổ xuất, không đổi trạng thái bật/tắt lớp của project.
    items = []
    iterator = QTreeWidgetItemIterator(tree)
    while iterator.value() is not None:
        items.append(iterator.value())
        iterator += 1
    layer_items = [item for item in items if getattr(item, "layer", None) is not None]
    if not selected.issubset({item.layer.id() for item in layer_items}):
        raise RuntimeError("Cửa sổ QGIS2Web đang giữ danh sách lớp cũ. Đóng cửa sổ QGIS2Web rồi bấm xuất lại để nhận kết quả mới.")

    was_blocked = tree.blockSignals(True)
    try:
        for item in items:
            if hasattr(item, "layers") and hasattr(item, "name"):
                item.setCheckState(0, Qt.Unchecked)
        for item in layer_items:
            checked = item.layer.id() in selected
            item.setCheckState(0, Qt.Checked if checked else Qt.Unchecked)
            if checked:
                item.visibleCheck.setChecked(True)
                item.interactiveCheck.setChecked(True)
                if hasattr(item, "pbfVectorTileCheck"):
                    item.pbfVectorTileCheck.setChecked(False)
                parent = item.parent()
                while parent is not None:
                    parent.setCheckState(0, Qt.Checked)
                    parent = parent.parent()
    finally:
        tree.blockSignals(was_blocked)
    window.leaflet.setChecked(True)
    window.populateLayerSearch()
    window.populateAttrFilter()
    template_item = window.items['Appearance']['Template']
    if template_item.combo.findText(template_name) < 0:
        template_item.combo.addItem(template_name)
    template_item.setValue(template_name)
    window.items['Appearance']['Layers list'].setValue('Expanded')
    window.items['Scale/Zoom']['Match project CRS'].setValue(False)
    window.raise_()
    window.activateWindow()
    return window
