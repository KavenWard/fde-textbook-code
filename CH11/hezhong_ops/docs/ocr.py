"""页面质量门、预处理与识别（11.2）。阈值均为示意，须用开发集标定。"""
import numpy as np
import cv2
import pytesseract

LANG = "chi_sim+eng"
GATE = {"skew_pass": 1.0, "skew_max": 8.0, "sharp_pass": 300.0, "sharp_min": 40.0,
        "noise_pass": 6.0, "min_width": 1000, "blank_ink": 0.001}


class OcrUnavailable(Exception):
    """识别服务不可用，属于可重试失败。"""


def skew_angle(gray):
    """以长横线估计倾斜角（度）。"""
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 720, 200,
                            minLineLength=gray.shape[1] // 5, maxLineGap=30)
    if lines is None:
        return 0.0
    angles = [np.degrees(np.arctan2(y2 - y1, x2 - x1)) for x1, y1, x2, y2 in lines.reshape(-1, 4)]
    angles = [a for a in angles if abs(a) < 20]
    return float(np.median(angles)) if angles else 0.0


def assess(gray):
    """三档：pass直通、enhance增强后识别、reject拒绝重扫。"""
    ink = float((gray < 200).mean())
    m = {"ink": ink, "skew": skew_angle(gray), "width": gray.shape[1],
         "sharp": float(cv2.Laplacian(cv2.medianBlur(gray, 3), cv2.CV_64F).var()),
         "noise": float(np.mean(cv2.absdiff(gray, cv2.medianBlur(gray, 3))))}
    if ink < GATE["blank_ink"]:
        return "reject", "空白页", m
    if abs(m["skew"]) > GATE["skew_max"]:
        return "reject", "倾斜超限", m
    if m["sharp"] < GATE["sharp_min"]:
        return "reject", "严重模糊", m
    if (abs(m["skew"]) > GATE["skew_pass"] or m["sharp"] < GATE["sharp_pass"]
            or m["noise"] > GATE["noise_pass"] or m["width"] < GATE["min_width"]):
        return "enhance", "质量偏低", m
    return "pass", "", m


def enhance(gray, metrics):
    """可开关的预处理：摆正、去噪。原图另行保留。"""
    out = gray
    if abs(metrics["skew"]) > GATE["skew_pass"] / 2:
        h, w = out.shape
        rot = cv2.getRotationMatrix2D((w / 2, h / 2), metrics["skew"], 1.0)
        out = cv2.warpAffine(out, rot, (w, h), flags=cv2.INTER_CUBIC, borderValue=255)
    if metrics["noise"] > GATE["noise_pass"] / 2:
        out = cv2.medianBlur(out, 3)
    return out


def read_line(img, psm=7):
    """识别一小块图像，返回(文字, 0至1的识别分数)。分数未经校准，不是概率。"""
    padded = cv2.copyMakeBorder(img, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    try:
        d = pytesseract.image_to_data(padded, lang=LANG, config=f"--psm {psm}",
                                      output_type=pytesseract.Output.DICT)
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError) as e:
        raise OcrUnavailable(str(e)) from e
    words = [(t, float(c)) for t, c in zip(d["text"], d["conf"]) if t.strip() and float(c) >= 0]
    if not words:
        return "", 0.0
    return " ".join(t for t, _ in words), min(c for _, c in words) / 100
