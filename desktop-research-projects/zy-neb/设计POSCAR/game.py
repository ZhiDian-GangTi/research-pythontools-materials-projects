import pymem
import pymem.process
import time

def get_death_address_by_aob():
    try:
        pm = pymem.Pymem("sekiro.exe")
        print("已连接到《只狼》。正在全内存扫描死亡指令特征码...")

        # 这是《只狼》增加死亡计数时的汇编特征码 (AOB)
        # 对应指令：inc [rax+00000094] 或类似的存取操作
        # 注意：特征码因版本而异，这里提供一个相对通用的逻辑
        mask = b"\x48\x8B\x05....\x48\x85\xC0\x74\x05\xFF\x80\x94\x00\x00\x00"
        
        # 扫描内存
        address = pymem.pattern.pattern_scan_all(pm.process_handle, mask)
        
        if address:
            print(f"成功！发现特征码位于: {hex(address)}")
            # 这里的偏移量 0x94 是典型的死亡计数在结构体中的位置
            # 我们直接监控这个动态地址的变化
            return address
        else:
            print("特征码匹配失败。可能是游戏版本不匹配。")
            return None

    except Exception as e:
        print(f"扫描出错: {e}")
        return None

def monitor_live():
    # 如果特征码不好使，我们用最原始但有效的“数值变动监控”
    # 只要你进入游戏，保持不动，记录一个基准值，死了一次后，数值变了就是它
    pass

if __name__ == "__main__":
    addr = get_death_address_by_aob()
    if addr:
        pm = pymem.Pymem("sekiro.exe")
        last_val = pm.read_int(addr)
        print(f"初始值已锁定。开始受难监控...")
        while True:
            curr_val = pm.read_int(addr)
            if curr_val > last_val:
                print(f"检测到死亡！(旧:{last_val} -> 新:{curr_val})")
                last_val = curr_val
            time.sleep(1)