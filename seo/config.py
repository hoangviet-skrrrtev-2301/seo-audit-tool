"""Đọc file cau-hinh.yaml."""
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(os.environ.get("SEO_CONFIG") or ROOT / "cau-hinh.yaml")  # kiểm thử giao diện dùng bản sao
DATA_DIR = Path(os.environ.get("SEO_DATA_DIR") or ROOT / "du-lieu")  # kiểm thử dùng thư mục riêng
REPORT_DIR = Path(os.environ.get("SEO_REPORT_DIR") or ROOT / "bao-cao")


def load_config(path=None):
    with open(path or CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("sites", {"live": {"ten": "Website chính", "base": "", "verify_ssl": True},
                             "local": {"ten": "Bản local", "base": "", "verify_ssl": False}})
    cfg.setdefault("trang_chinh", [])
    cfg.setdefault("trang_co_y_noindex", [])
    cfg.setdefault("chuyen_huong_bat_buoc", [])
    cfg.setdefault("phan_loai_trang", [])
    cfg.setdefault("quy_tac_noi_dung", [])
    cfg.setdefault("nguong", {})
    cfg.setdefault("google", {})
    return cfg


def load_env():
    """Đọc khoá trong file .env (KEY=giá trị). File này không bao giờ lên GitHub."""
    env = {}
    path = Path(os.environ.get("SEO_ENV_FILE") or ROOT / ".env")  # kiểm thử dùng file riêng
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def save_env_vars(updates: dict):
    """Cập nhật một hoặc nhiều biến trong file .env (giữ nguyên các dòng và chú thích khác).
    Khoá mật khẩu chỉ lưu tại .env trên máy, tuyệt đối không lưu vào cau-hinh.yaml hay đẩy lên GitHub."""
    path = Path(os.environ.get("SEO_ENV_FILE") or ROOT / ".env")
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    remaining = {k: str(v or "").strip() for k, v in updates.items()}
    new_lines = []
    for line in lines:
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in remaining:
                val = remaining.pop(k)
                if val:
                    new_lines.append(f'{k}="{val}"')
                continue
        new_lines.append(line)
    for k, val in remaining.items():
        if val:
            new_lines.append(f'{k}="{val}"')
    path.write_text("\n".join(new_lines) + ("\n" if new_lines else ""), encoding="utf-8")


def site_base(cfg, site_key):
    return cfg["sites"][site_key]["base"].rstrip("/")
