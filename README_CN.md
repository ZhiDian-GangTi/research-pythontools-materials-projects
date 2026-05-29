# 科研 Python 项目整理

这个仓库是一个面向公开发布的科研 Python 项目合集。
它是“代码优先”的整理版，不是本地所有实验文件的完整备份。

## 仓库结构

- `scientific-analysis-scripts/`
  以脚本为主的科研分析项目，主要包括绘图、拟合、光谱分析、结构转换和文献处理相关工具。
- `desktop-research-projects/`
  原本分散在桌面或临时工作目录中的科研项目，现已做过一轮公开发布前整理。

## 包含的项目

### scientific-analysis-scripts

- `analysis`
- `elements-raman`
- `edx-plot`
- `xrd-fwhm`
- `band-dos`
- `cohp-plots`
- `non-linear-analysis`
- `cif-to-html`
- `xdatcar-to-html`
- `structure-html-tools`
- `movable-vesta`
- `endnote-vectorize`
- `exponential-decay-fit`

### desktop-research-projects

- `zhao-paper-small`
- `non-linear-desktop`
- `zy-neb`
- `band-desktop`
- `pdf2ppt-tool`

## 整理原则

- 保留内容：
  Python 源码、轻量级配置文件、README / LICENSE 文件，以及少量有助于理解脚本用途的辅助文本。
- 已删除或明显收缩的内容：
  本地路径记录、编辑器配置、缓存目录、大部分生成图片、Office 文件、大体积原始数据和中间产物。
- 说明：
  某些项目如果运行依赖私有数据或本地生成输入，这些内容没有放进当前仓库。后续建议在各项目自己的 README 中说明。

## 建议的后续操作

- 给目前只有脚本的项目补充项目级 README。
- 再检查一次是否还有不适合公开的数据文本残留。
- 如果后续想要更清晰的历史和更方便展示，可以把这个合集进一步拆成几个独立仓库。

## 许可证

目前这个仓库还没有统一的开源许可证。
如果你准备公开发布并允许他人复用，建议先补一个 `LICENSE` 文件。
