"""
安全模块：检测脚本中可能的危险操作。

启发式匹配：扫描代码里出现的"破坏性"调用，
提示用户确认后再执行。
"""

from __future__ import annotations

import re


# 危险模式：每条 (pattern, description, severity)
# severity: 1=警告 2=高危
_DANGEROUS_PATTERNS: list[tuple[re.Pattern, str, int]] = [
    # 删除文件/目录
    (re.compile(r"\bos\.remove\s*\("), "删除文件 (os.remove)", 2),
    (re.compile(r"\bos\.unlink\s*\("), "删除文件 (os.unlink)", 2),
    (re.compile(r"\bos\.rmdir\s*\("), "删除空目录 (os.rmdir)", 2),
    (re.compile(r"\bshutil\.rmtree\s*\("), "递归删除目录 (shutil.rmtree)", 2),
    (re.compile(r"\bpathlib\.Path[^\n]*\.unlink\s*\("), "Path.unlink 删除文件", 2),
    (re.compile(r"\bPath[^\n]*\.unlink\s*\("), "Path.unlink 删除文件", 2),
    # shell rm
    (re.compile(r"\brm\s+-rf?\b"), "shell rm -r 递归删除", 2),
    (re.compile(r"\brmdir\s+/[sq]"), "shell rmdir 强制删除", 2),
    (re.compile(r"\$\(rm\b"), "shell $() 里执行 rm", 2),
    (re.compile(r"`rm\b"), "shell 里执行 rm", 2),
    # 危险系统调用
    (re.compile(r"\bsubprocess\.(run|call|check_output|Popen)\s*\([^)]*shell\s*=\s*True"), "subprocess shell=True", 1),
    (re.compile(r"\bos\.system\s*\("), "os.system 命令执行", 1),
    (re.compile(r"\bos\.popen\s*\("), "os.popen 命令执行", 1),
    (re.compile(r"\beval\s*\("), "eval()", 1),
    (re.compile(r"\bexec\s*\("), "exec()", 1),
    (re.compile(r"__import__\s*\("), "__import__()", 1),
    # 改写文件
    (re.compile(r"open\s*\([^)]*[\"']w[\"']"), "以写入模式打开文件", 1),
    (re.compile(r">\s*/etc/"), "重定向到 /etc/", 2),
    (re.compile(r">\s*/(boot|usr|var|root)"), "重定向到系统目录", 2),
    # 网络
    (re.compile(r"\b(urlopen|requests\.(get|post|put|delete))\s*\("), "网络请求", 1),
    # 格式化磁盘
    (re.compile(r"\bmkfs\b"), "mkfs 格式化", 2),
    (re.compile(r"\bdd\s+if="), "dd 命令", 2),
    (re.compile(r":\(\)\{\s*:\|:&\s*\};:"), "fork 炸弹", 2),
]


def check_dangerous(code: str) -> list[dict]:
    """扫描代码，返回匹配到的危险模式列表。

    每条: {"pattern": str, "description": str, "severity": int, "line": int}
    """
    findings = []
    for pat, desc, sev in _DANGEROUS_PATTERNS:
        for m in pat.finditer(code):
            line = code[: m.start()].count(chr(10)) + 1
            findings.append({
                "pattern": pat.pattern,
                "description": desc,
                "severity": sev,
                "line": line,
                "match": m.group(0)[:50],
            })
    # 按行号排序，去重
    findings.sort(key=lambda x: (x["line"], -x["severity"]))
    return findings


def risk_level(code: str) -> int:
    """返回整体风险等级：0=safe, 1=warning, 2=high。"""
    findings = check_dangerous(code)
    if not findings:
        return 0
    if any(f["severity"] >= 2 for f in findings):
        return 2
    return 1


def format_findings(findings: list[dict], max_show: int = 5) -> str:
    """把 findings 格式化成可读字符串（i18n）。"""
    from jitap.i18n import t as _t
    if not findings:
        return _t("safety.findings.empty")
    lines = [_t("safety.findings.title", n=len(findings))]
    for f in findings[:max_show]:
        sev = "\U0001f534" if f["severity"] >= 2 else "\U0001f7e1"
        lines.append(_t("safety.findings.line", sev=sev, line=f["line"], desc=f["description"], match=f["match"]))
    if len(findings) > max_show:
        lines.append(_t("safety.findings.more", n=len(findings) - max_show))
    return chr(10).join(lines)
