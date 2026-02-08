"""
工程造价数据模型类
"""
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class ItemType(Enum):
    """造价项目类型"""
    ROOT = "root"  # 根节点
    UNIT_PROJECT = "unit_project"  # 单位工程
    SINGLE_PROJECT = "single_project"  # 单项工程
    DIVISION = "division"  # 分部工程
    BILL_ITEM = "bill_item"  # 清单项
    QUOTA_ITEM = "quota_item"  # 定额项目


class ResourceType(Enum):
    """资源类型"""
    LABOR = "labor"  # 人工
    MAIN_MATERIAL = "main_material"  # 主材
    AUX_MATERIAL = "aux_material"  # 辅材
    MACHINERY = "machinery"  # 机械
    OTHER = "other"  # 其他


class PriceMode(Enum):
    """单价模式"""
    STANDARD = "standard"  # 标准单价（不含利润管理税金）
    FULL_COST = "full_cost"  # 全费用单价（含利润管理税金）


@dataclass
class BiddingVersion:
    """投标版本"""
    id: Optional[int] = None
    bidding_id: int = 0
    version_code: str = "V1.0"
    version_name: str = "初始版本"

    # 全局费率
    profit_rate: float = 0.0  # 利润费率%
    management_rate: float = 0.0  # 管理费费率%
    tax_rate: float = 0.0  # 税金费率%

    # 单价模式
    price_mode: PriceMode = PriceMode.FULL_COST

    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class CostItem:
    """造价项目"""
    id: Optional[int] = None
    version_id: int = 0
    parent_id: Optional[int] = None
    item_type: ItemType = ItemType.BILL_ITEM

    # 基础信息
    sequence: str = ""  # 序号
    code: str = ""  # 项目编码
    name: str = ""  # 项目名称
    specification: str = ""  # 规格型号
    description: str = ""  # 项目特征描述
    unit: str = ""  # 计量单位
    quantity: float = 0.0  # 工程量

    # 综合单价（计算列）
    unit_price: float = 0.0

    # 各项单价
    labor_price: float = 0.0  # 人工单价
    main_material_price: float = 0.0  # 主材单价
    aux_material_price: float = 0.0  # 辅材单价
    machinery_price: float = 0.0  # 机械单价
    other_price: float = 0.0  # 其他单价

    # 各项合价
    labor_amount: float = 0.0  # 人工合价
    main_material_amount: float = 0.0  # 主材合价
    aux_material_amount: float = 0.0  # 辅材合价
    machinery_amount: float = 0.0  # 机械合价
    other_amount: float = 0.0  # 其他合价

    # 直接费（计算列）
    direct_cost: float = 0.0

    # 利润、管理费、税金
    profit_amount: float = 0.0  # 利润合价
    management_amount: float = 0.0  # 管理费合价
    tax_amount: float = 0.0  # 税金合价

    # 综合合价
    comprehensive_price: float = 0.0

    # 层级信息
    sort_order: int = 0
    level: int = 1
    path: str = ""
    is_leaf: bool = False

    # 子节点（仅用于UI显示）
    children: List['CostItem'] = field(default_factory=list)

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @property
    def is_root(self) -> bool:
        """是否为根节点"""
        return self.parent_id is None

    @property
    def display_name(self) -> str:
        """显示名称"""
        if self.sequence:
            return f"{self.sequence} {self.name}"
        return self.name


@dataclass
class ResourceItem:
    """资源明细（工料机）"""
    id: Optional[int] = None
    cost_item_id: int = 0
    resource_type: ResourceType = ResourceType.OTHER

    # 资源信息
    resource_code: str = ""  # 资源编码
    resource_name: str = ""  # 资源名称
    specification: str = ""  # 规格型号
    unit: str = ""  # 单位

    # 数量和价格
    consumption: float = 0.0  # 消耗量
    loss_rate: float = 0.0  # 损耗率
    unit_price: float = 0.0  # 单价

    # 合价（计算列）
    amount: float = 0.0

    sort_order: int = 0

    @property
    def display_type(self) -> str:
        """显示类型名称"""
        type_names = {
            ResourceType.LABOR: "人工",
            ResourceType.MAIN_MATERIAL: "主材",
            ResourceType.AUX_MATERIAL: "辅材",
            ResourceType.MACHINERY: "机械",
            ResourceType.OTHER: "其他"
        }
        return type_names.get(self.resource_type, "其他")

    @property
    def effective_consumption(self) -> float:
        """有效消耗量（考虑损耗）"""
        if self.resource_type == ResourceType.MAIN_MATERIAL:
            return self.consumption * (1 + self.loss_rate)
        return self.consumption
