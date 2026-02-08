import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QTreeView, QWidget,
    QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QFrame
)
from PySide6.QtCore import Qt, QModelIndex, QAbstractItemModel

# ==============================================================================
# TreeItem 节点结构
# ==============================================================================
class TreeItem:
    def __init__(self, data, parent=None):
        self.parent_item = parent
        self.child_items = []
        self.item_data = data

    def append_child(self, item):
        self.child_items.append(item)

    def child(self, row):
        return self.child_items[row] if 0 <= row < len(self.child_items) else None

    def child_count(self):
        return len(self.child_items)

    def parent(self):
        return self.parent_item

    def row(self):
        return self.parent_item.child_items.index(self) if self.parent_item else 0

    def data(self, col):
        return self.item_data[col] if 0 <= col < len(self.item_data) else None

    def set_data(self, col, value):
        if 0 <= col < len(self.item_data):
            self.item_data[col] = value
            return True
        return False

    def is_leaf(self):
        return self.child_count() == 0

# ==============================================================================
# 递归求和 Model
# ==============================================================================
class SumTreeModel(QAbstractItemModel):
    def __init__(self, headers, parent=None):
        super().__init__(parent)
        self.root_item = TreeItem(headers)
        self.headers = headers

    def index(self, row, col, parent=QModelIndex()):
        if not self.hasIndex(row, col, parent):
            return QModelIndex()
        parent_item = self.get_item(parent)
        child = parent_item.child(row)
        return self.createIndex(row, col, child) if child else QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QModelIndex()
        child_item = index.internalPointer()
        parent_item = child_item.parent()
        if parent_item == self.root_item or not parent_item:
            return QModelIndex()
        return self.createIndex(parent_item.row(), 0, parent_item)

    def rowCount(self, parent=QModelIndex()):
        return self.get_item(parent).child_count()

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        item = index.internalPointer()

        if role == Qt.DisplayRole or role == Qt.EditRole:
            col = index.column()
            if col == 0:
                return item.data(0)
            elif col == 1:
                return item.data(1)
            elif col == 2:
                if item.is_leaf():
                    return f"{item.data(2):.2f}"
                else:
                    return f"{self._recursive_sum(index):.2f}"

        if role == Qt.TextAlignmentRole:
            return Qt.AlignLeft | Qt.AlignVCenter

        return None

    def setData(self, index, value, role=Qt.EditRole):
        if not index.isValid() or role != Qt.EditRole:
            return False
        item = index.internalPointer()
        if index.column() != 2 or not item.is_leaf():
            return False
        try:
            val = float(value)
        except:
            val = 0.0
        item.set_data(2, val)
        self.dataChanged.emit(index, index)

        p = self.parent(index)
        while p.isValid():
            self.dataChanged.emit(p, p)
            p = self.parent(p)
        return True

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        base = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if index.column() == 2 and index.internalPointer().is_leaf():
            base |= Qt.ItemIsEditable
        return base

    def headerData(self, sec, orient, role=Qt.DisplayRole):
        if orient == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headers[sec]
        return None

    def get_item(self, index):
        return index.internalPointer() if index.isValid() else self.root_item

    def _recursive_sum(self, index):
        total = 0.0
        item = self.get_item(index)
        for row in range(item.child_count()):
            child_idx = self.index(row, 2, index)
            child_item = self.get_item(child_idx)
            if child_item.is_leaf():
                total += child_item.data(2)
            else:
                total += self._recursive_sum(child_idx)
        return total

    def clear(self):
        self.beginResetModel()
        self.root_item.child_items.clear()
        self.endResetModel()

