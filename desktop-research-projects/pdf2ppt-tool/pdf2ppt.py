import io
from pdf2image import convert_from_path
from pptx import Presentation
from pptx.util import Pt

def pdf_to_ppt(pdf_path, ppt_path, poppler_path=None):
    """
    将 PDF 转换为 PPT
    :param pdf_path: 输入 PDF 文件路径
    :param ppt_path: 输出 PPT 文件路径
    :param poppler_path: Windows 用户如果没配环境变量，需在此传入 bin 文件夹路径
    """
    print(f"正在读取 PDF: {pdf_path} ...")
    
    # 1. 将 PDF 转为图片列表
    # Windows 用户如果在环境变量配好了，poppler_path 可以不填
    try:
        images = convert_from_path(pdf_path, poppler_path=poppler_path)
    except Exception as e:
        print("错误：无法转换 PDF。请检查 Poppler 是否安装正确。")
        print(f"详细错误: {e}")
        return

    # 2. 创建一个空的 PPT 对象
    prs = Presentation()
    
    # 获取第一张图片的尺寸，用于设置 PPT 的尺寸
    if images:
        width, height = images[0].size
        # python-pptx 默认单位是 EMU (English Metric Unit)，需要转换
        # 这里我们将像素简单映射，或者直接使用 Pt (磅) 来设置
        # 为了简单起见，我们根据图片比例动态调整 slide 大小
        prs.slide_width = Pt(width)
        prs.slide_height = Pt(height)

    print(f"共 {len(images)} 页，正在生成 PPT ...")

    for i, image in enumerate(images):
        # 使用空白版式 (索引 6 通常是空白页，没有占位符)
        blank_slide_layout = prs.slide_layouts[6]
        slide = prs.slides.add_slide(blank_slide_layout)

        # 将图片保存到内存流中 (避免在磁盘创建大量临时图片文件)
        image_stream = io.BytesIO()
        image.save(image_stream, format="PNG")
        image_stream.seek(0)

        # 将图片填满整个幻灯片
        slide.shapes.add_picture(
            image_stream, 
            left=0, 
            top=0, 
            width=prs.slide_width, 
            height=prs.slide_height
        )
        print(f"已处理第 {i+1} 页")

    # 3. 保存 PPT
    prs.save(ppt_path)
    print(f"转换成功！文件已保存为: {ppt_path}")

# --- 使用示例 ---
if __name__ == "__main__":
    # 输入文件和输出文件
    input_pdf = "1.pdf"  # 替换成你的 PDF 文件名
    output_ppt = "output.pptx"
    
    # 【Windows 用户注意】：如果运行报错说找不到 poppler，请解压 poppler 并把 bin 路径填在这里
    # 例如: poppler_bin_path = r"C:\Program Files\poppler-23.01.0\Library\bin"
    poppler_bin_path = r"F:\Software\Poppler\poppler-25.11.0\Library\bin"
    
    pdf_to_ppt(input_pdf, output_ppt, poppler_path=poppler_bin_path)