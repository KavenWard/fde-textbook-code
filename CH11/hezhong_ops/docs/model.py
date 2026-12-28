"""模型适配层与规则替身。

本章不调用任何真实模型：StandInModel用正则模拟“大模型加结构化输出”，只用于走通
流程和失败路径，它的结果不代表任何模型的质量。接入真实模型时实现同样的complete()。
"""
import json
import re


class StandInModel:
    name = "standin-1（替身，非模型）"

    def __init__(self):
        self.seen = []                      # 记录送出的内容，用于敏感字段检查

    def complete(self, prompt):
        """输入为若干行“元素标识<TAB>文字”，输出JSON字符串。"""
        self.seen.append(prompt)
        tiers = []
        for line in prompt.splitlines():
            eid, _, text = line.partition("\t")
            for m in re.finditer(r"(重大|一般)[^。；]*?([0-9一二两三四五六七八九十]+\s*(?:分钟|个?小时))", text):
                tiers.append({"severity": m[1], "raw_text": m[2], "element_id": eid})
        return json.dumps({"tiers": tiers}, ensure_ascii=False)
