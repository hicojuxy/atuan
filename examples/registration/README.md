# 两份名单，一共有多少人？

把 [view.html](view.html) 保存到本地，用浏览器打开。勾选 E09，渠道 A 的人数由 4 变成 5，核验通过的总人数仍然是 6。切到「按行查」，可以看到原值和更正理由。

阿团写入待办前要人确认。本例把这个做法用在名单核验上。所有编号、代号、单位和核验回执都是虚构的。没有任何真实参与人、单位、联系方式或外部接口。示例由 Codex 辅助编写和测试，与任何机构的业务系统无关。

## 先按行核验，再按人统计

1. 原始输入在 [incoming.csv](incoming.csv)。每行有导入行号和全场唯一的提交流水号。按完整载荷识别重复导入。相同流水号下若有多种载荷，全部暂缓，等来源方核对后重新发号。
2. [directory.csv](directory.csv) 以稳定的人员编号为主键。去掉字段两端空白后区分大小写，逐项核对代号和单位。P03 与 P04 虽然都叫 Mint，单位也相同，仍是两个人。缺编号时不会按代号补全。
3. 每个通过核验的编号保留 A 和 B 两个标记。每个渠道内部按人去重。只要有一个有效渠道就计入总人数，另一渠道待核的行不会覆盖它。回执带原始字段校验，旧记录发生变化时必须重新确认。
4. 五组回执代表来源方已经独立核实。页面只切换预先计算的 32 份快照，不写入源文件。未核实的行单列，计算出的总数只覆盖已核实人员。

| 状态 | 导入行 | 有效行 | 重复导入 | 待核行 | A | B | 两边都有 | 总人数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 初始 | 16 | 9 | 1 | 6 | 4 | 4 | 2 | 6 |
| 仅确认 V1 | 16 | 10 | 1 | 5 | 5 | 4 | 3 | 6 |
| 全部确认 | 16 | 15 | 1 | 0 | 6 | 8 | 5 | 9 |

## 本地复现

从仓库根目录运行。需要 Python 3.11 或 3.12 和内置的 SQLite，前四条命令只读示例。最后一条重新生成独立页面。

```sh
python examples/registration/report.py
python examples/registration/report.py --confirm V1 --json
python examples/registration/report.py --confirm V1 V2 V3 V4 V5
python -m unittest -v test_registration
python examples/registration/report.py --html
```

[SQL](reconcile.sql) 分别给出行级判定、人员汇总和渠道计数。[测试](../../test_registration.py) 用独立的 Python 集合运算核对所有回执组合，还会检查乱序输入、重复回执、失效回执和双渠道信息冲突。表中同一流水号的额外相同副本归入重复导入，冲突检查只对各自的第一份做判定。

## English

Open the saved HTML file and select **English**. Two fictional intake channels share a reference namespace and a directory of stable participant IDs. One person may have several valid submissions. Each channel gets credit once per person. The combined count is the union of the two sets.

Compare the first confirmation, which changes the overlap, with the second, which adds a new person. Inspect the row view to follow the original values and the decisions that corrected them. Source reissues for a conflicting pair are applied together or rejected together.

This small exercise was built with Codex. It uses synthetic data and a fixed set of source confirmations. The offline page embeds all sample rows. Keep real personal data out of it. Production use would require access control, authenticated evidence, an audit trail and a retention policy.
