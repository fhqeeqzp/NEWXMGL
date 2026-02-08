"""
新的投标明细数据库模块
支持层级结构：单位工程 → 单项工程 → 分部工程 → 清单项 → 定额项目
数据库负责所有计算
"""
from typing import List, Optional, Dict, Any
from datetime import datetime


class NewDetailDatabase:
    """新的投标明细数据库操作类"""

    def __init__(self, db_manager=None):
        if db_manager:
            self.db = db_manager
        else:
            # 尝试从配置获取数据库连接
            try:
                from ..config import DB_CONFIG
                from ..data.database import DatabaseManager
                self.db = DatabaseManager(DB_CONFIG)
            except Exception as e:
                print(f"初始化数据库连接失败: {e}")
                self.db = None

    def init_tables(self) -> bool:
        """初始化新的明细表结构"""
        if not self.db:
            print("错误: 数据库管理器未初始化")
            return False

        try:
            print("开始初始化新的明细表...")

            # 1. 创建新的明细主表（支持层级）
            print("创建 new_bidding_details 表...")
            self._create_detail_table()

            # 2. 创建工料机明细表
            print("创建 new_detail_resources 表...")
            self._create_resource_table()

            # 3. 创建存储过程和触发器
            print("创建存储过程和触发器...")
            try:
                self._create_procedures_and_triggers()
            except Exception as e:
                print(f"警告: 存储过程创建失败: {e}")
                print("将继续使用基本功能")

            print("✓ 新的明细表初始化完成")
            return True

        except Exception as e:
            print(f"初始化新的明细表失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _create_detail_table(self):
        """创建新的明细主表"""
        sql = """
        CREATE TABLE IF NOT EXISTS new_bidding_details (
            id INT AUTO_INCREMENT PRIMARY KEY,
            bidding_id INT NOT NULL COMMENT '投标ID',
            parent_id INT DEFAULT NULL COMMENT '父节点ID',

            -- 节点类型
            item_type ENUM('unit_project', 'single_project', 'division', 'bill_item', 'quota_item')
                NOT NULL COMMENT '节点类型：单位工程/单项工程/分部工程/清单项/定额项目',

            -- 基础信息
            sequence VARCHAR(50) COMMENT '序号',
            code VARCHAR(100) COMMENT '项目编码',
            name VARCHAR(500) NOT NULL COMMENT '项目名称',
            specification VARCHAR(500) COMMENT '规格型号',
            description TEXT COMMENT '项目特征描述',
            unit VARCHAR(50) COMMENT '计量单位',
            quantity DECIMAL(15, 4) DEFAULT 0 COMMENT '工程量',

            -- 各项单价（手动输入或从工料机汇总）
            labor_price DECIMAL(15, 2) DEFAULT 0 COMMENT '人工单价',
            main_material_price DECIMAL(15, 2) DEFAULT 0 COMMENT '主材单价',
            aux_material_price DECIMAL(15, 2) DEFAULT 0 COMMENT '辅材单价',
            machinery_price DECIMAL(15, 2) DEFAULT 0 COMMENT '机械单价',
            other_price DECIMAL(15, 2) DEFAULT 0 COMMENT '其他单价',

            -- 各项合价（计算列）
            labor_amount DECIMAL(15, 2) AS (quantity * labor_price) STORED COMMENT '人工合价',
            main_material_amount DECIMAL(15, 2) AS (quantity * main_material_price) STORED COMMENT '主材合价',
            aux_material_amount DECIMAL(15, 2) AS (quantity * aux_material_price) STORED COMMENT '辅材合价',
            machinery_amount DECIMAL(15, 2) AS (quantity * machinery_price) STORED COMMENT '机械合价',
            other_amount DECIMAL(15, 2) AS (quantity * other_price) STORED COMMENT '其他合价',

            -- 直接费合计（计算列）
            direct_cost DECIMAL(15, 2) AS (
                quantity * (labor_price + main_material_price + aux_material_price +
                           machinery_price + other_price)
            ) STORED COMMENT '直接费合计',

            -- 利润、管理费、税金（通过费率计算）
            profit_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '利润合价',
            management_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '管理费合价',
            tax_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '税金合价',

            -- 综合合价
            comprehensive_price DECIMAL(15, 2) DEFAULT 0 COMMENT '综合合价',

            -- 综合单价（计算列）
            unit_price DECIMAL(15, 2) AS (
                CASE WHEN quantity > 0 THEN comprehensive_price / quantity ELSE 0 END
            ) STORED COMMENT '综合单价',

            -- 费率（从投标主表继承，可单独调整）
            profit_rate DECIMAL(5, 2) DEFAULT NULL COMMENT '利润费率%（NULL表示使用全局费率）',
            management_rate DECIMAL(5, 2) DEFAULT NULL COMMENT '管理费费率%',
            tax_rate DECIMAL(5, 2) DEFAULT NULL COMMENT '税金费率%',

            -- 层级信息
            sort_order INT DEFAULT 0 COMMENT '排序顺序',
            level INT DEFAULT 1 COMMENT '层级深度',
            path VARCHAR(500) COMMENT '节点路径（如：/1/2/5/）',

            -- 版本信息
            version_code VARCHAR(20) DEFAULT 'V1.0' COMMENT '版本号',
            is_active BOOLEAN DEFAULT TRUE COMMENT '是否生效',

            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

            FOREIGN KEY (bidding_id) REFERENCES biddings(id) ON DELETE CASCADE,
            FOREIGN KEY (parent_id) REFERENCES new_bidding_details(id) ON DELETE CASCADE,

            INDEX idx_bidding_parent (bidding_id, parent_id),
            INDEX idx_bidding_version (bidding_id, version_code),
            INDEX idx_bidding_type (bidding_id, item_type),
            INDEX idx_path (path)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='新的投标明细表（支持层级）'
        """
        self.db.execute_update(sql)
        print("✓ 创建表: new_bidding_details")

    def _create_resource_table(self):
        """创建工料机明细表"""
        sql = """
        CREATE TABLE IF NOT EXISTS new_detail_resources (
            id INT AUTO_INCREMENT PRIMARY KEY,
            detail_id INT NOT NULL COMMENT '关联的明细项ID（定额项目）',

            -- 资源类型
            resource_type ENUM('labor', 'main_material', 'aux_material', 'machinery', 'other')
                NOT NULL COMMENT '资源类型：人工/主材/辅材/机械/其他',

            -- 资源信息
            resource_code VARCHAR(100) COMMENT '资源编码',
            resource_name VARCHAR(200) COMMENT '资源名称',
            specification VARCHAR(200) COMMENT '规格型号',
            unit VARCHAR(50) COMMENT '单位',

            -- 消耗量和价格
            consumption DECIMAL(15, 6) DEFAULT 0 COMMENT '消耗量（定额单位消耗）',
            loss_rate DECIMAL(5, 4) DEFAULT 0 COMMENT '损耗率（如：0.05表示5%）',
            unit_price DECIMAL(15, 2) DEFAULT 0 COMMENT '单价',

            -- 合价（计算列，主材考虑损耗）
            amount DECIMAL(15, 2) AS (
                CASE
                    WHEN resource_type = 'main_material'
                    THEN consumption * (1 + loss_rate) * unit_price
                    ELSE consumption * unit_price
                END
            ) STORED COMMENT '合价',

            sort_order INT DEFAULT 0 COMMENT '排序',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (detail_id) REFERENCES new_bidding_details(id) ON DELETE CASCADE,
            INDEX idx_detail_type (detail_id, resource_type)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工料机明细表'
        """
        self.db.execute_update(sql)
        print("✓ 创建表: new_detail_resources")

    def _create_procedures_and_triggers(self):
        """创建存储过程和触发器"""
        # 删除已存在的
        self._drop_existing()

        # 创建触发器
        self._create_triggers()

        print("✓ 创建存储过程和触发器")

    def _drop_existing(self):
        """删除已存在的存储过程和触发器"""
        procedures = ['calc_quota_price', 'calc_bill_price', 'calc_parent_summary']
        for proc in procedures:
            try:
                self.db.execute_update(f"DROP PROCEDURE IF EXISTS {proc}")
            except:
                pass

        triggers = [
            'trg_new_resource_insert', 'trg_new_resource_update', 'trg_new_resource_delete',
            'trg_new_detail_insert', 'trg_new_detail_update'
        ]
        for trig in triggers:
            try:
                self.db.execute_update(f"DROP TRIGGER IF EXISTS {trig}")
            except:
                pass

    def _create_triggers(self):
        """创建触发器"""
        # 工料机 INSERT 触发器 - 更新定额项目单价
        sql_insert = """
        CREATE TRIGGER trg_new_resource_insert
        AFTER INSERT ON new_detail_resources
        FOR EACH ROW
        BEGIN
            DECLARE v_item_type VARCHAR(20);
            DECLARE v_quantity DECIMAL(15, 4);

            SELECT item_type, quantity INTO v_item_type, v_quantity
            FROM new_bidding_details WHERE id = NEW.detail_id;

            -- 如果是定额项目，重新计算单价
            IF v_item_type = 'quota_item' AND v_quantity > 0 THEN
                UPDATE new_bidding_details
                SET
                    labor_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                          WHERE detail_id = NEW.detail_id AND resource_type='labor'), 0) / v_quantity,
                    main_material_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                  WHERE detail_id = NEW.detail_id AND resource_type='main_material'), 0) / v_quantity,
                    aux_material_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                 WHERE detail_id = NEW.detail_id AND resource_type='aux_material'), 0) / v_quantity,
                    machinery_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                              WHERE detail_id = NEW.detail_id AND resource_type='machinery'), 0) / v_quantity,
                    other_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                          WHERE detail_id = NEW.detail_id AND resource_type='other'), 0) / v_quantity,
                    comprehensive_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                  WHERE detail_id = NEW.detail_id), 0)
                WHERE id = NEW.detail_id;
            END IF;
        END
        """
        self.db.execute_update(sql_insert)

        # 工料机 UPDATE 触发器
        sql_update = """
        CREATE TRIGGER trg_new_resource_update
        AFTER UPDATE ON new_detail_resources
        FOR EACH ROW
        BEGIN
            DECLARE v_item_type VARCHAR(20);
            DECLARE v_quantity DECIMAL(15, 4);

            SELECT item_type, quantity INTO v_item_type, v_quantity
            FROM new_bidding_details WHERE id = NEW.detail_id;

            IF v_item_type = 'quota_item' AND v_quantity > 0 THEN
                UPDATE new_bidding_details
                SET
                    labor_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                          WHERE detail_id = NEW.detail_id AND resource_type='labor'), 0) / v_quantity,
                    main_material_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                  WHERE detail_id = NEW.detail_id AND resource_type='main_material'), 0) / v_quantity,
                    aux_material_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                 WHERE detail_id = NEW.detail_id AND resource_type='aux_material'), 0) / v_quantity,
                    machinery_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                              WHERE detail_id = NEW.detail_id AND resource_type='machinery'), 0) / v_quantity,
                    other_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                          WHERE detail_id = NEW.detail_id AND resource_type='other'), 0) / v_quantity,
                    comprehensive_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                  WHERE detail_id = NEW.detail_id), 0)
                WHERE id = NEW.detail_id;
            END IF;
        END
        """
        self.db.execute_update(sql_update)

        # 工料机 DELETE 触发器
        sql_delete = """
        CREATE TRIGGER trg_new_resource_delete
        AFTER DELETE ON new_detail_resources
        FOR EACH ROW
        BEGIN
            DECLARE v_item_type VARCHAR(20);
            DECLARE v_quantity DECIMAL(15, 4);

            SELECT item_type, quantity INTO v_item_type, v_quantity
            FROM new_bidding_details WHERE id = OLD.detail_id;

            IF v_item_type = 'quota_item' AND v_quantity > 0 THEN
                UPDATE new_bidding_details
                SET
                    labor_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                          WHERE detail_id = OLD.detail_id AND resource_type='labor'), 0) / v_quantity,
                    main_material_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                  WHERE detail_id = OLD.detail_id AND resource_type='main_material'), 0) / v_quantity,
                    aux_material_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                 WHERE detail_id = OLD.detail_id AND resource_type='aux_material'), 0) / v_quantity,
                    machinery_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                              WHERE detail_id = OLD.detail_id AND resource_type='machinery'), 0) / v_quantity,
                    other_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                          WHERE detail_id = OLD.detail_id AND resource_type='other'), 0) / v_quantity,
                    comprehensive_price = IFNULL((SELECT SUM(amount) FROM new_detail_resources
                                                  WHERE detail_id = OLD.detail_id), 0)
                WHERE id = OLD.detail_id;
            END IF;
        END
        """
        self.db.execute_update(sql_delete)

        # 明细项 INSERT 触发器 - 设置路径
        sql_detail_insert = """
        CREATE TRIGGER trg_new_detail_insert
        BEFORE INSERT ON new_bidding_details
        FOR EACH ROW
        BEGIN
            DECLARE v_parent_path VARCHAR(500);
            DECLARE v_parent_level INT;

            IF NEW.parent_id IS NULL THEN
                SET NEW.level = 1;
                SET NEW.path = CONCAT('/', NEW.id, '/');
            ELSE
                SELECT level, path INTO v_parent_level, v_parent_path
                FROM new_bidding_details WHERE id = NEW.parent_id;
                SET NEW.level = v_parent_level + 1;
                SET NEW.path = CONCAT(v_parent_path, NEW.id, '/');
            END IF;
        END
        """
        self.db.execute_update(sql_detail_insert)

    # ==================== CRUD 操作 ====================

    def create_detail_item(self, bidding_id: int, item_type: str, name: str,
                          parent_id: int = None, **kwargs) -> int:
        """创建明细项"""
        sql = """
        INSERT INTO new_bidding_details
        (bidding_id, parent_id, item_type, sequence, code, name, specification,
         description, unit, quantity, labor_price, main_material_price,
         aux_material_price, machinery_price, other_price, comprehensive_price,
         profit_rate, management_rate, tax_rate, sort_order, version_code)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            bidding_id, parent_id, item_type,
            kwargs.get('sequence', ''),
            kwargs.get('code', ''),
            name,
            kwargs.get('specification', ''),
            kwargs.get('description', ''),
            kwargs.get('unit', ''),
            kwargs.get('quantity', 0),
            kwargs.get('labor_price', 0),
            kwargs.get('main_material_price', 0),
            kwargs.get('aux_material_price', 0),
            kwargs.get('machinery_price', 0),
            kwargs.get('other_price', 0),
            kwargs.get('comprehensive_price', 0),
            kwargs.get('profit_rate'),
            kwargs.get('management_rate'),
            kwargs.get('tax_rate'),
            kwargs.get('sort_order', 0),
            kwargs.get('version_code', 'V1.0')
        )
        self.db.execute_update(sql, params)

        result = self.db.execute_query("SELECT LAST_INSERT_ID() as id")
        return result[0]['id'] if result else 0

    def create_resource_item(self, detail_id: int, resource_type: str,
                            resource_name: str, **kwargs) -> int:
        """创建工料机明细"""
        sql = """
        INSERT INTO new_detail_resources
        (detail_id, resource_type, resource_code, resource_name, specification,
         unit, consumption, loss_rate, unit_price, sort_order)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            detail_id, resource_type,
            kwargs.get('resource_code', ''),
            resource_name,
            kwargs.get('specification', ''),
            kwargs.get('unit', ''),
            kwargs.get('consumption', 0),
            kwargs.get('loss_rate', 0),
            kwargs.get('unit_price', 0),
            kwargs.get('sort_order', 0)
        )
        self.db.execute_update(sql, params)

        result = self.db.execute_query("SELECT LAST_INSERT_ID() as id")
        return result[0]['id'] if result else 0

    def get_bidding_items(self, bidding_id: int, version_code: str = 'V1.0') -> List[Dict]:
        """获取投标的所有明细项"""
        sql = """
        SELECT * FROM new_bidding_details
        WHERE bidding_id = %s AND version_code = %s AND is_active = TRUE
        ORDER BY path, sort_order
        """
        return self.db.execute_query(sql, (bidding_id, version_code)) or []

    def get_resource_items(self, detail_id: int) -> List[Dict]:
        """获取明细项的工料机"""
        sql = """
        SELECT * FROM new_detail_resources
        WHERE detail_id = %s
        ORDER BY sort_order
        """
        return self.db.execute_query(sql, (detail_id,)) or []

    def update_item_prices(self, item_id: int, **prices):
        """更新明细项价格"""
        allowed_fields = ['labor_price', 'main_material_price', 'aux_material_price',
                         'machinery_price', 'other_price', 'comprehensive_price']

        updates = []
        params = []
        for field, value in prices.items():
            if field in allowed_fields:
                updates.append(f"{field} = %s")
                params.append(value)

        if updates:
            sql = f"UPDATE new_bidding_details SET {', '.join(updates)} WHERE id = %s"
            params.append(item_id)
            self.db.execute_update(sql, params)

    def apply_rates_to_bidding(self, bidding_id: int, profit_rate: float,
                               management_rate: float, tax_rate: float,
                               version_code: str = 'V1.0'):
        """应用费率到投标的所有清单项"""
        # 更新所有清单项的费率和计算利润管理税金
        sql = """
        UPDATE new_bidding_details
        SET
            profit_rate = %s,
            management_rate = %s,
            tax_rate = %s,
            profit_amount = direct_cost * (%s / 100),
            management_amount = (direct_cost + direct_cost * (%s / 100)) * (%s / 100),
            tax_amount = (direct_cost + direct_cost * (%s / 100) + (direct_cost + direct_cost * (%s / 100)) * (%s / 100)) * (%s / 100),
            comprehensive_price = direct_cost
                + direct_cost * (%s / 100)
                + (direct_cost + direct_cost * (%s / 100)) * (%s / 100)
                + (direct_cost + direct_cost * (%s / 100) + (direct_cost + direct_cost * (%s / 100)) * (%s / 100)) * (%s / 100)
        WHERE bidding_id = %s AND version_code = %s AND item_type = 'bill_item'
        """
        params = (
            profit_rate, management_rate, tax_rate,
            profit_rate, profit_rate, management_rate,
            profit_rate, profit_rate, management_rate, tax_rate,
            profit_rate, profit_rate, management_rate,
            profit_rate, profit_rate, management_rate, tax_rate,
            bidding_id, version_code
        )
        self.db.execute_update(sql, params)

        # 递归汇总父节点
        self._recalculate_parents(bidding_id, version_code)

    def _recalculate_parents(self, bidding_id: int, version_code: str):
        """重新计算所有父节点的汇总值
        
        注意：labor_amount, main_material_amount 等是 Generated Column，
        由 quantity * price 自动计算，不能手动更新。
        父节点的汇总应该通过存储过程或触发器维护。
        """
        # 对于父节点（非定额项目），我们需要更新其价格和金额
        # 父节点的价格应该是子节点的加权平均或总和
        # 这里我们只更新可以更新的列：profit_amount, management_amount, tax_amount, comprehensive_price
        
        for level in range(5, 0, -1):  # 从第5层到第1层
            # 首先获取该层级的所有父节点
            sql_get_parents = """
            SELECT id FROM new_bidding_details
            WHERE bidding_id = %s AND version_code = %s
            AND level = %s AND item_type IN ('unit_project', 'single_project', 'division', 'bill_item')
            """
            parents = self.db.execute_query(sql_get_parents, (bidding_id, version_code, level))
            
            if not parents:
                continue
            
            for parent in parents:
                parent_id = parent['id']
                
                # 获取子节点的汇总值（这些值由 Generated Column 自动计算）
                sql_get_sums = """
                SELECT 
                    IFNULL(SUM(labor_amount), 0) as sum_labor,
                    IFNULL(SUM(main_material_amount), 0) as sum_material,
                    IFNULL(SUM(aux_material_amount), 0) as sum_aux,
                    IFNULL(SUM(machinery_amount), 0) as sum_machine,
                    IFNULL(SUM(other_amount), 0) as sum_other,
                    IFNULL(SUM(direct_cost), 0) as sum_direct,
                    IFNULL(SUM(profit_amount), 0) as sum_profit,
                    IFNULL(SUM(management_amount), 0) as sum_management,
                    IFNULL(SUM(tax_amount), 0) as sum_tax,
                    IFNULL(SUM(comprehensive_price), 0) as sum_comprehensive,
                    IFNULL(SUM(quantity), 0) as sum_quantity
                FROM new_bidding_details
                WHERE parent_id = %s AND is_active = TRUE
                """
                sums = self.db.execute_query(sql_get_sums, (parent_id,))
                
                if not sums:
                    continue
                
                sums = sums[0]
                
                # 更新父节点的价格和金额
                # 注意：我们更新的是 labor_price, main_material_price 等，
                # 这样 labor_amount 等 Generated Column 会自动计算
                sql_update = """
                UPDATE new_bidding_details
                SET 
                    labor_price = CASE WHEN %s > 0 THEN %s / %s ELSE 0 END,
                    main_material_price = CASE WHEN %s > 0 THEN %s / %s ELSE 0 END,
                    aux_material_price = CASE WHEN %s > 0 THEN %s / %s ELSE 0 END,
                    machinery_price = CASE WHEN %s > 0 THEN %s / %s ELSE 0 END,
                    other_price = CASE WHEN %s > 0 THEN %s / %s ELSE 0 END,
                    quantity = %s,
                    profit_amount = %s,
                    management_amount = %s,
                    tax_amount = %s,
                    comprehensive_price = %s
                WHERE id = %s
                """
                self.db.execute_update(sql_update, (
                    sums['sum_quantity'], sums['sum_labor'], sums['sum_quantity'],
                    sums['sum_quantity'], sums['sum_material'], sums['sum_quantity'],
                    sums['sum_quantity'], sums['sum_aux'], sums['sum_quantity'],
                    sums['sum_quantity'], sums['sum_machine'], sums['sum_quantity'],
                    sums['sum_quantity'], sums['sum_other'], sums['sum_quantity'],
                    sums['sum_quantity'],
                    sums['sum_profit'],
                    sums['sum_management'],
                    sums['sum_tax'],
                    sums['sum_comprehensive'],
                    parent_id
                ))

    def get_bidding_totals(self, bidding_id: int, version_code: str = 'V1.0') -> Dict:
        """获取投标汇总数据"""
        sql = """
        SELECT
            SUM(labor_amount) as total_labor,
            SUM(main_material_amount) as total_main_material,
            SUM(aux_material_amount) as total_aux_material,
            SUM(machinery_amount) as total_machinery,
            SUM(other_amount) as total_other,
            SUM(direct_cost) as total_direct_cost,
            SUM(profit_amount) as total_profit,
            SUM(management_amount) as total_management,
            SUM(tax_amount) as total_tax,
            SUM(comprehensive_price) as total_comprehensive
        FROM new_bidding_details
        WHERE bidding_id = %s AND version_code = %s AND is_active = TRUE
        AND parent_id IS NULL
        """
        result = self.db.execute_query(sql, (bidding_id, version_code))
        return result[0] if result else {}

    def delete_item(self, item_id: int):
        """删除明细项（级联删除子项和工料机）"""
        self.db.execute_update(
            "DELETE FROM new_bidding_details WHERE id = %s",
            (item_id,)
        )

    def delete_bidding_details(self, bidding_id: int, version_code: str = 'V1.0'):
        """删除投标的所有明细项（指定版本）"""
        self.db.execute_update(
            "DELETE FROM new_bidding_details WHERE bidding_id = %s AND version_code = %s",
            (bidding_id, version_code)
        )

    # ==================== 版本管理 ====================

    def get_versions(self, bidding_id: int) -> List[Dict]:
        """获取投标的所有版本"""
        sql = """
        SELECT DISTINCT
            version_code as version,
            version_code as version_code,
            '' as version_name,
            MAX(created_at) as created_at,
            TRUE as is_active
        FROM new_bidding_details
        WHERE bidding_id = %s
        GROUP BY version_code
        ORDER BY created_at DESC
        """
        return self.db.execute_query(sql, (bidding_id,)) or []

    def create_version(self, bidding_id: int, version_code: str,
                       version_name: str = "", remark: str = "") -> bool:
        """创建新版本（复制当前版本数据）"""
        try:
            # 获取当前版本的所有数据
            current_items = self.get_bidding_items(bidding_id, self.get_current_version(bidding_id))

            if not current_items:
                return True  # 没有数据也算成功

            # 创建ID映射（旧ID -> 新ID）
            id_mapping = {}

            # 首先创建所有节点（不设置parent_id）
            for item in current_items:
                new_id = self.create_detail_item(
                    bidding_id=bidding_id,
                    item_type=item['item_type'],
                    name=item['name'],
                    parent_id=None,  # 暂时不设置父节点
                    sequence=item.get('sequence', ''),
                    code=item.get('code', ''),
                    specification=item.get('specification', ''),
                    description=item.get('description', ''),
                    unit=item.get('unit', ''),
                    quantity=item.get('quantity', 0),
                    labor_price=item.get('labor_price', 0),
                    main_material_price=item.get('main_material_price', 0),
                    aux_material_price=item.get('aux_material_price', 0),
                    machinery_price=item.get('machinery_price', 0),
                    other_price=item.get('other_price', 0),
                    comprehensive_price=item.get('comprehensive_price', 0),
                    profit_rate=item.get('profit_rate'),
                    management_rate=item.get('management_rate'),
                    tax_rate=item.get('tax_rate'),
                    sort_order=item.get('sort_order', 0),
                    version_code=version_code
                )
                id_mapping[item['id']] = new_id

            # 更新父节点关系
            for item in current_items:
                if item['parent_id'] and item['parent_id'] in id_mapping:
                    self.db.execute_update(
                        "UPDATE new_bidding_details SET parent_id = %s WHERE id = %s",
                        (id_mapping[item['parent_id']], id_mapping[item['id']])
                    )

            return True
        except Exception as e:
            print(f"创建版本失败: {e}")
            return False

    def copy_version(self, bidding_id: int, from_version: str, to_version: str) -> bool:
        """复制版本数据"""
        return self.create_version(bidding_id, to_version)

    def delete_version(self, bidding_id: int, version_code: str) -> bool:
        """删除版本"""
        try:
            self.db.execute_update(
                "DELETE FROM new_bidding_details WHERE bidding_id = %s AND version_code = %s",
                (bidding_id, version_code)
            )
            return True
        except Exception as e:
            print(f"删除版本失败: {e}")
            return False

    def get_current_version(self, bidding_id: int) -> str:
        """获取当前版本"""
        versions = self.get_versions(bidding_id)
        if versions:
            return versions[0].get('version_code', 'V1.0')
        return 'V1.0'

    def get_hierarchical_items(self, bidding_id: int, version_code: str = 'V1.0') -> List[Dict]:
        """获取层级结构的明细项（用于汇总表显示）"""
        # 只获取单位工程和单项工程级别的数据用于汇总
        sql = """
        SELECT
            id,
            parent_id,
            item_type,
            sequence,
            code,
            name,
            unit,
            quantity,
            labor_amount,
            main_material_amount,
            aux_material_amount,
            machinery_amount,
            other_amount,
            direct_cost,
            profit_amount,
            management_amount,
            tax_amount,
            comprehensive_price,
            unit_price,
            level,
            path
        FROM new_bidding_details
        WHERE bidding_id = %s AND version_code = %s AND is_active = TRUE
        AND item_type IN ('unit_project', 'single_project', 'division')
        ORDER BY path, sort_order
        """
        return self.db.execute_query(sql, (bidding_id, version_code)) or []
