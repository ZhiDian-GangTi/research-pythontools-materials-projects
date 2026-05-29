import os
import subprocess

# 获取当前目录下的所有子文件夹
subdirectories = [d for d in os.listdir('.') if os.path.isdir(d)]

# 遍历每个子文件夹
for folder in subdirectories:
    # 进入子文件夹
    os.chdir(folder)
    
    # 执行vaspkit语令503，并模拟键盘输入选项
    try:
        p = subprocess.Popen(['vaspkit'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        output, _ = p.communicate(input='503\nn\n')
        print(output)
    except FileNotFoundError:
        print(f"Error: vaspkit not found in {folder}")
    
    # 返回上一级目录
    os.chdir('..')

