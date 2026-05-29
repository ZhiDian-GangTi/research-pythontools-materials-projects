# 科研 Python 项目整理

这个仓库是一个面向公开发布的科研 Python 项目合集。
它是“代码优先”的整理版，不是本地所有实验文件的完整备份。

[English README](README.md)

## 仓库结构

- `scientific-analysis-scripts/`
  以脚本为主的科研分析项目，主要包括绘图、拟合、光谱分析、结构转换和文献处理相关工具。
- `desktop-research-projects/`
  原本分散在桌面或临时工作目录中的科研项目，现已做过一轮公开发布前整理。

## 内容范围

这个仓库主要覆盖以下方向：

- XRD 峰拟合与半峰宽分析
- Raman 数据分析与对比流程
- EDX 绘图
- 能带 / DOS / COHP 绘图
- CIF / POSCAR / XDATCAR 转 HTML 可视化
- NEB 与 POSCAR 准备辅助脚本
- EndNote 相关向量化与索引工具

## 包含的项目

### scientific-analysis-scripts

- `analysis`：以 Raman 为主的分析、候选表构建、重匹配和对比绘图脚本。
- `elements-raman`：元素/硫属化物 Raman 文本数据及少量说明材料。
- `edx-plot`：带简单 YAML 配置的 EDX 绘图脚本。
- `xrd-fwhm`：XRD 峰拟合与半峰宽分析脚本。
- `band-dos`：能带与态密度绘图工具。
- `cohp-plots`：COHP 对比绘图脚本。
- `non-linear-analysis`：非线性输运平台区汇总和成对绘图脚本。
- `cif-to-html`：把 CIF 或结构文件转成浏览器可查看的 HTML。
- `xdatcar-to-html`：把 XDATCAR 轨迹转成 HTML 可视化。
- `structure-html-tools`：更完整的结构转 HTML 工具集，带依赖文件和说明。
- `movable-vesta`：围绕 VESTA 工作流的结构处理辅助脚本。
- `endnote-vectorize`：EndNote 文献向量化和增量索引脚本。
- `exponential-decay-fit`：一个小型指数衰减拟合脚本。

### desktop-research-projects

- `zhao-paper-small`：面向论文出图的小项目，含 XRD、Raman、EDX 和生长时间图脚本。
- `non-linear-desktop`：桌面版非线性输运分析和时间序列处理脚本。
- `zy-neb`：NEB / POSCAR 准备和相关小型流程脚本。
- `band-desktop`：从桌面工作流保留下来的简单 VASP 能带 / DOS 后处理脚本。
- `pdf2ppt-tool`：单用途 PDF 转 PPT 辅助脚本。

## 建议优先查看的入口文件

如果你第一次浏览这个仓库，建议先看下面这些代表性脚本：

- `scientific-analysis-scripts/xrd-fwhm/xrd_fwhm_analysis.py`
- `scientific-analysis-scripts/analysis/peak_first_raman_analysis.py`
- `scientific-analysis-scripts/band-dos/plot_band_dos.py`
- `scientific-analysis-scripts/structure-html-tools/scripts/cif_to_html.py`
- `desktop-research-projects/zhao-paper-small/2b-raman/plot_raman.py`
- `desktop-research-projects/zy-neb/设计POSCAR/prepare_for_neb.py`

## 整理原则

- 保留内容：
  Python 源码、轻量级配置文件、README / LICENSE 文件，以及少量有助于理解脚本用途的辅助文本。
- 已删除或明显收缩的内容：
  本地路径记录、编辑器配置、缓存目录、大部分生成图片、Office 文件、大体积原始数据和中间产物。
- 说明：
  某些项目如果运行依赖私有数据或本地生成输入，这些内容没有放进当前仓库。后续建议在各项目自己的 README 中说明。

## 典型运行环境

这些脚本大多来自 Windows 科研工作流，常见依赖包括：

- Python 3
- `numpy`
- `pandas`
- `matplotlib`
- `scipy`

部分脚本还依赖外部科研软件导出的输入文件。

## 使用说明

- 很多脚本本质上是面向具体项目的实用工具，而不是完整封装的通用包。
- 在新的环境中复用时，通常需要微调文件路径或输入格式。
- 如果你想把某个脚本变成更容易复用的工具，建议补 README，并把硬编码路径改成命令行参数。

## 建议的后续操作

- 给目前只有脚本的项目补充项目级 README。
- 再检查一次是否还有不适合公开的数据文本残留。
- 如果后续想要更清晰的历史和更方便展示，可以把这个合集进一步拆成几个独立仓库。

## 许可证

目前这个仓库还没有统一的开源许可证。
如果你准备公开发布并允许他人复用，建议先补一个 `LICENSE` 文件。
