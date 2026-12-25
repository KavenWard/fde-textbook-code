# hezhong_ops/models/prompts.py（示意）：把工单描述装进提示
import os
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))


@dataclass(frozen=True)
class Prompt:
    version: str
    text: str


def load_prompt(name, version):
    with open(os.path.join(HERE, f"{name}_{version}.txt"), encoding="utf-8") as f:
        lines = f.read().split("\n")
    while lines and lines[0].startswith("#"):    # 文件头只记版本，不送给模型
        lines.pop(0)
    return Prompt(f"{name}_{version}", "\n".join(lines).strip())


TEMPLATE = load_prompt("swap_intent", "v1")    # 文本与版本号一起取出


def use_version(version):
    """实验中切换提示版本；上线版本以代码里的TEMPLATE为准。"""
    global TEMPLATE
    TEMPLATE = load_prompt("swap_intent", version)

def build_prompt(ticket_text, hint=None):
    text = ticket_text
    for tag in ("<ticket_text>", "</ticket_text>"):
        text = text.replace(tag, "")      # 去掉描述里伪造的数据区标记
    # 不用str.format：模板里的JSON花括号会被当成占位符
    body = TEMPLATE.text.replace("{ticket_text}", text)
    if hint:                              # 修复重试时附上失败原因
        body += "\n上一次输出未通过校验：" + "、".join(hint)
    return body
