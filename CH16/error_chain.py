"""多步串联的整体成功率：独立假设与任务难度不均的对比（示意）"""
 
 
def chain_success(p, n):
    """各步独立且单步成功率均为p时，n步串联的整体成功率"""
    return p ** n
 
 
def mixed_chain_success(q, p_easy, p_hard, n):
    """比例q的任务较容易，其余较难；给定难度后各步独立、成功率相同"""
    return q * p_easy ** n + (1 - q) * p_hard ** n
 
 
if __name__ == "__main__":
    for p in (0.90, 0.95, 0.99):
        print(p, [round(chain_success(p, n), 3) for n in (5, 10, 20)])
    q = (0.95 - 0.60) / (0.99 - 0.60)  # 使平均单步成功率恰为0.95
    print("容易任务占比", round(q, 3))
    print("独立假设", round(chain_success(0.95, 10), 3))
    print("难度不均", round(mixed_chain_success(q, 0.99, 0.60, 10), 3))
    print("困难任务", round(0.60 ** 10, 4))
