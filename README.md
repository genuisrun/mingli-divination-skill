# 问象 · 命理与占卜

一个可以在 Codex 中直接调用的中文 Skill。用本地程序排盘、起卦或读牌，再从具体的爻位、干支、星体和牌面出发，用白话回答问题。

[下载 .skill 安装包](https://raw.githubusercontent.com/genuisrun/mingli-divination-skill/main/packages/mingli-divination.skill) · [查看技能入口](skills/mingli-divination/SKILL.md) · [参数和算例](skills/mingli-divination/references/inputs.md) · [MIT 许可证](LICENSE)

> 用 `$mingli-divination` 帮我看合作。爻值从下到上是 778988，请对照周易和六爻纳甲。我们给第一版加功能之前，应该先谈清什么？

这一组数只有第四爻动，得到雷泽归妹之地泽临。周易读[归妹九四](https://zh.wikisource.org/wiki/周易/歸妹)，可借“等合适的时机”讨论先后顺序。纳甲排出世在三爻、应在上爻，可以借两个位置分别列出各自的承诺。落到合作上，先商量新增功能要替换哪项原计划、谁负责验收、什么时候决定推迟到第二版。

## 安装与试用

这个仓库中的可安装目录是 [skills/mingli-divination](skills/mingli-divination)。也可以下载上方的 `.skill`，按 ZIP 格式解压。保留整个 `mingli-divination` 目录，放进 `$CODEX_HOME/skills`。如果没设置 `CODEX_HOME`，使用 `~/.codex/skills`。已安装过时先比较版本，避免覆盖自己的修改。

重新打开 Codex 会话，用 `$mingli-divination` 加问题即可。下面三种问法适合试用。

- “用 `$mingli-divination` 对照 2024 年 2 月 7 日 11:20 东八区的八字和紫微，讲讲两个年干支为什么不同。”
- “用 `$mingli-divination` 按报数 8 和 15，看我们合作时可能忽略了什么。只起一次卦。”
- “用 `$mingli-divination` 读家庭分工。我按顺序抽到了节制、星币六逆位，没有记牌位，第一张方向也不确定。”

### 命令行

需要 Python 3.10 或更高版本。克隆仓库后，可先用标准库试卦。已有源码时，直接从仓库根目录进入 `skills/mingli-divination`。

```sh
git clone https://github.com/genuisrun/mingli-divination-skill.git
cd mingli-divination-skill/skills/mingli-divination
python -B scripts/divine.py --list
python -B scripts/divine.py --example hex
python -B scripts/divine.py --example T --format json
```

八字和紫微使用 `lunar-python`，西占使用 `skyfield` 和 `skyfield-data` 随包提供的 DE421 星历。在虚拟环境里安装 [依赖](skills/mingli-divination/requirements.txt) 后即可离线运行全部模式。

```sh
python -m pip install -r requirements.txt
python -B scripts/divine.py --example birth
python -B scripts/divine.py --example synastry
```

`--example` 只跑虚构示例。自己的输入可通过标准输入或 `--file` 传入，详见[输入说明](skills/mingli-divination/references/inputs.md)。命令行不需要账号、API 密钥或网络排盘服务。计算脚本不保存请求，聊天平台和终端自身的记录遵循各自设置。

## 七种读法

| 体系 | 支持的操作 | 关键信息 |
| --- | --- | --- |
| 子平八字 | 公农历转换、四柱、十神、藏干、合冲、大运及指定时刻的节年节月 | 默认东八区，交节定年月，可对照日界和视太阳时 |
| 紫微斗数 | 十二宫、十四主星、昌曲辅弼、生年四化、三方四正 | 三合本命盘，遇闰月需明确取月方法 |
| 西洋占星 | 热带黄道本命、整宫、合盘、定点行运 | UTC 1901–2052 年，无地点时不设上升点或宫位 |
| 周易 | 指定爻值、三钱法、大衍筮法模拟、取读位置 | 64 卦和 384 个爻位均有白话提示，附分卦原典链接 |
| 六爻纳甲 | 八宫、世应、六亲、六神、动变、旬空和月破 | 日干支和月支缺失时，相关项目留空 |
| 梅花易数 | 两数法、农历年月日时法、体用互变 | 显示取数步骤与生克方向 |
| 塔罗 | 78 张 RWS 牌、正逆位、手录牌阵或不放回抽取 | 未知方向与牌位保留未知，可按原顺序解读 |

`birth` 用同一时刻联算八字、紫微和西占，核对农历往返和 UTC。`hex` 复用一组爻值，核对本卦、之卦和动爻。共享同一输入的读法不能当作多份独立证据。传统取象适合帮助梳理问题，不能代替当事人表达的意愿和正式结果。

## 模型与验证

运行包内有 116 张规则卡、图像与取象词表，以及一个中文语句分类器。`review` 给出“核对规则、先补条件、有界取象、撤回强断”四种复核建议和相关规则，`card` 可按编号查看规则与正反例。分类器可能误判，明确参数直接交给计算模块。

原四个体系的 112 个基础例子扩展为 936 条训练样例，其中 560 条由计算生成。三份独立答卷用于校准和训练，三个使用不同文字特征的学习器做加权集成，再蒸馏为一个轻量分类器。第一次迭代的开发集成绩升高，但在 40 道审计题上从 36 道降至 33 道。回退选版后用另一批题验收。旧审计题和开发题不再作为独立外测。

| 复核步骤分类 | 基础版答对 | 发布版答对 |
| --- | ---: | ---: |
| 八字、西占、周易、塔罗的独立新题 | 96 / 120 | 99 / 120 |
| 紫微、纳甲、梅花的跨体系新题 | 65 / 90 | 74 / 90 |
| 三个新增体系的规则卡例句 | 110 / 120 | 108 / 120 |

发布版在前两组分别漏掉了 4/24、4/18 个过度推断。应用另设否定、拒绝与正式通知的语境提示，表中只统计冻结模型。**这些分数衡量复核步骤的选择，不能用于估计现实事件的预测准确率。**

规则检索另用 160 道已参与开发的标注题作对比。给出体系后，第一条命中从 79 提高到 106，前三条命中从 116 提高到 135。未指定体系时分别从 57 提高到 79、从 84 提高到 111。

### 从源码复核

在仓库根目录执行。`research/` 保存规则母例、合成题、匿名答卷和训练程序。中间结果写入忽略版本控制的 `research/results/`，不会更改发布模型。

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python tools/reproduce.py --checks-only
python tools/reproduce.py
python tools/package_skill.py --check
```

- 自动化测试覆盖交节、换日、星历、行运、合盘、缺参、错误路径和解包运行。联检遍历 4,096 组卦变、576 组报数、156 个塔罗方向和 70 次主题切换。
- 完整重放会核验冻结模型与题库，重新生成增强数据、集成权重、各轮取舍和逐题预测。可查 `summary.json`、`transfer.json`、`retrieval.json` 和各组 `*_predictions.jsonl`。
- 修改技能源码后运行 `python tools/package_skill.py` 重新打包，再执行测试。安装包只收录运行文件，不包括实验答卷和训练程序。

历算核对使用[香港天文台公历与农历对照表](https://www.hko.gov.hk/sc/gts/time/conversion.htm)、[美国海军天文台季节时刻](https://aa.usno.navy.mil/data/Earth_Seasons)及[瑞士星历表](https://www.astro.com/swisseph/ae/2000/ae_2000.htm)。取法和传统文本来源见[基础索引](skills/mingli-divination/assets/sources.json)、[补充索引](skills/mingli-divination/assets/extra_sources.json)与各专题规则卡。白话解读是现代释义。

## 开源许可

本项目的原创代码、文档、规则卡、合成样例和模型按 [MIT 许可证](LICENSE) 发布。允许使用、修改、商用和再分发。复制或分发本项目的全部或实质部分时，请保留版权声明和许可声明。独立安装的 Skill 目录也附有[许可证全文](skills/mingli-divination/LICENSE)。

第三方依赖、星历数据和链接指向的文献沿用各自的许可与使用条款。提交问题或测试用例时请用虚构数据，避免在公开记录中留下真实生辰、地点或私人对话。
