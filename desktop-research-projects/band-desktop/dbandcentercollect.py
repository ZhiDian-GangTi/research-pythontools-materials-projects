import os
from openpyxl import Workbook
from openpyxl.styles import Alignment

def collect_d_band_center_data(root_dir):
    data = {}

    # 获取所有文件夹并按名称排序
    folders = sorted(next(os.walk(root_dir))[1])

    for folder in folders:
        folder_path = os.path.join(root_dir, folder)
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file == "D_BAND_CENTER":
                    file_path = os.path.join(root, file)
                    with open(file_path, 'r') as f:
                        lines = f.readlines()
                        for line in lines:
                            if "Total:" in line:
                                parts = line.split()
                                data[folder] = parts[-1]
    return data

def write_to_excel(data, output_file):
    wb = Workbook()
    ws = wb.active
    ws.append(["Folder Name", "Total"])

    for folder, total in data.items():
        ws.append([folder, total])

    for row in ws.iter_rows(min_row=1, max_row=len(data) + 1, min_col=1, max_col=2):
        for cell in row:
            cell.alignment = Alignment(horizontal='center')

    wb.save(output_file)
    print(f"Excel file saved as '{output_file}'")

if __name__ == "__main__":
    root_directory = os.getcwd()  # 使用当前工作目录作为根目录

    # 在当前文件夹中创建 Excel 文件
    output_filename = "d_band_center_summary.xlsx"

    d_band_center_data = collect_d_band_center_data(root_directory)
    write_to_excel(d_band_center_data, output_filename)

