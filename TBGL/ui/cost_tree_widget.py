"""
工程造价树形控件
UI仅负责显示，所有计算由数据库完成
"""
from typing import List, Dict, Optional, Callable
from PySide6.QtWidgets import (
    QTreeWidget, QTreeWidgetItem, QHeaderView, QAbstractItemView,
    QMenu, QInputDialog, QMessageBox, QDialog, QVBoxLayout,
    QHBoxLayout, QLabel, QLineEdit, QDoubleSpinBox, QComboBox,
    QPushButton, QTableWidget, QTableWidgetItem, QTextEdit
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont, QColor, QAction

from ..data.cost_models import CostItem, ResourceItem, ItemType, ResourceType
from ..data.cost_database import CostDatabase


class CostTreeWidget(QTreeWidget):
    """造价树形控件 - 仅显示，不计算"""

    # 信号
    item_data_changed = Signal(int)  # 数据变更信号，参数为变更的节点ID
    totals_updated = Signal(dict)  # 汇总数据更新信号

    def __init__(self, cost_db: CostDatabase, parent=None):
        super().__init__(parent)
        self.cost_db = cost_db
        self.version_id: Optional[int] = None
        self._item_map: Dict[int, QTreeWidgetItem] = {}  # ID到树节点的映射
        self._data_map: Dict[int, CostItem] = {}  # ID到数据对象的映射

        self._setup_ui()
        self._setup_connections()

    def _setup_ui(self):
        """设置UI"""
        # 设置列
        self.setColumnCount(18)
        self.setHeaderLabels([
            "序号", "项目编码", "项目名称", "规格型号", "单位", "工程量",
            "人工单价", "主材单价", "辅材单价", "机械单价", "其他单价",
            "人工合价", "主材合价", "辅材合价", "机械合价", "其他合价",
            "综合合价", "综合单价"
        ])

        # 设置列宽
        self.setColumnWidth(0, 60)   # 序号
        self.setColumnWidth(1, 100)  # 项目编码
        self.setColumnWidth(2, 300)  # 项目名称
        self.setColumnWidth(3, 150)  # 规格型号
        self.setColumnWidth(4, 60)   # 单位
        self.setColumnWidth(5, 100)  # 工程量

        # 单价列
        for col in range(6, 11):
            self.setColumnWidth(col, 100)

        # 合价列
        for col in range(11, 18):
            self.setColumnWidth(col, 100)

        # 设置表头
        header = self.header()
        header.setSectionResizeMode(2, QHeaderView.Stretch)  # 项目名称自适应
        header.setStretchLastSection(False)

        # 设置选择模式
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)

        # 启用排序
        self.setSortingEnabled(True)

        # 设置右键菜单
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def _setup_connections(self):
        """设置信号连接"""
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.itemChanged.connect(self._on_item_changed)
        self.itemDoubleClicked.connect(self._on_item_double_clicked)

        # 定时刷新（每2秒检查一次数据更新）
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._check_data_updates)
        self._refresh_timer.start(2000)

    def load_version(self, version_id: int):
        """加载版本数据"""
        self.version_id = version_id
        self.clear()
        self._item_map.clear()
        self._data_map.clear()

        # 从数据库获取所有项目
        items_data = self.cost_db.get_version_items(version_id)

        # 构建树形结构
        root_items = []
        child_items = []

        for item_data in items_data:
            cost_item = self._dict_to_cost_item(item_data)
            self._data_map[cost_item.id] = cost_item

            if cost_item.parent_id is None:
                root_items.append(cost_item)
            else:
                child_items.append(cost_item)

        # 先添加根节点
        for root_item in sorted(root_items, key=lambda x: x.sort_order):
            tree_item = self._create_tree_item(root_item)
            self.addTopLevelItem(tree_item)
            self._item_map[root_item.id] = tree_item
            self._build_tree_recursive(tree_item, root_item.id, child_items)

        # 展开第一层
        self.expandToDepth(0)

        # 更新汇总
        self._update_totals()

    def _build_tree_recursive(self, parent_tree_item: QTreeWidgetItem,
                              parent_id: int, all_items: List[CostItem]):
        """递归构建树"""
        children = [item for item in all_items if item.parent_id == parent_id]
        children.sort(key=lambda x: x.sort_order)

        for child in children:
            tree_item = self._create_tree_item(child)
            parent_tree_item.addChild(tree_item)
            self._item_map[child.id] = tree_item
            self._build_tree_recursive(tree_item, child.id, all_items)

    def _create_tree_item(self, cost_item: CostItem) -> QTreeWidgetItem:
        """创建树节点"""
        tree_item = QTreeWidgetItem()
        tree_item.setData(0, Qt.UserRole, cost_item.id)

        # 设置显示文本
        self._update_tree_item_text(tree_item, cost_item)

        # 设置对齐方式
        tree_item.setTextAlignment(0, Qt.AlignCenter)  # 序号居中
        tree_item.setTextAlignment(4, Qt.AlignCenter)  # 单位居中

        # 数值列右对齐
        for col in range(5, 18):
            tree_item.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)

        # 根据层级设置字体
        if cost_item.level <= 2:
            font = QFont("Microsoft YaHei", 10, QFont.Bold)
            for col in range(18):
                tree_item.setFont(col, font)

        # 设置颜色（根据节点类型）
        self._set_item_color(tree_item, cost_item)

        return tree_item

    def _update_tree_item_text(self, tree_item: QTreeWidgetItem, cost_item: CostItem):
        """更新树节点显示文本"""
        tree_item.setText(0, cost_item.sequence)
        tree_item.setText(1, cost_item.code)
        tree_item.setText(2, cost_item.name)
        tree_item.setText(3, cost_item.specification)
        tree_item.setText(4, cost_item.unit)
        tree_item.setText(5, self._format_number(cost_item.quantity))

        # 单价
        tree_item.setText(6, self._format_number(cost_item.labor_price))
        tree_item.setText(7, self._format_number(cost_item.main_material_price))
        tree_item.setText(8, self._format_number(cost_item.aux_material_price))
        tree_item.setText(9, self._format_number(cost_item.machinery_price))
        tree_item.setText(10, self._format_number(cost_item.other_price))

        # 合价
        tree_item.setText(11, self._format_number(cost_item.labor_amount))
        tree_item.setText(12, self._format_number(cost_item.main_material_amount))
        tree_item.setText(13, self._format_number(cost_item.aux_material_amount))
        tree_item.setText(14, self._format_number(cost_item.machinery_amount))
        tree_item.setText(15, self._format_number(cost_item.other_amount))

        # 综合
        tree_item.setText(16, self._format_number(cost_item.comprehensive_price))
        tree_item.setText(17, self._format_number(cost_item.unit_price))

    def _set_item_color(self, tree_item: QTreeWidgetItem, cost_item: CostItem):
        """根据节点类型设置颜色"""
        colors = {
            "unit_project": QColor(200, 230, 255),  # 浅蓝
            "single_project": QColor(200, 255, 230),  # 浅绿
            "division": QColor(255, 255, 200),  # 浅黄
            "bill_item": QColor(255, 255, 255),  # 白色
            "quota_item": QColor(245, 245, 245),  # 浅灰
        }

        bg_color = colors.get(cost_item.item_type.value, QColor(255, 255, 255))
        for col in range(18):
            tree_item.setBackground(col, bg_color)

    def _format_number(self, value: float) -> str:
        """格式化数字"""
        if value is None or value == 0:
            return ""
        return f"{value:,.2f}"

    def _dict_to_cost_item(self, data: Dict) -> CostItem:
        """字典转CostItem对象"""
        return CostItem(
            id=data.get('id'),
            version_id=data.get('version_id', 0),
            parent_id=data.get('parent_id'),
            item_type=ItemType(data.get('item_type', 'bill_item')),
            sequence=data.get('sequence', ''),
            code=data.get('code', ''),
            name=data.get('name', ''),
            specification=data.get('specification', ''),
            description=data.get('description', ''),
            unit=data.get('unit', ''),
            quantity=float(data.get('quantity') or 0),
            unit_price=float(data.get('unit_price') or 0),
            labor_price=float(data.get('labor_price') or 0),
            main_material_price=float(data.get('main_material_price') or 0),
            aux_material_price=float(data.get('aux_material_price') or 0),
            machinery_price=float(data.get('machinery_price') or 0),
            other_price=float(data.get('other_price') or 0),
            labor_amount=float(data.get('labor_amount') or 0),
            main_material_amount=float(data.get('main_material_amount') or 0),
            aux_material_amount=float(data.get('aux_material_amount') or 0),
            machinery_amount=float(data.get('machinery_amount') or 0),
            other_amount=float(data.get('other_amount') or 0),
            direct_cost=float(data.get('direct_cost') or 0),
            profit_amount=float(data.get('profit_amount') or 0),
            management_amount=float(data.get('management_amount') or 0),
            tax_amount=float(data.get('tax_amount') or 0),
            comprehensive_price=float(data.get('comprehensive_price') or 0),
            sort_order=data.get('sort_order', 0),
            level=data.get('level', 1),
            path=data.get('path', ''),
            is_leaf=bool(data.get('is_leaf', False))
        )

    def _on_item_changed(self, item: QTreeWidgetItem, column: int):
        """单元格编辑完成"""
        if column not in [5, 6, 7, 8, 9, 10]:  # 只允许编辑工程量和单价
            return

        item_id = item.data(0, Qt.UserRole)
        if not item_id:
            return

        # 获取新值
        new_value = item.text(column).replace(',', '').strip()
        try:
            new_value = float(new_value) if new_value else 0
        except ValueError:
            # 恢复旧值
            cost_item = self._data_map.get(item_id)
            if cost_item:
                old_values = {
                    5: cost_item.quantity,
                    6: cost_item.labor_price,
                    7: cost_item.main_material_price,
                    8: cost_item.aux_material_price,
                    9: cost_item.machinery_price,
                    10: cost_item.other_price
                }
                item.setText(column, self._format_number(old_values.get(column, 0)))
            return

        # 更新数据库（触发器会自动计算）
        field_map = {
            5: 'quantity',
            6: 'labor_price',
            7: 'main_material_price',
            8: 'aux_material_price',
            9: 'machinery_price',
            10: 'other_price'
        }

        field_name = field_map.get(column)
        if field_name:
            self.cost_db.db.execute_update(
                f"UPDATE cost_items SET {field_name} = %s WHERE id = %s",
                (new_value, item_id)
            )

            # 重新加载该节点数据
            self._refresh_item(item_id)

            # 发出数据变更信号
            self.item_data_changed.emit(item_id)

    def _refresh_item(self, item_id: int):
        """刷新单个节点"""
        # 从数据库重新查询
        result = self.cost_db.db.execute_query(
            "SELECT * FROM cost_items WHERE id = %s", (item_id,)
        )

        if result:
            cost_item = self._dict_to_cost_item(result[0])
            self._data_map[item_id] = cost_item

            # 更新UI
            tree_item = self._item_map.get(item_id)
            if tree_item:
                self._update_tree_item_text(tree_item, cost_item)

    def _check_data_updates(self):
        """检查数据更新（定时器调用）"""
        if not self.version_id:
            return

        # 查询最近更新的节点
        result = self.cost_db.db.execute_query(
            """
            SELECT id FROM cost_items
            WHERE version_id = %s
            AND updated_at > DATE_SUB(NOW(), INTERVAL 3 SECOND)
            """,
            (self.version_id,)
        )

        if result:
            for row in result:
                self._refresh_item(row['id'])

            # 更新汇总
            self._update_totals()

    def _update_totals(self):
        """更新汇总数据"""
        if not self.version_id:
            return

        totals = self.cost_db.get_version_totals(self.version_id)
        self.totals_updated.emit(totals)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """双击编辑"""
        item_id = item.data(0, Qt.UserRole)
        if not item_id:
            return

        cost_item = self._data_map.get(item_id)
        if not cost_item:
            return

        # 如果是定额项目，打开资源明细编辑
        if cost_item.item_type.value == 'quota_item':
            self._edit_resources(cost_item)

    def _edit_resources(self, cost_item: CostItem):
        """编辑资源明细"""
        dialog = ResourceEditDialog(self.cost_db, cost_item.id, self)
        if dialog.exec() == QDialog.Accepted:
            # 刷新当前节点
            self._refresh_item(cost_item.id)

    def _show_context_menu(self, position):
        """显示右键菜单"""
        item = self.itemAt(position)
        if not item:
            return

        menu = QMenu(self)

        # 添加节点
        add_action = QAction("添加子节点", self)
        add_action.triggered.connect(self._add_child_item)
        menu.addAction(add_action)

        # 删除节点
        delete_action = QAction("删除节点", self)
        delete_action.triggered.connect(self._delete_item)
        menu.addAction(delete_action)

        # 编辑资源（仅定额项目）
        item_id = item.data(0, Qt.UserRole)
        cost_item = self._data_map.get(item_id)
        if cost_item and cost_item.item_type.value == 'quota_item':
            menu.addSeparator()
            resource_action = QAction("编辑工料机", self)
            resource_action.triggered.connect(lambda: self._edit_resources(cost_item))
            menu.addAction(resource_action)

        menu.exec(self.viewport().mapToGlobal(position))

    def _add_child_item(self):
        """添加子节点"""
        current_item = self.currentItem()
        if not current_item:
            return

        parent_id = current_item.data(0, Qt.UserRole)
        if not parent_id:
            return

        # 弹出对话框输入基本信息
        name, ok = QInputDialog.getText(self, "添加节点", "请输入项目名称:")
        if not ok or not name:
            return

        # 创建新节点
        new_id = self.cost_db.create_cost_item(
            version_id=self.version_id,
            item_type='bill_item',
            name=name,
            parent_id=parent_id,
            sequence="",
            unit="",
            quantity=0
        )

        # 刷新显示
        self.load_version(self.version_id)

    def _delete_item(self):
        """删除节点"""
        current_item = self.currentItem()
        if not current_item:
            return

        item_id = current_item.data(0, Qt.UserRole)
        if not item_id:
            return

        # 确认删除
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除该节点及其所有子节点吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 删除数据库记录（级联删除会自动处理子节点）
            self.cost_db.db.execute_update(
                "DELETE FROM cost_items WHERE id = %s", (item_id,)
            )

            # 刷新显示
            self.load_version(self.version_id)

    def get_selected_item(self) -> Optional[CostItem]:
        """获取当前选中的项目"""
        current_item = self.currentItem()
        if not current_item:
            return None

        item_id = current_item.data(0, Qt.UserRole)
        return self._data_map.get(item_id)


