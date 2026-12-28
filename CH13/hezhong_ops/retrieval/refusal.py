# 正文代码块13-10　拒答阈值的标定
def curve(items):
    """items：[(得分, 作答是否正确)]，覆盖可答与不可答的全部问题；
    对不可答的问题，任何作答都记为不正确。返回[(阈值, 作答比例, 已作答错误率)]。"""
    n, out = len(items), []
    for t in sorted({s for s, _ in items}):
        ans = [ok for s, ok in items if s >= t]
        out.append((t, len(ans) / n, 1 - sum(ans) / len(ans)))
    return out

def pick(items, max_err, min_cov):
    """满足错误率上限与作答比例下限的最低阈值；没有则返回None，
    此时须改进系统或收窄任务范围，不能只靠调阈值。"""
    for t, cov, err in curve(items):
        if err <= max_err and cov >= min_cov:
            return t
    return None

def should_answer(p, h, c):
    """第5章的简化判据：作答的期望代价(1-p)c低于转人工的代价h，即p>1-h/c。"""
    return p > 1 - h / c
