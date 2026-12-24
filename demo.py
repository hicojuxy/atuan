"""Synthetic fixtures only. Demo mode never reads a user's projects or database."""

from datetime import date, datetime, timedelta

CATALOG = [
    {
        "id": "atlas",
        "name": "云图笔记",
        "aliases": ["云图"],
        "description": "离线笔记与跨设备同步",
    },
    {
        "id": "tide",
        "name": "潮汐看板",
        "aliases": ["潮汐"],
        "description": "团队协作与数据分析",
    },
    {
        "id": "orbit",
        "name": "星环设计系统",
        "aliases": ["星环"],
        "description": "可访问的界面组件库",
    },
]
CHANGES = {
    "atlas": [
        (0, "a71c204", "修复离线编辑时重复创建笔记的问题"),
        (1, "dee640b", "添加笔记导出入口"),
    ],
    "tide": [
        (0, "26d5fca", "支持按团队筛选周报，并保留上次选择"),
        (2, "82f68ad", "调整图表的空状态提示"),
    ],
    "orbit": [(1, "ac729bd", "调整深色主题的按钮对比度")],
}
DOCS = {
    "atlas": "云图笔记支持离线编辑和 Markdown 导出。\n离线笔记会在重新联网后同步。",
    "tide": "潮汐看板提供按团队筛选的周报。\n周报可导出为 CSV 文件。",
    "orbit": "星环设计系统提供深色主题和键盘导航。",
}


def snapshot():
    rows = []
    for project in CATALOG:
        commits = []
        for days, sha, summary in CHANGES[project["id"]]:
            dt = datetime.now() - timedelta(days=days)
            commits.append(
                dict(
                    ts=int(dt.timestamp()),
                    date=dt.date().isoformat(),
                    hash=sha,
                    subject=summary,
                )
            )
        rows.append(
            dict(
                **project,
                url="",
                commits=commits,
                available=True,
                branch="main",
                changed=int(project["id"] == "tide"),
            )
        )
    return rows


def seed(store):
    today = date.today().isoformat()
    with store.connection(True) as con:
        for pid, title in [
            ("atlas", "验证离线笔记的同步结果"),
            ("tide", "复核周报筛选条件"),
            ("orbit", "补全键盘导航示例"),
        ]:
            store.apply(
                con, dict(op="create", kind="task", project=pid, title=title, due=today)
            )
        item_id = store.apply(
            con, dict(op="create", kind="task", project="atlas", title="检查导出入口")
        )
        con.execute("UPDATE items SET done=? WHERE id=?", (store.now(), item_id))
        for pid, title, text in [
            (
                "orbit",
                "组件验收清单",
                "深色主题已调整。下一轮验收需要覆盖键盘和触控操作。",
            ),
            ("tide", "周报筛选规则", "切换团队时保留日期范围，空结果显示清晰的提示。"),
            (
                "atlas",
                "离线同步评审",
                "离线修改需要保留最后编辑时间。\n待办：明天检查断网重试流程\n- [ ] 补充冲突处理说明",
            ),
        ]:
            store.apply(
                con, dict(op="create", kind="note", project=pid, title=title, body=text)
            )
