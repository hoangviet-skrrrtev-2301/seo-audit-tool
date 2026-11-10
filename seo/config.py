"""Đọc file cau-hinh.yaml."""
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(os.environ.get("SEO_CONFIG") or ROOT / "cau-hinh.yaml")  # kiểm thử giao diện dùng bản sao
DATA_DIR = Path(os.environ.get("SEO_DATA_DIR") or ROOT / "du-lieu")  # kiểm thử dùng thư mục riêng
REPORT_DIR = ROOT / "bao-cao"


def load_config(path=None):
    with open(path or CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("sites", {"live": {"ten": "Website chính", "base": "", "verify_ssl": True},
                             "local": {"ten": "Bản local", "base": "", "verify_ssl": False}})
    cfg.setdefault("trang_chinh", [])
    cfg.setdefault("trang_co_y_noindex", [])
    cfg.setdefault("chuyen_huong_bat_buoc", [])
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


def site_base(cfg, site_key):
    return cfg["sites"][site_key]["base"].rstrip("/")
