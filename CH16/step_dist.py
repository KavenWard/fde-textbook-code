"""步数分布对整体成功率的影响（示意，支撑16.4.2表16-12）"""
P = 0.95
DIST = [(4, 0.4), (8, 0.3), (16, 0.2), (32, 0.1)]  # (所需步数, 占比)，示意


def summary(p=P, dist=DIST):
    total = sum(q * p ** n for n, q in dist)
    fail = 1 - total
    rows = [(n, q, p ** n, q * (1 - p ** n) / fail) for n, q in dist]
    return total, rows


if __name__ == "__main__":
    total, rows = summary()
    print("整体成功率", round(total, 3))
    for n, q, s, share in rows:
        print(n, q, round(s, 3), round(share, 3))
    print("平均步数", sum(n * q for n, q in DIST), "按平均步数估算", round(P ** 10.4, 3))