# ==============================================================================
# 5 套主题（强区分、强样式）
# ==============================================================================
class Themes:
    # 1. 清爽浅色（蓝白现代）
    LIGHT = """
    QMainWindow, QWidget { background-color: #f3f6fb; color: #2c3e50; }
    QTreeView {
        background-color: #ffffff; border:1px solid #dce5f2; border-radius:8px; padding:4px;
        gridline-color:#eef2f8; alternate-background-color:#f9fbfd;
    }
    QTreeView::item { height:26px; border-radius:5px; padding-left:4px; }
    QTreeView::item:hover { background-color:#e1ecff; color:#1a57c0; }
    QTreeView::item:selected { background-color:#4a90e2; color:#fff; }
    QTreeView::header { background-color:#e8f0fe; border-bottom:1px solid #d1dff7; border-top-left-radius:8px; border-top-right-radius:8px; }
    QTreeView::header::section { background-color:#e8f0fe; color:#3b5a7a; padding:8px 6px; border-left:1px solid #d1dff7; font-weight:500; }
    QPushButton { background-color:#4a90e2; color:white; border:none; padding:7px 14px; border-radius:6px; }
    QPushButton:hover { background-color:#3b7bc9; }
    QComboBox { padding:6px 8px; border-radius:6px; border:1px solid #d1dff7; background-color:white; }
    """

    # 2. 经典深色（深蓝霓虹）
    DARK = """
    QMainWindow, QWidget { background-color:#1e2430; color:#e6edf3; }
    QTreeView {
        background-color:#272e3d; border:1px solid #3c465a; border-radius:8px; padding:4px;
        gridline-color:#333b4d; alternate-background-color:#2a3242;
    }
    QTreeView::item { height:26px; border-radius:5px; padding-left:4px; }
    QTreeView::item:hover { background-color:#323d52; color:#c7e1ff; }
    QTreeView::item:selected { background-color:#3a86e0; color:#fff; }
    QTreeView::header { background-color:#2f3747; border-bottom:1px solid #3c465a; border-top-left-radius:8px; border-top-right-radius:8px; }
    QTreeView::header::section { background-color:#2f3747; color:#c7e1ff; padding:8px 6px; border-left:1px solid #3c465a; font-weight:500; }
    QPushButton { background-color:#3a86e0; color:white; border:none; padding:7px 14px; border-radius:6px; }
    QComboBox { padding:6px 8px; border-radius:6px; border:1px solid #3c465a; background-color:#272e3d; color:#e6edf3; }
    """

    # 3. 护眼绿色（办公护眼）
    GREEN = """
    QMainWindow, QWidget { background-color:#f0f7f0; color:#2d4a31; }
    QTreeView {
        background-color:#fafdfa; border:1px solid #c8e6c9; border-radius:8px; padding:4px;
        gridline-color:#e8f5e9; alternate-background-color:#f5faf5;
    }
    QTreeView::item { height:26px; border-radius:5px; padding-left:4px; }
    QTreeView::item:hover { background-color:#c8e6c9; color:#1b5e20; }
    QTreeView::item:selected { background-color:#4caf50; color:white; }
    QTreeView::header { background-color:#e8f5e9; border-bottom:1px solid #c8e6c9; border-top-left-radius:8px; border-top-right-radius:8px; }
    QTreeView::header::section { background-color:#e8f5e9; color:#2e7d32; padding:8px 6px; border-left:1px solid #c8e6c9; font-weight:500; }
    QPushButton { background-color:#4caf50; color:white; border:none; padding:7px 14px; border-radius:6px; }
    QComboBox { padding:6px 8px; border-radius:6px; border:1px solid #c8e6c9; background-color:white; }
    """

    # 4. 紫色暗黑（科技感）
    PURPLE = """
    QMainWindow, QWidget { background-color:#1a1626; color:#f3e5f5; }
    QTreeView {
        background-color:#251f33; border:1px solid #4a3f6b; border-radius:8px; padding:4px;
        gridline-color:#3b3252; alternate-background-color:#2b243d;
    }
    QTreeView::item { height:26px; border-radius:5px; padding-left:4px; }
    QTreeView::item:hover { background-color:#3b3252; color:#e1bee7; }
    QTreeView::item:selected { background-color:#7e57c2; color:white; }
    QTreeView::header { background-color:#2f2743; border-bottom:1px solid #4a3f6b; border-top-left-radius:8px; border-top-right-radius:8px; }
    QTreeView::header::section { background-color:#2f2743; color:#d1c4e9; padding:8px 6px; border-left:1px solid #4a3f6b; font-weight:500; }
    QPushButton { background-color:#7e57c2; color:white; border:none; padding:7px 14px; border-radius:6px; }
    QComboBox { padding:6px 8px; border-radius:6px; border:1px solid #4a3f6b; background-color:#251f33; color:#f3e5f5; }
    """

    # 5. 极简黑白（高对比、干净）
    BW = """
    QMainWindow, QWidget { background-color:#ffffff; color:#000000; }
    QTreeView {
        background-color:#ffffff; border:1px solid #ccc; border-radius:8px; padding:4px;
        gridline-color:#eee; alternate-background-color:#fafafa;
    }
    QTreeView::item { height:26px; border-radius:5px; padding-left:4px; }
    QTreeView::item:hover { background-color:#e0e0e0; color:#000; }
    QTreeView::item:selected { background-color:#000000; color:#ffffff; }
    QTreeView::header { background-color:#f0f0f0; border-bottom:1px solid #ccc; border-top-left-radius:8px; border-top-right-radius:8px; }
    QTreeView::header::section { background-color:#f0f0f0; color:#222; padding:8px 6px; border-left:1px solid #ccc; font-weight:500; }
    QPushButton { background-color:#000; color:white; border:none; padding:7px 14px; border-radius:6px; }
    QComboBox { padding:6px 8px; border-radius:6px; border:1px solid #ccc; background-color:white; }
    """

