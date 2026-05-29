# Band + DOS Plotter

`plot_band_dos.py` 会自动扫描当前目录中的 `BAND.dat`、`TDOS.dat`、`PDOS_*.dat` 和 `KLABLES/KLABELS`，生成符合论文风格的 band + DOS 图。

## 主要特性

- 自动识别 band、TDOS、PDOS 和高对称点标签文件
- 自旋向下 DOS 自动镜像到左半边
- 自旋向下 band 默认使用虚线，避免两套能带重叠时看不清
- band 与 DOS 面板支持零间隔拼接，共用中间分界轴
- 支持通过 `band_dos_config.json` 自由调整坐标范围、字体、线宽、线型、图例位置、文字位置

## 基本用法

```powershell
python plot_band_dos.py
```

如果当前目录存在 `band_dos_config.json`，脚本会自动加载它。

## 常用命令行覆盖

```powershell
python plot_band_dos.py --emin -4 --emax 4
python plot_band_dos.py --band-xmin 0 --band-xmax 3.5 --dos-xmin -12 --dos-xmax 12
python plot_band_dos.py --font-family "Times New Roman" --font-size 13
python plot_band_dos.py --klabels-position bottom
python plot_band_dos.py --basename my_band_dos --formats png,pdf,svg
```

## 配置文件说明

推荐直接编辑 [band_dos_config.json](/F:/Code/BAND_dos/band_dos_config.json)。

你最常会改到这些字段：

- `axes.band_xlim`: 控制 band 横坐标范围，例如 `[0.0, 3.5]`
- `axes.band_ylim`: 控制 band 纵坐标范围
- `axes.dos_xlim`: 控制 DOS 横坐标范围，例如 `[-12.0, 12.0]`
- `axes.dos_ylim`: 控制 DOS 纵坐标范围
- `axes.energy_window`: 当你希望 band 和 DOS 共用一套能量范围时，可以直接改这里
- `styles.spin_up` / `styles.spin_down`: 改能带颜色、线宽、线型、透明度
- `styles.tdos` / `styles.pdos`: 改 DOS 线型、线宽和填充风格
- `labels.band_legend.anchor`: 改 band 图例位置，例如 `[0.02, 0.98]`
- `labels.dos_legend.anchor`: 改 DOS 图例位置
- `labels.spin_up_text.position` / `labels.spin_down_text.position`: 改 DOS 面板里的自旋文字位置
- `fonts.family`: 改全局字体，例如 `"Times New Roman"`
- `labels.manual_klabels`: 手动指定高对称点标签数组；如果为 `null`，脚本会优先读取 `KLABLES/KLABELS`

## 一个示例

下面这组设置适合想把图画得更紧凑一些的时候：

```json
{
  "axes": {
    "energy_window": [-3.0, 3.0],
    "dos_xlim": [-10.0, 10.0]
  },
  "fonts": {
    "family": "Times New Roman",
    "axes_label_size": 13,
    "tick_label_size": 11,
    "legend_size": 11
  },
  "styles": {
    "spin_up": {
      "linewidth": 1.3
    },
    "spin_down": {
      "linewidth": 1.3,
      "dash_pattern": [7.0, 3.0]
    }
  }
}
```
