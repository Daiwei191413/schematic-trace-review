# 原理图审查与逐脚对照 Skill｜V1.0.0

只读审查 OrCAD Capture 原理图、PDF 图纸及脚网快照。沿跨页信号和供电路径追查驱动端，按位号与物理引脚对照两版连接，区分改线、网络改名、NC 标记和物料属性变化。

**[下载 V1.0.0 完整技能包](./schematic-trace-review_v1.0.0.zip?raw=true)** · [Skill 入口](schematic-trace-review/SKILL.md) · [中文使用说明](schematic-trace-review/references/usage.md) · [电路复核步骤](schematic-trace-review/references/sheet-trace.md)

## 使用方法

解压后保留完整的 schematic-trace-review 目录，放入支持本地 Skill 的助手技能目录。使用 Python 3.10 或以上版本可运行包内模拟示例。原生 DSN 读取环境及操作见中文使用说明。

> 请对照这两版原理图，从负载的使能脚反查到驱动端，列出实际改线、仅改名的网络和物料描述冲突。每项注明页名、位号、脚号及复核依据。

仅有 PDF 时按图面证据审查。实体导通、原生 ERC 和实装性能需另行验证。
