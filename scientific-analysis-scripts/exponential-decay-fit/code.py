import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

# 1. 加载数据 (假设文件名为 data.csv)
# 如果是 Excel 文件，请使用 pd.read_excel('data.xlsx')
try:
    data = pd.read_excel('F:\Code\指数衰减拟合\data.xlsx')
    x_data = data.iloc[:, 0].values  # 获取第一列
    y_data = data.iloc[:, 1].values  # 获取第二列
except Exception as e:
    print(f"读取文件失败: {e}")
    # 这里生成一组模拟数据用于演示
    x_data = np.linspace(0, 10, 50)
    y_data = 2.5 * np.exp(-0.5 * x_data) + 0.5 + 0.1 * np.random.normal(size=len(x_data))

# 2. 定义指数衰减函数模型
def exponential_decay(x, a, b, c):
    return a * np.exp(-b * x) + c

# 3. 执行拟合
# p0 是初始猜想值 [a, b, c]，合理的初始值有助于收敛
initial_guess = [max(y_data), 0.1, min(y_data)]
popt, pcov = curve_fit(exponential_decay, x_data, y_data, p0=initial_guess)

# 提取拟合参数
a, b, c = popt
print(f"拟合结果:")
print(f"a (振幅): {a:.4f}")
print(f"b (衰减率): {b:.4f}")
print(f"c (偏移量): {c:.4f}")
print(f"拟合方程: y = {a:.4f} * e^(-{b:.4f} * x) + {c:.4f}")

# 4. 可视化结果
plt.scatter(x_data, y_data, label='Original Data', color='blue', s=10)
x_fit = np.linspace(min(x_data), max(x_data), 100)
y_fit = exponential_decay(x_fit, *popt)
plt.plot(x_fit, y_fit, label='Fitted Curve', color='red', lw=2)
plt.legend()
plt.xlabel('x')
plt.ylabel('y')
plt.title('Exponential Decay Fitting')
plt.show()