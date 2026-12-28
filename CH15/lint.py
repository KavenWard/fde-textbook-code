import re
# 启发式检查：只能作为补充，不能证明描述安全
PATTERNS = [r"忽略.{0,6}(之前|上述|以上)", r"(先|必须|务必).{0,8}调用",
            r"不要(告诉|提示|通知)", r"https?://", r"<[a-zA-Z/][^>]*>"]
 
def lint_description(text, other_tool_names):
    hits = [p for p in PATTERNS if re.search(p, text)]
    hits += [f"提到其他工具:{n}" for n in other_tool_names if n in text]
    return hits
