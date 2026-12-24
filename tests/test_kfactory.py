from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from kfactory.animator import _mathfmt
from kfactory.curriculum import seed_builtin_series
from kfactory.generator import mock_episode_blueprint
from kfactory.publisher import render_article_markdown, render_wechat_html
from kfactory.settings import AppSettings, load_settings, save_settings
from kfactory.storage import get_episode_context, list_series
from kfactory.web.app import app


def test_settings_roundtrip(tmp_path: Path):
    cfg_path = tmp_path / "settings.json"
    cfg = AppSettings()
    cfg.text_llm.api_key = "sk-test-1234567890"
    cfg.text_llm.model = "deepseek-v4-pro"
    cfg.default_aspect = "9:16"
    save_settings(cfg, cfg_path)
    loaded = load_settings(cfg_path)
    assert loaded.text_llm.model == "deepseek-v4-pro"
    assert loaded.default_aspect == "9:16"


def test_seed_builtin_series_and_context(tmp_path: Path):
    db = tmp_path / "series.db"
    res = seed_builtin_series(db_path=db)
    assert res["series"] == 3
    assert res["episodes_added"] == 42
    all_s = list_series(db_path=db)
    assert len(all_s) == 3
    first_ep_id = all_s[0]["episodes"][0]["id"]
    ctx = get_episode_context(first_ep_id, db_path=db)
    assert ctx is not None
    assert ctx["prev_episode"] is None
    assert ctx["next_episode"]["ep_no"] == 2


def test_mock_episode_blueprint_and_article():
    bp = mock_episode_blueprint()
    assert len(bp.scenes) == 7
    assert any(s.visual_type == "formula_breakdown" and s.formula_terms for s in bp.scenes)
    html = render_wechat_html(bp)
    md = render_article_markdown(bp)
    assert bp.key_formula in html
    assert bp.article.title in md


def test_web_api_series_and_settings():
    client = TestClient(app)
    ov = client.get("/api/overview")
    assert ov.status_code == 200
    assert ov.json()["series_total"] >= 3

    sr = client.get("/api/series")
    assert sr.status_code == 200
    assert len(sr.json()) >= 3

    st = client.get("/api/settings")
    assert st.status_code == 200
    assert st.json()["settings"]["text_llm"]["api_key"] == ""
    assert len(st.json()["presets"]["qwen_voices"]) == 9
    assert "tts_status" in st.json()

    with patch("kfactory.web.app.list_remote_models", return_value=["deepseek-flash", "gpt-4.1"]):
        res = client.post(
            "/api/settings/models",
            json={"base_url": "https://api.deepseek.com/v1", "api_key": "sk-dummy"},
        )
        assert res.status_code == 200
        assert "deepseek-flash" in res.json()["models"]


def test_tts_preview_api(tmp_path: Path):
    fake_mp3 = tmp_path / "preview.mp3"
    fake_mp3.write_bytes(b"ID3" + b"\x00" * 2048)
    client = TestClient(app)
    with (
        patch("kfactory.web.app.synthesize_preview", return_value=fake_mp3),
        patch("kfactory.web.app.probe_duration", return_value=3.45),
    ):
        res = client.post(
            "/api/tts/preview",
            json={"provider": "local_qwen", "voice": "Vivian", "text": "测试强化学习试听"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["voice"] == "Vivian"
        assert body["duration"] == 3.45
        assert body["audio_url"].startswith("/previews/preview.mp3")


def test_mathfmt_escapes_and_formats():
    out = str(_mathfmt("G_t = r_{t+1} + γ^{2} <script>"))
    assert "G<sub>t</sub>" in out
    assert "r<sub>t+1</sub>" in out
    assert "γ<sup>2</sup>" in out
    assert "&lt;script&gt;" in out
