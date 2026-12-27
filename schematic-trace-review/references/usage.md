# 使用说明 · V1.0.0

解压后保留整个 schematic-trace-review 文件夹。可交给支持 SKILL.md 的助手加载，也可将该文件夹放入个人技能目录后重新加载会话。使用 Codex 且已设置 CODEX_HOME 时，目录结构为 $CODEX_HOME/skills/schematic-trace-review/SKILL.md。遇同名安装先保留已有版本。无需另装其他技能。

调用示例：请用 $schematic-trace-review 只读审查当前图，基线为上一版，两个接口分别单独接入。请从使能输入倒追到驱动脚，分开报告改线、属性冲突和待测项。

## 先跑模拟例子

在解压后的技能根目录打开终端。使用 Python 3.10 或更新版本。Windows 也可将 python 换为 py -3。以下输出目录都要尚未存在，可替换为自己的任务路径。

```text
python -B scripts/schematic_trace.py --demo --out ../demo-review
python -B scripts/test_sheet_trace.py
```

演示仅用标准库。先读 review.md。A 图的 U21.7 和 R37.1 在 ENABLE 上，U42.2 和 C55.1 在 GATE 上。B 图把两组并到 ENABLE，四个物理脚的同组成员改变。C55 的标称保持 1 nF，描述由 100 nF 改为 1000 pF。三页都要在，框图页没有器件。测试覆盖漏页、重名、换扁平编号、改名、合网、单位、NC 和成员缺证。

## 真实资料

- DSN 需要 Windows、本机合法安装的 OrCAD Capture 16.6 及匹配的 Tcl 8.4、DBO。下面为 PowerShell，用已有 CDSROOT 或将其换为实际安装根目录。用本机已有的纯英文短路径作为临时目录。工具先核对副本和文件内部页目录，读取在独立进程完成。非 ASCII 页名自动使用中文兼容模式，依赖系统 .NET Framework 4.x 的 32 位 C# 编译器，在临时目录编译随附源码。只设读取线程区域，不改系统区域。其他文字环境若不能逐名匹配则停止。可加 --zh-cn 强制兼容模式。
- 只需要单版时去掉 --before 及基线参数。--pages 和 --pins 用于提供独立证据中的总页数与物理脚数，缺省可省略。双版默认沿用同一预期，基线不同时加 --before-pages 和 --before-pins。数字仅为演示。参数不代替逐页核对。
- 快照只接受本工具生成的 current/snapshot.json 或 before/snapshot.json。可在没有 Capture 的机器上复核。快照中的来源散列是导出时记录，复用时需另与原件核对。
- PDF 需可选的 PyMuPDF（在独立 Python 环境中安装 pymupdf）。输出预览、文字坐标和稀疏页提示。扫描件需目视复核，未做 OCR。不得据此推定物理连通。对两份 PDF 分别运行后按页人工核查。

```powershell
python -B scripts/schematic_trace.py "B.dsn" --before "A.dsn" --cadence "$env:CDSROOT" --temp "$env:TEMP" --pages 3 --pins 60 --out ../dsn-review
python -B scripts/schematic_trace.py ../demo-review/current/snapshot.json --before ../demo-review/before/snapshot.json --out ../recheck
python -B scripts/schematic_trace.py "drawing.pdf" --out ../pdf-review
```

## 查看证据

|文件|如何使用|
|---|---|
|review.md、summary.json|读摘要、页名、计数、缺证和散列。基线在 before，当前版在 current。|
|pages.csv、parts.csv、notes.csv|核对零器件页、器件属性和一般图注。图签、隐藏属性、特殊图元及装配变体要再回原图核实。|
|pins.csv、nets.csv、ports.csv|按位号.脚号查本地网、扁平组、同网成员、NC 与端口坐标。扁平编号只在当前快照有效。|
|two_terminal.csv|对照每个单图元双脚器件两侧的邻接脚，辨别串联、并联、隔直和装配选择。|
|findings.csv|查可疑标称、型号描述、共用编码、NC、孤立端口等。条目是复核线索。|
|pin_compare.csv、parts_compare.csv|membership 表示成员改变，renamed 表示成员相同且扁平名改变。local、nc、page 分列。仅输出有变化的行。|
|ports_compare.csv、notes_compare.csv、pages_compare.csv|A 或 B 独有的整行记录。坐标移动也会出现，需分辨移动和语义修改。|

脚本支持单根、扁平、有编号物理脚的设计。多图元可按唯一脚号对齐，属性按同位号字段多重集比较。复杂层次、总线入口、共享脚重复和大规模重编号需先做专门映射。输出中有未解析脚时禁止完整比较，分开导出两版核查。退出码 0 表示取证完成，2 表示参数错误、运行失败或证据不完整。两者都不表示通过 ERC。CSV 按 UTF-8 保存，对公式起始符做文本保护，表格软件按文本导入。原始值见 JSON。所有工程输出均可能含敏感信息，分享时只发干净的技能包。
