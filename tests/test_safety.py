"""测试安全模块（危险脚本检测）。"""

from __future__ import annotations

from jitap.Memory.safety import check_dangerous, risk_level, format_findings


def test_safe_code():
    code = "print('hello')\nfor i in range(10): print(i)"
    assert check_dangerous(code) == []
    assert risk_level(code) == 0


def test_detects_os_remove():
    code = "import os\nos.remove('/tmp/foo')"
    findings = check_dangerous(code)
    assert len(findings) >= 1
    assert any("os.remove" in f["description"] for f in findings)
    assert risk_level(code) == 2


def test_detects_shutil_rmtree():
    code = "import shutil\nshutil.rmtree('/var/data')"
    findings = check_dangerous(code)
    assert any("rmtree" in f["description"] for f in findings)
    assert risk_level(code) == 2


def test_detects_shell_rm_rf():
    code = "import os\nos.system('rm -rf /tmp/build')"
    findings = check_dangerous(code)
    assert risk_level(code) == 2


def test_detects_subprocess_shell_true():
    code = "import subprocess\nsubprocess.run('rm -rf /', shell=True)"
    findings = check_dangerous(code)
    # 至少有 shell=True 这条警告
    assert risk_level(code) >= 1


def test_detects_eval_exec():
    code = "eval(user_input)\nexec(code)"
    findings = check_dangerous(code)
    descs = [f["description"] for f in findings]
    assert any("eval" in d for d in descs)
    assert any("exec" in d for d in descs)


def test_detects_fork_bomb():
    code = ":(){ :|:& };:"
    findings = check_dangerous(code)
    assert risk_level(code) == 2


def test_detects_open_write():
    code = "open('/etc/hosts', 'w').write('x')"
    findings = check_dangerous(code)
    assert risk_level(code) >= 1


def test_line_number_correct():
    code = "x = 1\ny = 2\nos.remove('/tmp/foo')"
    findings = check_dangerous(code)
    assert any(f["line"] == 3 for f in findings)


def test_format_findings_empty():
    assert "未发现" in format_findings([])


def test_format_findings_full():
    findings = check_dangerous("os.remove('/x')")
    text = format_findings(findings)
    assert "危险" in text or "\u26a0" in text
