import os

# 根据给定的 OUTCAR 文件获取费米能级
def get_fermi_energy(outcar_file):
    with open(outcar_file, 'r') as outcar:
        for line in outcar:
            if "E-fermi" in line:
                return float(line.split()[2])
    return None

# 分析 DOSCAR 文件判断导电性
def analyze_conductivity(doscar_file, fermi_energy):
    with open(doscar_file, 'r') as doscar:
        above_fermi = False
        below_fermi = False
        for i, line in enumerate(doscar):
            if i < 5:  # 跳过前五行
                continue
            if line.strip() == "":
                continue
            if line.strip().startswith("#"):
                continue
            energy, dos_up, dos_down = map(float, line.split()[:3])
            if energy < fermi_energy:
                if dos_up > 0 or dos_down > 0:
                    below_fermi = True
            elif energy > fermi_energy:
                if dos_up > 0 or dos_down > 0:
                    above_fermi = True
        if above_fermi and below_fermi:
            return "Metal"
        elif above_fermi or below_fermi:
            return "Semi-conductor"
        else:
            return "Insulator"

# 主函数
def main():
    doscar_file = "DOSCAR"
    outcar_file = "OUTCAR"

    if not (os.path.isfile(doscar_file) and os.path.isfile(outcar_file)):
        print("错误：当前目录下未找到 DOSCAR 文件或 OUTCAR 文件。")
        return

    fermi_energy = get_fermi_energy(outcar_file)
    if fermi_energy is None:
        print("错误：无法从 OUTCAR 文件中获取费米能级。")
        return

    conductivity = analyze_conductivity(doscar_file, fermi_energy)
    print("材料的导电性为：", conductivity)

if __name__ == "__main__":
    main()

