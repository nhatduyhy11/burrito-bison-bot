import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from hauntedroom.core.cli import CN_URL, VN_URL, YGG2_URL, prepare_runner


@pytest.fixture(autouse=True)
def isolate_ygg2_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr("hauntedroom.core.cli.YGG2_ENV_FILE", tmp_path / "env.ygg2")
    for name in ("YGG2_PASS", "YGG2_ACCOUNT", "YGG2_TOKEN", "YGG2_TIMESTAMP"):
        monkeypatch.delenv(name, raising=False)


def test_prepare_runner_loads_local_credentials_from_another_directory(tmp_path, monkeypatch):
    (tmp_path / "env.ygg2").write_text(
        "YGG2_PASS='a+b&c${LITERAL}'\n"
        "YGG2_ACCOUNT=1234\n"
        "YGG2_TOKEN='token/='# comment\n"
        "YGG2_TIMESTAMP=0012345678\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("YGG2_ACCOUNT", "override")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    with patch.object(sys, "argv", ["hauntedroom", "--ygg2", "--profile", "pyg"]):
        args, profile = prepare_runner()

    assert parse_qs(args.url.split("?", 1)[1]) == {
        "pass": ["a+b&c${LITERAL}"],
        "account": ["override"],
        "token": ["token/="],
        "timestamp": ["0012345678"],
    }
    assert profile == Path("pyg")


def test_prepare_runner_uses_vn_url_by_default(tmp_path):
    profile = tmp_path / "profile"

    with patch.object(sys, "argv", ["hauntedroom", "--profile", str(profile)]):
        args, _ = prepare_runner()

    assert args.url == VN_URL


def test_prepare_runner_uses_cn_url_with_cn_flag(tmp_path):
    profile = tmp_path / "profile"

    with patch.object(
        sys,
        "argv",
        ["hauntedroom", "--profile", str(profile), "--cn"],
    ):
        args, _ = prepare_runner()

    assert args.url == CN_URL


def test_prepare_runner_uses_ygg2_url_and_separate_profile(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("YGG2_PASS", "a+b&c")
    monkeypatch.setenv("YGG2_ACCOUNT", "1234")
    monkeypatch.setenv("YGG2_TOKEN", "token/=")
    monkeypatch.setenv("YGG2_TIMESTAMP", "0012345678")

    with patch.object(sys, "argv", ["hauntedroom", "--ygg2"]):
        args, profile = prepare_runner()

    entry, query = args.url.split("?", 1)
    assert entry == YGG2_URL
    assert parse_qs(query) == {
        "pass": ["a+b&c"],
        "account": ["1234"],
        "token": ["token/="],
        "timestamp": ["0012345678"],
    }
    assert profile == Path(".tmp/ygg2-profile")
    assert profile.is_dir()


def test_prepare_runner_requires_ygg2_timestamp(monkeypatch, capsys):
    monkeypatch.setenv("YGG2_PASS", "secret")
    monkeypatch.setenv("YGG2_ACCOUNT", "1234")
    monkeypatch.setenv("YGG2_TOKEN", "secret")
    monkeypatch.delenv("YGG2_TIMESTAMP", raising=False)

    with patch.object(sys, "argv", ["hauntedroom", "--ygg2"]), pytest.raises(SystemExit):
        prepare_runner()

    error = capsys.readouterr().err
    assert "requires environment variables: YGG2_TIMESTAMP" in error
    assert "secret" not in error


def test_prepare_runner_keeps_explicit_url_override(tmp_path):
    profile = tmp_path / "profile"
    custom_url = "https://example.test/"

    with patch.object(
        sys,
        "argv",
        ["hauntedroom", "--profile", str(profile), "--cn", "--url", custom_url],
    ):
        args, _ = prepare_runner()

    assert args.url == custom_url