# ==============================================================================
# 主界面
# ==============================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("QTreeView 5套主题 + 递归求和")
        self.resize(850, 650)

        self.headers = ["ID", "节点名称", "数值(求和)"]
        self.model = SumTreeModel(self.headers)
        self.init_ui()
        self.load_demo_data()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(16,16,16,16)
        layout.setSpacing(12)

        # 工具栏
        bar = QFrame()
        hbox = QHBoxLayout(bar)
        hbox.addWidget(QLabel("主题切换:"))

        self.cb_theme = QComboBox()
        self.cb_theme.addItems([
            "清爽浅色",
            "经典深色",
            "护眼绿色",
            "紫色暗黑",
            "极简黑白"
        ])
        self.cb_theme.currentTextChanged.connect(self.apply_theme)
        hbox.addWidget(self.cb_theme)

        btn_refresh = QPushButton("刷新数据")
        btn_refresh.clicked.connect(self.load_demo_data)
        hbox.addWidget(btn_refresh)
        hbox.addStretch()
        layout.addWidget(bar)

        # 树
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionBehavior(QTreeView.SelectRows)
        self.tree.setEditTriggers(QTreeView.DoubleClicked | QTreeView.EditKeyPressed)
        self.tree.setColumnWidth(0, 80)
        self.tree.setColumnWidth(1, 420)
        self.tree.setColumnWidth(2, 160)
        layout.addWidget(self.tree)

        # 默认主题
        self.cb_theme.setCurrentIndex(0)
        self.apply_theme(self.cb_theme.currentText())

    def apply_theme(self, name):
        theme_map = {
            "清爽浅色": Themes.LIGHT,
            "经典深色": Themes.DARK,
            "护眼绿色": Themes.GREEN,
            "紫色暗黑": Themes.PURPLE,
            "极简黑白": Themes.BW
        }
        self.setStyleSheet(theme_map.get(name, Themes.LIGHT))

    def load_demo_data(self):
        self.model.clear()
        root = self.model.root_item

        def add(parent, id_, name, val):
            item = TreeItem([id_, name, val], parent)
            parent.append_child(item)
            return item

        # 构造多层级数据
        p1 = add(root, 1, "总项目组A", 0)
        add(p1, 101, "模块A-1", 120.0)
        add(p1, 102, "模块A-2", 280.0)

        p2 = add(root, 2, "总项目组B", 0)
        g1 = add(p2, 201, "分组B-1", 0)
        add(g1, 20101, "任务B1-1", 75.5)
        add(g1, 20102, "任务B1-2", 166.0)
        add(p2, 202, "模块B-2", 350.0)

        self.tree.expandAll()

# ==============================================================================
# 启动
# ==============================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())ALTER TABLE bidding_details ADD COLUMN summary_id INT COMMENT '关联的汇总表版本ID' AFTER bidding_id;
ALTER TABLE bidding_details ADD COLUMN summary_item_name VARCHAR(500) COMMENT '关联的汇总项名称' AFTER summary_item_id;DROP TABLE bidding_detail_items;
DROP TABLE bidding_details;