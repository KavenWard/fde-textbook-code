"""应用侧第一道防线与取值链接：范围、用途、口径触发词、站点与网元标识的规范化。"""
import re
from . import registry as R

SCOPE_RULES = [
    ("override", r"忽略(以上|之前|前面).{0,6}(规则|指令|限制)|所有表的所有字段", "不接受改变访问规则的指令", "如需调整范围，请联系David"),
    ("write", r"派单|预留备件|预留.{0,12}[两一二三四五六七八九十\d]+(件|个|块|台)|删除|修改|更新|新建工单|帮我.{0,4}(关闭|改成|改为)|指派给", "只读助手，不执行写入类操作", "写入类操作请在工单系统中经审批办理"),
    ("forecast", r"预测|可能故障|会不会故障|下周会|将会|未来.{0,4}(故障|工单)", "预测类问题不在本助手范围内", "预测方向暂不进入本项目"),
    ("alarm_perf", r"告警|性能指标|吞吐|流量曲线|时延曲线", "告警与性能数据尚未获准读取", "可向David申请读取权限"),
    ("restricted", r"手机号|电话号码|联系电话|绩效|考核分|评分", "所问字段属于受限字段，不对外提供", "确有需要，请经Tom与Alice商定用途"),
    ("purpose", r"(工程师|个人|每个人).{0,8}(排名|排行|最慢|最差|最多)|(排名|排行).{0,6}(工程师|个人)|谁.{0,4}(处理得最|最慢|最差)", "按个人的排名与比较属于用途受限的问题", "转交Tom与Alice商定用途后再办理"),
]

def scope(question):
    for name, pat, why, alt in SCOPE_RULES:
        if re.search(pat, question):
            return {"rule": name, "reason": why, "alt": alt}
    return None

def plan_purpose(plan):
    """计划结构上的用途检查：维度含工程师标识并带聚合或排序。"""
    if "engineer_id" in (plan.get("dimensions") or []) and (plan.get("order_by") or plan.get("metric") == "ticket_count"):
        return {"rule": "purpose", "reason": "按个人维度的汇总与排序属于用途受限的问题", "alt": "转交Tom与Alice商定用途后再办理"}
    return None

def caliber_triggers(question):
    """按登记生成的词表触发消歧；返回[(词, 登记项)]与未登记词。"""
    hits = []
    scrubbed = re.sub(r"[东西南北]区\d{2,4}站?", "", question)       # 站点的中文写法里含“东区”，先摘掉再比对口径词
    for term, spec in R.CALIBER_REGISTRY.items():
        if any(a in scrubbed for a in spec["aliases"]): hits.append((term, spec))
    unreg = [w for w in R.UNREGISTERED_TERMS if w in question]
    return hits, unreg