class ResourceEditDialog(QDialog):
    """资源明细编辑对话框"""

    def __init__(self, cost_db: CostDatabase, cost_item_id: int, parent=None):
        super().__init__(parent)
        self.cost_db = cost_db
        self.cost_item_id = cost_item_id
        self.setWindowTitle("编辑工料机明细")
        self.resize(800, 500)
        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 资源明细表格
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "类型", "编码", "名称", "规格", "单位", "消耗量", "损耗率%", "单价"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.Stretch)  # 名称列自适应

        layout.addWidget(self.table)

        # 按钮
        btn_layout = QHBoxLayout()

        add_btn = QPushButton("添加")
        add_btn.clicked.connect(self._add_resource)
        btn_layout.addWidget(add_btn)

        delete_btn = QPushButton("删除")
        delete_btn.clicked.connect(self._delete_resource)
        btn_layout.addWidget(delete_btn)

        btn_layout.addStretch()

        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(save_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    def _load_data(self):
        """加载资源明细"""
        resources = self.cost_db.get_resource_items(self.cost_item_id)

        self.table.setRowCount(len(resources))
        for row, res in enumerate(resources):
            self._set_resource_row(row, res)

    def _set_resource_row(self, row: int, res: Dict):
        """设置资源行数据"""
        # 类型下拉框
        type_combo = QComboBox()
        type_combo.addItems(["人工", "主材", "辅材", "机械", "其他"])
        type_map = {
            'labor': 0, 'main_material': 1, 'aux_material': 2,
            'machinery': 3, 'other': 4
        }
        type_combo.setCurrentIndex(type_map.get(res.get('resource_type', 'other'), 4))
        self.table.setCellWidget(row, 0, type_combo)

        # 编码
        self.table.setItem(row, 1, QTableWidgetItem(res.get('resource_code', '')))

        # 名称
        self.table.setItem(row, 2, QTableWidgetItem(res.get('resource_name', '')))

        # 规格
        self.table.setItem(row, 3, QTableWidgetItem(res.get('specification', '')))

        # 单位
        self.table.setItem(row, 4, QTableWidgetItem(res.get('unit', '')))

        # 消耗量
        self.table.setItem(row, 5, QTableWidgetItem(str(res.get('consumption', 0))))

        # 损耗率
        self.table.setItem(row, 6, QTableWidgetItem(str(res.get('loss_rate', 0))))

        # 单价
        self.table.setItem(row, 7, QTableWidgetItem(str(res.get('unit_price', 0))))

        # 保存ID
        self.table.item(row, 0).setData(Qt.UserRole, res.get('id'))

    def _add_resource(self):
        """添加资源"""
        row = self.table.rowCount()
        self.table.insertRow(row)

        # 类型下拉框
        type_combo = QComboBox()
        type_combo.addItems(["人工", "主材", "辅材", "机械", "其他"])
        self.table.setCellWidget(row, 0, type_combo)

        # 空数据
        for col in range(1, 8):
            self.table.setItem(row, col, QTableWidgetItem(""))

    def _delete_resource(self):
        """删除资源"""
        current_row = self.table.currentRow()
        if current_row < 0:
            return

        # 获取ID
        item = self.table.item(current_row, 0)
        if item:
            res_id = item.data(Qt.UserRole)
            if res_id:
                # 删除数据库记录
                self.cost_db.db.execute_update(
                    "DELETE FROM resource_items WHERE id = %s", (res_id,)
                )

        self.table.removeRow(current_row)

    def accept(self):
        """保存并关闭"""
        # 保存所有资源明细
        for row in range(self.table.rowCount()):
            self._save_resource_row(row)

        super().accept()

    def _save_resource_row(self, row: int):
        """保存资源行"""
        # 获取类型
        type_combo = self.table.cellWidget(row, 0)
        type_map = ["labor", "main_material", "aux_material", "machinery", "other"]
        resource_type = type_map[type_combo.currentIndex()]

        # 获取其他字段
        resource_code = self.table.item(row, 1).text() if self.table.item(row, 1) else ""
        resource_name = self.table.item(row, 2).text() if self.table.item(row, 2) else ""
        specification = self.table.item(row, 3).text() if self.table.item(row, 3) else ""
        unit = self.table.item(row, 4).text() if self.table.item(row, 4) else ""

        try:
            consumption = float(self.table.item(row, 5).text() or 0)
        except:
            consumption = 0

        try:
            loss_rate = float(self.table.item(row, 6).text() or 0)
        except:
            loss_rate = 0

        try:
            unit_price = float(self.table.item(row, 7).text() or 0)
        except:
            unit_price = 0

        # 获取ID
        item = self.table.item(row, 0)
        res_id = item.data(Qt.UserRole) if item else None

        if res_id:
            # 更新
            self.cost_db.db.execute_update(
                """
                UPDATE resource_items
                SET resource_type = %s, resource_code = %s, resource_name = %s,
                    specification = %s, unit = %s, consumption = %s,
                    loss_rate = %s, unit_price = %s
                WHERE id = %s
                """,
                (resource_type, resource_code, resource_name, specification,
                 unit, consumption, loss_rate, unit_price, res_id)
            )
        else:
            # 插入
            self.cost_db.create_resource_item(
                cost_item_id=self.cost_item_id,
                resource_type=resource_type,
                resource_name=resource_name,
                resource_code=resource_code,
                specification=specification,
                unit=unit,
                consumption=consumption,
                loss_rate=loss_rate,
                unit_price=unit_price
            )
