import os

def process_poscar(input_name=r"C:\Users\Administrator\Desktop\zy-neb\设计POSCAR\固定原子\POSCAR", output_name="POSCAR_fixed", threshold=0.2):
    if not os.path.exists(input_name):
        print(f"错误: 在当前目录下未找到 {input_name}")
        return

    with open(input_name, 'r') as f:
        lines = f.readlines()

    # 提取前几行基本信息
    # 1: 标题, 2: 缩放, 3-5: 晶格矢量, 6: 元素, 7: 原子数
    try:
        atom_counts = list(map(int, lines[6].split()))
        total_atoms = sum(atom_counts)
    except (ValueError, IndexError):
        print("错误: POSCAR 格式不标准（检查第 7 行原子数）")
        return

    # 寻找 Direct 或 Cartesian 所在行
    # 以及判断是否已经有 Selective dynamics
    selective_idx = -1
    coord_type_idx = -1
    
    for i in range(7, 10):
        if "sel" in lines[i].lower():
            selective_idx = i
        if "dir" in lines[i].lower() or "car" in lines[i].lower():
            coord_type_idx = i
            break

    # 重新构建头部
    new_content = lines[:7]
    if selective_idx == -1:
        new_content.append("Selective dynamics\n")
    else:
        # 如果已有，保持在原位置
        if "sel" not in new_content[-1].lower():
            new_content.append("Selective dynamics\n")

    new_content.append(lines[coord_type_idx]) # 添加 Direct/Cartesian 行

    # 处理坐标行
    coord_start_line = coord_type_idx + 1
    for i in range(total_atoms):
        current_line = lines[coord_start_line + i].strip().split()
        if len(current_line) < 3:
            continue
            
        # 提取坐标
        x, y, z = current_line[0], current_line[1], current_line[2]
        z_val = float(z)

        # 判断固定还是移动
        if z_val < threshold:
            tag = "F  F  F"
        else:
            tag = "T  T  T"
        
        # 格式化输出，保持对齐
        new_line = f" {float(x):14.9f}  {float(y):14.9f}  {float(z):14.9f}   {tag}\n"
        new_content.append(new_line)

    # 写入新文件
    with open(output_name, 'w') as f:
        f.writelines(new_content)
    
    print(f"成功处理！已生成: {output_name}")
    print(f"判断标准: c < {threshold} 的原子已固定 (F F F)")

if __name__ == "__main__":
    process_poscar()