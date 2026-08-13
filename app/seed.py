import os

import click
from flask import current_app
from werkzeug.security import generate_password_hash

from .db import get_db, init_db


ARTICLES = [
    ("article", "first-layer-calibration", "第一层校准：从观察到修正", "一张清晰的第一层，是稳定打印最可靠的起点。", "入门基础", "新手", """## 先看挤出线的形状

第一层不是越扁越好。理想状态下，相邻线条刚好融合，表面连续，但喷嘴没有把材料刮向两侧。

### 三种典型现象

- **线条彼此分离**：喷嘴偏高，逐步降低 Z 偏移。
- **表面粗糙、有刮痕**：喷嘴偏低，逐步抬高 Z 偏移。
- **局部好、局部差**：先检查热床清洁和调平，不要只改 Z 偏移。

每次只改变一个变量，并打印小尺寸测试片验证。"""),
    ("article", "pla-petg-abs-guide", "PLA、PETG 与 ABS 怎么选", "从强度、耐热、气味和打印难度选择日常材料。", "材料指南", "新手", """## 快速选择

| 材料 | 优点 | 注意事项 |
|---|---|---|
| PLA | 易打印、细节好 | 耐热性较低 |
| PETG | 韧性和耐候性均衡 | 容易拉丝，需控制干燥 |
| ABS/ASA | 耐热、适合功能件 | 需要封闭环境和良好通风 |

材料选择应先从使用环境出发，而不是只看标称强度。"""),
    ("article", "support-basics", "支撑不是越多越好", "用悬垂角度、方向和界面层控制支撑质量。", "切片调参", "进阶", """## 优先旋转模型

支撑会增加耗材、时间和表面损伤。添加支撑之前，先尝试改变模型朝向，让关键外观面远离支撑接触面。

## 再调整参数

从悬垂阈值、支撑密度、顶部接触距离和界面层开始，每次只调整一项。"""),
]


UPDATES = [
    ("orca-ai-baseline", "AI 模型生成主路径完成基础联调", "文本与图片输入、模型预览、导入和本地持久化进入可验证阶段。", "已完成基础启动恢复、服务能力探测和模型导入流程；下一阶段聚焦打印闭合性、颜色保真与稳定回归。"),
    ("color-model-pipeline", "彩色模型处理链进入质量验证", "围绕 OBJ 分组、色板约束和闭合修复建立测试基线。", "当前工作重点从单次生成成功转向可重复、可切片、颜色可解释的质量门槛。"),
]


ROADMAP = [
    ("F0 · 工程基线", "稳定启动、服务探测和自动化验证基础", "done", 100, "已完成", "建立可重复的开发与演示基线。", 10),
    ("F1 · AI 模型生成", "统一文本/图片输入、模型预览与导入", "active", 78, "进行中", "核心路径已贯通，正在提升质量与恢复能力。", 20),
    ("F2 · 可打印质量", "闭合修复、颜色保真与一键切片", "active", 46, "进行中", "以真实模型和 G-code 验证作为完成口径。", 30),
    ("F3 · 智能切片", "参数建议、风险检测和可解释优化", "planned", 12, "规划中", "保持确定性切片内核为最终业务真值。", 40),
]


def seed_database(username=None, password=None):
    init_db()
    db = get_db()
    username = username or os.environ.get("ADMIN_USERNAME", "admin")
    password = password or os.environ.get("ADMIN_PASSWORD")
    if password:
        db.execute(
            "INSERT INTO admin_users (id,username,password_hash,role,enabled) VALUES (1,?,?,'owner',1) "
            "ON CONFLICT(id) DO UPDATE SET username=excluded.username, password_hash=excluded.password_hash,role='owner',enabled=1",
            (username, generate_password_hash(password)),
        )
    for kind, slug, title, summary, category, difficulty, body in ARTICLES:
        db.execute(
            "INSERT OR IGNORE INTO content (kind,slug,title,summary,category,difficulty,body,status,visibility,featured,published_at) "
            "VALUES (?,?,?,?,?,?,?,'published','public',1,CURRENT_TIMESTAMP)",
            (kind, slug, title, summary, category, difficulty, body),
        )
    for slug, title, summary, body in UPDATES:
        db.execute(
            "INSERT OR IGNORE INTO content (kind,slug,title,summary,body,status,visibility,published_at) "
            "VALUES ('update',?,?,?,?,'published','public',CURRENT_TIMESTAMP)",
            (slug, title, summary, body),
        )
    if db.execute("SELECT COUNT(*) FROM roadmap").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO roadmap (title,goal,status,progress,period,public_note,sort_order) VALUES (?,?,?,?,?,?,?)",
            ROADMAP,
        )
    db.commit()


@click.command("seed")
@click.option("--username")
@click.option("--password")
def seed_command(username, password):
    seed_database(username, password)
    click.echo("Starter content created.")


def init_app(app):
    app.cli.add_command(seed_command)
