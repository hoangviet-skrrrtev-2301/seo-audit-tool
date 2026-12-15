"""Các module giao diện (Streamlit) được tách gọn từ app.py theo từng phân hệ SEO."""
import streamlit as st
from seo import du_an

_SKIP_KEYS = frozenset({
    "__name__", "__doc__", "__package__", "__loader__", "__spec__",
    "__file__", "__cached__", "__builtins__",
})


def bind_ctx(mod_globals: dict, ctx: dict) -> None:
    """Đồng bộ hàm tiện ích và biến ngữ cảnh phiên chạy từ app.py vào module giao diện."""
    for k, v in ctx.items():
        if k not in _SKIP_KEYS:
            mod_globals[k] = v


def fragment_du_an(fn=None, *, run_every=None):
    """Bọc @st.fragment kèm khôi phục đúng dự án đang mở của tab hiện tại
    (an toàn khi mở song song nhiều tab trình duyệt, hỗ trợ tuỳ chọn `run_every`)."""
    def _decorator(target_fn):
        @st.fragment(run_every=run_every)
        def _wrapped(*args, **kwargs):
            if st.session_state.get("_active_du_an"):
                du_an.kich_hoat(st.session_state["_active_du_an"], ghi_file=False)
            return target_fn(*args, **kwargs)

        return _wrapped

    if fn is not None:
        return _decorator(fn)
    return _decorator
