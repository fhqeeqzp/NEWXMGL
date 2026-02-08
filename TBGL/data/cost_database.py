"""
工程造价数据库操作类
全新的数据库结构，支持工程造价特有的层级关系
数据库负责所有计算，UI仅负责显示
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from .cost_models import BiddingVersion, CostItem, ResourceItem


class CostDatabase:
    """工程造价数据库操作类"""

    def __init__(self, db_manager=None):
        self.db = db_manager

    def init_tables(self) -> bool:
        """初始化所有造价表结构"""
        if not self.db:
            print("错误: 数据库管理器未初始化")
            return False

        try:
            print("开始初始化造价表...")
            
            # 1. 创建投标版本表
            print("创建 bidding_versions 表...")
            self._create_version_table()

            # 2. 创建造价项目表
            print("创建 cost_items 表...")
            self._create_cost_item_table()

            # 3. 创建资源明细表
            print("创建 resource_items 表...")
            self._create_resource_item_table()

            # 4. 创建存储过程和触发器（可选，如果失败不影响基本功能）
            print("创建存储过程和触发器...")
            try:
                self._create_procedures_and_triggers()
            except Exception as e:
                print(f"警告: 存储过程和触发器创建失败: {e}")
                print("将继续使用基本功能")

            print("✓ 所有造价表初始化完成")
            return True

        except Exception as e:
            print(f"初始化造价表失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _create_version_table(self):
        """创建投标版本表"""
        sql = """
        CREATE TABLE IF NOT EXISTS bidding_versions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            bidding_id INT NOT NULL COMMENT '投标ID',
            version_code VARCHAR(20) DEFAULT 'V1.0' COMMENT '版本号',
            version_name VARCHAR(100) COMMENT '版本名称',

            -- 全局费率设置
            profit_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '利润费率%',
            management_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '管理费费率%',
            tax_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '税金费率%',

            -- 综合单价模式
            price_mode ENUM('standard', 'full_cost') DEFAULT 'full_cost'
                COMMENT '单价模式：standard标准单价(不含费)，full_cost全费用单价(含费)',

            is_active BOOLEAN DEFAULT TRUE COMMENT '是否当前生效版本',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

            FOREIGN KEY (bidding_id) REFERENCES biddings(id) ON DELETE CASCADE,
            INDEX idx_bidding_active (bidding_id, is_active)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='投标版本表'
        """
        self.db.execute_update(sql)
        print("✓ 创建表: bidding_versions")

    def _create_cost_item_table(self):
        """创建造价项目表"""
        sql = """
        CREATE TABLE IF NOT EXISTS cost_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            version_id INT NOT NULL COMMENT '版本ID',
            parent_id INT DEFAULT NULL COMMENT '父节点ID',

            -- 节点类型
            item_type ENUM('root', 'unit_project', 'single_project', 'division', 'bill_item', 'quota_item')
                NOT NULL COMMENT '节点类型',

            -- 基础信息
            sequence VARCHAR(50) COMMENT '序号',
            code VARCHAR(100) COMMENT '项目编码',
            name VARCHAR(500) NOT NULL COMMENT '项目名称',
            specification VARCHAR(500) COMMENT '规格型号',
            description TEXT COMMENT '项目特征描述',
            unit VARCHAR(50) COMMENT '计量单位',

            -- 工程量
            quantity DECIMAL(15, 4) DEFAULT 0 COMMENT '工程量',

            -- 综合单价（计算列）
            unit_price DECIMAL(15, 2) AS (
                CASE
                    WHEN quantity > 0 THEN comprehensive_price / quantity
                    ELSE 0
                END
            ) STORED COMMENT '综合单价',

            -- 各项单价
            labor_price DECIMAL(15, 2) DEFAULT 0 COMMENT '人工单价',
            main_material_price DECIMAL(15, 2) DEFAULT 0 COMMENT '主材单价',
            aux_material_price DECIMAL(15, 2) DEFAULT 0 COMMENT '辅材单价',
            machinery_price DECIMAL(15, 2) DEFAULT 0 COMMENT '机械单价',
            other_price DECIMAL(15, 2) DEFAULT 0 COMMENT '其他单价',

            -- 各项合价
            labor_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '人工合价',
            main_material_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '主材合价',
            aux_material_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '辅材合价',
            machinery_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '机械合价',
            other_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '其他合价',

            -- 直接费（计算列）
            direct_cost DECIMAL(15, 2) AS (
                labor_amount + main_material_amount + aux_material_amount +
                machinery_amount + other_amount
            ) STORED COMMENT '直接费合计',

            -- 利润、管理费、税金
            profit_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '利润合价',
            management_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '管理费合价',
            tax_amount DECIMAL(15, 2) DEFAULT 0 COMMENT '税金合价',

            -- 综合合价
            comprehensive_price DECIMAL(15, 2) DEFAULT 0 COMMENT '综合合价',

            -- 排序和层级
            sort_order INT DEFAULT 0 COMMENT '排序顺序',
            level INT DEFAULT 1 COMMENT '层级深度',

            -- 树形结构辅助
            path VARCHAR(500) COMMENT '节点路径',
            is_leaf BOOLEAN AS (
                item_type IN ('bill_item', 'quota_item')
            ) STORED COMMENT '是否为叶子节点',

            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

            FOREIGN KEY (version_id) REFERENCES bidding_versions(id) ON DELETE CASCADE,
            FOREIGN KEY (parent_id) REFERENCES cost_items(id) ON DELETE CASCADE,

            INDEX idx_version_parent (version_id, parent_id),
            INDEX idx_version_type (version_id, item_type),
            INDEX idx_path (path),
            INDEX idx_leaf (version_id, is_leaf)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='造价项目表'
        """
        self.db.execute_update(sql)
        print("✓ 创建表: cost_items")

    def _create_resource_item_table(self):
        """创建资源明细表"""
        sql = """
        CREATE TABLE IF NOT EXISTS resource_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            cost_item_id INT NOT NULL COMMENT '关联的造价项目ID',

            -- 资源类型
            resource_type ENUM('labor', 'main_material', 'aux_material', 'machinery', 'other')
                NOT NULL COMMENT '资源类型',

            -- 资源信息
            resource_code VARCHAR(100) COMMENT '资源编码',
            resource_name VARCHAR(200) COMMENT '资源名称',
            specification VARCHAR(200) COMMENT '规格型号',
            unit VARCHAR(50) COMMENT '单位',

            -- 数量和价格
            consumption DECIMAL(15, 6) DEFAULT 0 COMMENT '消耗量',
            loss_rate DECIMAL(5, 4) DEFAULT 0 COMMENT '损耗率',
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

            FOREIGN KEY (cost_item_id) REFERENCES cost_items(id) ON DELETE CASCADE,
            INDEX idx_cost_item (cost_item_id, resource_type)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资源明细表'
        """
        self.db.execute_update(sql)
        print("✓ 创建表: resource_items")

    def _create_procedures_and_triggers(self):
        """创建存储过程和触发器"""
        # 删除已存在的触发器和存储过程
        self._drop_existing_procedures()

        # 创建存储过程
        self._create_calc_quota_procedure()
        self._create_calc_bill_procedure()
        self._create_calc_parent_procedure()

        # 创建触发器
        self._create_resource_triggers()
        self._create_cost_item_triggers()

        print("✓ 创建存储过程和触发器")

    def _drop_existing_procedures(self):
        """删除已存在的存储过程和触发器"""
        procedures = [
            'calc_quota_item', 'calc_bill_item', 'calc_parent_recursive',
            'calc_version_totals', 'refresh_item_path'
        ]
        for proc in procedures:
            try:
                self.db.execute_update(f"DROP PROCEDURE IF EXISTS {proc}")
            except:
                pass

        triggers = [
            'trg_resource_insert', 'trg_resource_update', 'trg_resource_delete',
            'trg_cost_item_insert', 'trg_cost_item_update'
        ]
        for trig in triggers:
            try:
                self.db.execute_update(f"DROP TRIGGER IF EXISTS {trig}")
            except:
                pass

    def _create_calc_quota_procedure(self):
        """创建计算定额项目的存储过程"""
        sql = """
        CREATE PROCEDURE calc_quota_item(IN p_item_id INT)
        BEGIN
            DECLARE v_quantity DECIMAL(15, 4);

            -- 获取工程量
            SELECT quantity INTO v_quantity FROM cost_items WHERE id = p_item_id;

            IF v_quantity > 0 THEN
                -- 从资源明细汇总各项价格
                UPDATE cost_items ci
                SET
                    labor_price = IFNULL((SELECT SUM(amount) FROM resource_items
                                          WHERE cost_item_id = p_item_id AND resource_type='labor'), 0) / v_quantity,
                    main_material_price = IFNULL((SELECT SUM(amount) FROM resource_items
                                                  WHERE cost_item_id = p_item_id AND resource_type='main_material'), 0) / v_quantity,
                    aux_material_price = IFNULL((SELECT SUM(amount) FROM resource_items
                                                 WHERE cost_item_id = p_item_id AND resource_type='aux_material'), 0) / v_quantity,
                    machinery_price = IFNULL((SELECT SUM(amount) FROM resource_items
                                              WHERE cost_item_id = p_item_id AND resource_type='machinery'), 0) / v_quantity,
                    other_price = IFNULL((SELECT SUM(amount) FROM resource_items
                                          WHERE cost_item_id = p_item_id AND resource_type='other'), 0) / v_quantity,

                    -- 各项合价
                    labor_amount = IFNULL((SELECT SUM(amount) FROM resource_items
                                           WHERE cost_item_id = p_item_id AND resource_type='labor'), 0),
                    main_material_amount = IFNULL((SELECT SUM(amount) FROM resource_items
                                                   WHERE cost_item_id = p_item_id AND resource_type='main_material'), 0),
                    aux_material_amount = IFNULL((SELECT SUM(amount) FROM resource_items
                                                  WHERE cost_item_id = p_item_id AND resource_type='aux_material'), 0),
                    machinery_amount = IFNULL((SELECT SUM(amount) FROM resource_items
                                               WHERE cost_item_id = p_item_id AND resource_type='machinery'), 0),
                    other_amount = IFNULL((SELECT SUM(amount) FROM resource_items
                                           WHERE cost_item_id = p_item_id AND resource_type='other'), 0),

                    -- 定额项目的综合合价 = 直接费（不含利润管理税金）
                    comprehensive_price = IFNULL((SELECT SUM(amount) FROM resource_items
                                                  WHERE cost_item_id = p_item_id), 0)
                WHERE ci.id = p_item_id;
            END IF;

            -- 触发父节点（清单项）计算
            UPDATE cost_items SET updated_at = NOW() WHERE id = p_item_id;
        END
        """
        self.db.execute_update(sql)

    def _create_calc_bill_procedure(self):
        """创建计算清单项的存储过程"""
        sql = """
        CREATE PROCEDURE calc_bill_item(IN p_item_id INT)
        BEGIN
            DECLARE v_profit_rate DECIMAL(5, 2);
            DECLARE v_management_rate DECIMAL(5, 2);
            DECLARE v_tax_rate DECIMAL(5, 2);
            DECLARE v_price_mode ENUM('standard', 'full_cost');
            DECLARE v_version_id INT;
            DECLARE v_quantity DECIMAL(15, 4);

            -- 获取版本ID和工程量
            SELECT version_id, quantity INTO v_version_id, v_quantity
            FROM cost_items WHERE id = p_item_id;

            -- 获取全局费率
            SELECT profit_rate, management_rate, tax_rate, price_mode
            INTO v_profit_rate, v_management_rate, v_tax_rate, v_price_mode
            FROM bidding_versions WHERE id = v_version_id;

            IF v_quantity > 0 THEN
                -- 从子定额项目汇总
                UPDATE cost_items ci
                SET
                    labor_amount = IFNULL((SELECT SUM(labor_amount) FROM cost_items
                                           WHERE parent_id = p_item_id), 0),
                    main_material_amount = IFNULL((SELECT SUM(main_material_amount) FROM cost_items
                                                   WHERE parent_id = p_item_id), 0),
                    aux_material_amount = IFNULL((SELECT SUM(aux_material_amount) FROM cost_items
                                                  WHERE parent_id = p_item_id), 0),
                    machinery_amount = IFNULL((SELECT SUM(machinery_amount) FROM cost_items
                                               WHERE parent_id = p_item_id), 0),
                    other_amount = IFNULL((SELECT SUM(other_amount) FROM cost_items
                                           WHERE parent_id = p_item_id), 0)
                WHERE ci.id = p_item_id;

                -- 计算各项单价
                UPDATE cost_items
                SET
                    labor_price = labor_amount / v_quantity,
                    main_material_price = main_material_amount / v_quantity,
                    aux_material_price = aux_material_amount / v_quantity,
                    machinery_price = machinery_amount / v_quantity,
                    other_price = other_amount / v_quantity
                WHERE id = p_item_id;

                -- 计算利润、管理费、税金
                UPDATE cost_items
                SET
                    profit_amount = (labor_amount + main_material_amount + aux_material_amount +
                                    machinery_amount + other_amount) * (v_profit_rate / 100),
                    management_amount = (labor_amount + main_material_amount + aux_material_amount +
                                        machinery_amount + other_amount + profit_amount) * (v_management_rate / 100),
                    tax_amount = (labor_amount + main_material_amount + aux_material_amount +
                                 machinery_amount + other_amount + profit_amount + management_amount) * (v_tax_rate / 100)
                WHERE id = p_item_id;

                -- 计算综合合价（根据模式）
                IF v_price_mode = 'full_cost' THEN
                    UPDATE cost_items
                    SET comprehensive_price = labor_amount + main_material_amount + aux_material_amount +
                                             machinery_amount + other_amount + profit_amount +
                                             management_amount + tax_amount
                    WHERE id = p_item_id;
                ELSE
                    UPDATE cost_items
                    SET comprehensive_price = labor_amount + main_material_amount + aux_material_amount +
                                             machinery_amount + other_amount
                    WHERE id = p_item_id;
                END IF;
            END IF;

            -- 触发父节点汇总
            UPDATE cost_items SET updated_at = NOW() WHERE id = p_item_id;
        END
        """
        self.db.execute_update(sql)

    def _create_calc_parent_procedure(self):
        """创建递归汇总父节点的存储过程"""
        sql = """
        CREATE PROCEDURE calc_parent_recursive(IN p_parent_id INT)
        BEGIN
            DECLARE v_grandparent_id INT;

            -- 当前节点汇总（从子节点）
            UPDATE cost_items parent
            SET
                labor_amount = IFNULL((SELECT SUM(labor_amount) FROM cost_items
                                       WHERE parent_id = p_parent_id), 0),
                main_material_amount = IFNULL((SELECT SUM(main_material_amount) FROM cost_items
                                               WHERE parent_id = p_parent_id), 0),
                aux_material_amount = IFNULL((SELECT SUM(aux_material_amount) FROM cost_items
                                              WHERE parent_id = p_parent_id), 0),
                machinery_amount = IFNULL((SELECT SUM(machinery_amount) FROM cost_items
                                           WHERE parent_id = p_parent_id), 0),
                other_amount = IFNULL((SELECT SUM(other_amount) FROM cost_items
                                       WHERE parent_id = p_parent_id), 0),
                profit_amount = IFNULL((SELECT SUM(profit_amount) FROM cost_items
                                        WHERE parent_id = p_parent_id), 0),
                management_amount = IFNULL((SELECT SUM(management_amount) FROM cost_items
                                           WHERE parent_id = p_parent_id), 0),
                tax_amount = IFNULL((SELECT SUM(tax_amount) FROM cost_items
                                     WHERE parent_id = p_parent_id), 0),
                comprehensive_price = IFNULL((SELECT SUM(comprehensive_price) FROM cost_items
                                              WHERE parent_id = p_parent_id), 0)
            WHERE parent.id = p_parent_id;

            -- 获取祖父节点ID
            SELECT parent_id INTO v_grandparent_id
            FROM cost_items WHERE id = p_parent_id;

            -- 递归向上
            IF v_grandparent_id IS NOT NULL THEN
                CALL calc_parent_recursive(v_grandparent_id);
            END IF;
        END
        """
        self.db.execute_update(sql)

    def _create_resource_triggers(self):
        """创建资源明细表的触发器"""
        # INSERT 触发器
        sql_insert = """
        CREATE TRIGGER trg_resource_insert
        AFTER INSERT ON resource_items
        FOR EACH ROW
        BEGIN
            DECLARE v_item_type ENUM('root', 'unit_project', 'single_project', 'division', 'bill_item', 'quota_item');

            SELECT item_type INTO v_item_type FROM cost_items WHERE id = NEW.cost_item_id;

            IF v_item_type = 'quota_item' THEN
                CALL calc_quota_item(NEW.cost_item_id);
            END IF;
        END
        """
        self.db.execute_update(sql_insert)

        # UPDATE 触发器
        sql_update = """
        CREATE TRIGGER trg_resource_update
        AFTER UPDATE ON resource_items
        FOR EACH ROW
        BEGIN
            DECLARE v_item_type ENUM('root', 'unit_project', 'single_project', 'division', 'bill_item', 'quota_item');

            SELECT item_type INTO v_item_type FROM cost_items WHERE id = NEW.cost_item_id;

            IF v_item_type = 'quota_item' THEN
                CALL calc_quota_item(NEW.cost_item_id);
            END IF;
        END
        """
        self.db.execute_update(sql_update)

        # DELETE 触发器
        sql_delete = """
        CREATE TRIGGER trg_resource_delete
        AFTER DELETE ON resource_items
        FOR EACH ROW
        BEGIN
            DECLARE v_item_type ENUM('root', 'unit_project', 'single_project', 'division', 'bill_item', 'quota_item');

            SELECT item_type INTO v_item_type FROM cost_items WHERE id = OLD.cost_item_id;

            IF v_item_type = 'quota_item' THEN
                CALL calc_quota_item(OLD.cost_item_id);
            END IF;
        END
        """
        self.db.execute_update(sql_delete)

    def _create_cost_item_triggers(self):
        """创建造价项目表的触发器"""
        # INSERT 触发器 - 设置路径
        sql_insert = """
        CREATE TRIGGER trg_cost_item_insert
        BEFORE INSERT ON cost_items
        FOR EACH ROW
        BEGIN
            DECLARE v_parent_path VARCHAR(500);

            -- 设置层级
            IF NEW.parent_id IS NULL THEN
                SET NEW.level = 1;
                SET NEW.path = CONCAT('/', NEW.id, '/');
            ELSE
                SELECT level, path INTO NEW.level, v_parent_path
                FROM cost_items WHERE id = NEW.parent_id;
                SET NEW.level = NEW.level + 1;
                SET NEW.path = CONCAT(v_parent_path, NEW.id, '/');
            END IF;
        END
        """
        self.db.execute_update(sql_insert)

        # UPDATE 触发器 - 级联计算
        sql_update = """
        CREATE TRIGGER trg_cost_item_update
        AFTER UPDATE ON cost_items
        FOR EACH ROW
        BEGIN
            -- 如果是定额项目，触发父清单项计算
            IF OLD.item_type = 'quota_item' AND NEW.parent_id IS NOT NULL THEN
                CALL calc_bill_item(NEW.parent_id);
            END IF;

            -- 如果是清单项，触发父节点汇总
            IF OLD.item_type = 'bill_item' AND NEW.parent_id IS NOT NULL THEN
                CALL calc_parent_recursive(NEW.parent_id);
            END IF;

            -- 如果是父节点变更，重新计算路径
            IF OLD.parent_id != NEW.parent_id THEN
                UPDATE cost_items
                SET level = NEW.level + 1,
                    path = CONCAT(NEW.path, id, '/')
                WHERE parent_id = NEW.id;
            END IF;
        END
        """
        self.db.execute_update(sql_update)

    # ==================== CRUD 操作 ====================

    def create_version(self, bidding_id: int, version_code: str = "V1.0",
                       version_name: str = "初始版本", **kwargs) -> int:
        """创建新版本"""
        sql = """
        INSERT INTO bidding_versions
        (bidding_id, version_code, version_name, profit_rate, management_rate, tax_rate, price_mode)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            bidding_id, version_code, version_name,
            kwargs.get('profit_rate', 0),
            kwargs.get('management_rate', 0),
            kwargs.get('tax_rate', 0),
            kwargs.get('price_mode', 'full_cost')
        )
        self.db.execute_update(sql, params)

        result = self.db.execute_query("SELECT LAST_INSERT_ID() as id")
        return result[0]['id'] if result else 0

    def create_cost_item(self, version_id: int, item_type: str, name: str,
                         parent_id: int = None, **kwargs) -> int:
        """创建造价项目"""
        sql = """
        INSERT INTO cost_items
        (version_id, parent_id, item_type, sequence, code, name, specification,
         description, unit, quantity, sort_order)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            version_id, parent_id, item_type,
            kwargs.get('sequence', ''),
            kwargs.get('code', ''),
            name,
            kwargs.get('specification', ''),
            kwargs.get('description', ''),
            kwargs.get('unit', ''),
            kwargs.get('quantity', 0),
            kwargs.get('sort_order', 0)
        )
        self.db.execute_update(sql, params)

        result = self.db.execute_query("SELECT LAST_INSERT_ID() as id")
        return result[0]['id'] if result else 0

    def create_resource_item(self, cost_item_id: int, resource_type: str,
                             resource_name: str, **kwargs) -> int:
        """创建资源明细"""
        sql = """
        INSERT INTO resource_items
        (cost_item_id, resource_type, resource_code, resource_name, specification,
         unit, consumption, loss_rate, unit_price, sort_order)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            cost_item_id, resource_type,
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

    def get_version_items(self, version_id: int) -> List[Dict]:
        """获取版本下的所有项目"""
        sql = """
        SELECT * FROM cost_items
        WHERE version_id = %s
        ORDER BY path, sort_order
        """
        return self.db.execute_query(sql, (version_id,)) or []

    def get_resource_items(self, cost_item_id: int) -> List[Dict]:
        """获取项目的资源明细"""
        sql = """
        SELECT * FROM resource_items
        WHERE cost_item_id = %s
        ORDER BY sort_order
        """
        return self.db.execute_query(sql, (cost_item_id,)) or []

    def update_version_rates(self, version_id: int, profit_rate: float,
                            management_rate: float, tax_rate: float):
        """更新版本费率（会触发所有清单项重新计算）"""
        sql = """
        UPDATE bidding_versions
        SET profit_rate = %s, management_rate = %s, tax_rate = %s
        WHERE id = %s
        """
        self.db.execute_update(sql, (profit_rate, management_rate, tax_rate, version_id))

        # 触发该版本下所有清单项重新计算
        self.db.execute_update("""
            UPDATE cost_items
            SET updated_at = NOW()
            WHERE version_id = %s AND item_type = 'bill_item'
        """, (version_id,))

    def get_version_totals(self, version_id: int) -> Dict:
        """获取版本汇总数据"""
        sql = """
        SELECT
            SUM(labor_amount) as total_labor,
            SUM(main_material_amount) as total_main_material,
            SUM(aux_material_amount) as total_aux_material,
            SUM(machinery_amount) as total_machinery,
            SUM(other_amount) as total_other,
            SUM(profit_amount) as total_profit,
            SUM(management_amount) as total_management,
            SUM(tax_amount) as total_tax,
            SUM(comprehensive_price) as total_comprehensive
        FROM cost_items
        WHERE version_id = %s AND parent_id IS NULL
        """
        result = self.db.execute_query(sql, (version_id,))
        return result[0] if result else {}
