"""准入检查（11.6.3）：按内容判定真实类型，限制大小、页数与嵌套层数。"""
import io
import zipfile

from pypdf import PdfReader

LIMITS = {"bytes": 20 * 1024 * 1024, "pages": 30, "depth": 2, "unzipped": 100 * 1024 * 1024}
EXT = {"pdf": ".pdf", "docx": ".docx", "xlsx": ".xlsx", "png": ".png", "jpeg": ".jpg", "zip": ".zip"}


class Rejected(Exception):
    """准入失败。kind取永久失败或质量不足。"""
    def __init__(self, reason, kind="permanent"):
        super().__init__(reason)
        self.reason, self.kind = reason, kind


def sniff(data):
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"PK\x03\x04"):
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except zipfile.BadZipFile:
            raise Rejected("压缩结构损坏")
        if "word/document.xml" in names:
            return "docx"
        if "xl/workbook.xml" in names:
            return "xlsx"
        return "zip"
    return None


def _zip_depth(data, depth, total):
    if depth > LIMITS["depth"]:
        raise Rejected("压缩包嵌套超过深度上限")
    z = zipfile.ZipFile(io.BytesIO(data))
    for info in z.infolist():
        total[0] += info.file_size
        if total[0] > LIMITS["unzipped"]:
            raise Rejected("解压后大小超过上限")
        if info.filename.lower().endswith(".zip"):
            _zip_depth(z.read(info), depth + 1, total)


def check(name, data):
    """返回(真实类型, 说明列表)；不合格抛出Rejected。"""
    if len(data) > LIMITS["bytes"]:
        raise Rejected("文件超过大小上限")
    kind = sniff(data)
    if kind is None:
        raise Rejected("真实类型不在白名单")
    notes = []
    if not name.lower().endswith(EXT[kind]) and not (kind == "jpeg" and name.lower().endswith(".jpeg")):
        notes.append(f"扩展名与真实类型不符，按{kind}处理")
    if kind in ("zip", "docx", "xlsx"):
        _zip_depth(data, 1, [0])
    if kind == "zip":
        raise Rejected("压缩包不在本抽取管道的受理范围")
    if kind == "pdf":
        try:
            r = PdfReader(io.BytesIO(data))
            if r.is_encrypted:
                raise Rejected("PDF已加密且无授权密钥，不尝试破解")
            n = len(r.pages)
        except Rejected:
            raise
        except Exception:
            raise Rejected("PDF损坏，无法读取")
        if n > LIMITS["pages"]:
            raise Rejected("页数超过上限")
    return kind, notes
