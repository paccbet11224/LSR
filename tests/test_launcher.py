"""Local setup lifecycle, actual DPAPI roundtrip, and mocked real HTTP protocol probes."""

import asyncio
import json
import os
import tomllib

import httpx
import pytest

from lsr.config import Settings
from lsr.connection_check import verify_connection
from lsr.credentials import CredentialError, CredentialStore
from lsr.errors import ValidationError
from lsr.launcher import (
    GUIDE_MODEL,
    GUIDE_URL,
    KEY_ENVIRONMENT,
    default_settings,
    normalize_base_url,
    process_credential,
    run_launcher,
    save_config,
)
from lsr.providers.openai_compatible import OpenAICompatibleProvider

FAKE_KEY = "test-key-not-a-real-api-credential"


class MemoryCredentials:
    """Test double only; production encryption is tested separately against Windows DPAPI."""

    supported = True

    def __init__(self, path=None, values=None):
        self.path = path
        self.values = values if values is not None else {}

    def for_file(self, path):
        return MemoryCredentials(path, self.values)

    def load(self):
        return self.values.get(str(self.path))

    def save(self, secret):
        self.values[str(self.path)] = secret


class FakeUI:
    def __init__(self, key=FAKE_KEY, actions=None):
        self.key = key
        self.actions = list(actions or ["q"])
        self.messages = []
        self.collections = 0

    def show(self, message):
        self.messages.append(message)

    def collect(self, settings, previous_secret):
        self.collections += 1
        return settings.model_copy(deep=True), self.key

    def failure_action(self):
        return self.actions.pop(0)


def probe_factory(requests, *, failure_status=None, failure_stage=None, error_code=None):
    def endpoint(request):
        assert request.headers["Authorization"] == "Bearer " + FAKE_KEY
        data = json.loads(request.content)
        requests.append(data)
        if failure_status:
            return httpx.Response(
                failure_status,
                json={"error": {"code": error_code or "server-error", "message": FAKE_KEY}},
            )
        if len(requests) % 3 == 1:
            content = "LSR_CONNECTION_OK"
            message = {"role": "assistant", "content": content}
            finish = "stop"
        elif len(requests) % 3 == 2:
            nonce = data["tools"][0]["function"]["parameters"]["properties"]["nonce"]["enum"][0]
            if failure_stage == "tools":
                return httpx.Response(
                    200,
                    json={
                        "choices": [
                            {"message": {"content": "I cannot call tools"}, "finish_reason": "stop"}
                        ]
                    },
                )
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "probe-call",
                        "type": "function",
                        "function": {
                            "name": "lsr_connection_probe",
                            "arguments": json.dumps({"nonce": nonce}),
                        },
                    }
                ],
            }
            finish = "tool_calls"
        else:
            assert data["messages"][-1]["role"] == "tool"
            assert data["messages"][-1]["tool_call_id"] == "probe-call"
            assert data["messages"][-2]["tool_calls"][0]["id"] == "probe-call"
            message = {
                "role": "assistant",
                "content": "LSR_TOOL_OK" if failure_stage != "result" else "wrong",
            }
            finish = "stop"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": message, "finish_reason": finish}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13},
            },
        )

    def factory(config):
        assert config.max_retries == 0
        client = httpx.AsyncClient(
            base_url=config.base_url.rstrip("/") + "/",
            headers={"Authorization": "Bearer " + os.environ[config.api_key_env]},
            transport=httpx.MockTransport(endpoint),
        )
        return OpenAICompatibleProvider(config, client=client)

    return factory


def validator(factory):
    def invoke(settings, progress):
        return asyncio.run(verify_connection(settings, provider_factory=factory, progress=progress))

    return invoke


async def test_three_real_protocol_probes_use_guide_parameters_and_no_side_effects(tmp_path):
    requests = []
    settings = default_settings(tmp_path)
    with process_credential(FAKE_KEY):
        report = await verify_connection(settings, provider_factory=probe_factory(requests))
    assert report.success and report.calls == 3 and report.stage == "tool_result"
    assert report.input_tokens == 30 and report.output_tokens == 9
    assert all(r["model"] == GUIDE_MODEL and "max_tokens" in r for r in requests)
    assert all("max_completion_tokens" not in r for r in requests)
    assert not settings.storage.database_path.exists()


@pytest.mark.parametrize(
    "status,code,expected",
    [
        (401, None, "密钥"),
        (403, "INSUFFICIENT_BALANCE", "余额"),
        (403, None, "分组"),
        (404, None, "模型"),
        (429, None, "限流"),
        (400, None, "参数"),
    ],
)
async def test_failed_probes_report_actionable_diagnostics_without_secrets(
    tmp_path, status, code, expected
):
    requests = []
    with process_credential(FAKE_KEY):
        report = await verify_connection(
            default_settings(tmp_path),
            provider_factory=probe_factory(requests, failure_status=status, error_code=code),
        )
    assert not report.success and report.calls == 1 and report.status_code == status
    assert expected in report.message and FAKE_KEY not in report.model_dump_json()


@pytest.mark.parametrize("stage,calls", [("tools", 2), ("result", 3)])
async def test_incomplete_tool_protocol_fails_readiness(tmp_path, stage, calls):
    with process_credential(FAKE_KEY):
        report = await verify_connection(
            default_settings(tmp_path), provider_factory=probe_factory([], failure_stage=stage)
        )
    assert not report.success and report.calls == calls


def test_wizard_only_launches_after_three_successful_checks_and_reuses_config(
    tmp_path, monkeypatch
):
    requests, launches = [], []
    ui, credentials = FakeUI(), MemoryCredentials()
    monkeypatch.setenv(KEY_ENVIRONMENT, "previous-value")
    monkeypatch.setenv("LSR_BASE_URL", "https://unrelated.invalid/v1")
    monkeypatch.setenv("LSR_MODEL", "unrelated-model")

    def launch(settings):
        assert len(requests) in {3, 6}
        assert settings.llm.provider == "openai" and settings.llm.base_url == GUIDE_URL
        assert os.environ[KEY_ENVIRONMENT] == FAKE_KEY
        launches.append(settings)
        return 0

    check = validator(probe_factory(requests))
    assert (
        run_launcher(tmp_path, ui=ui, credentials=credentials, validator=check, launch=launch) == 0
    )
    assert len(launches) == 1 and ui.collections == 1
    contents = (tmp_path / ".lsr/launcher/config.toml").read_text("utf-8")
    settings = Settings.model_validate(tomllib.loads(contents))
    assert settings.llm.model == GUIDE_MODEL and settings.llm.output_token_parameter == "max_tokens"
    assert FAKE_KEY not in contents
    assert (
        run_launcher(tmp_path, ui=ui, credentials=credentials, validator=check, launch=launch) == 0
    )
    assert len(launches) == 2 and ui.collections == 1
    assert os.environ[KEY_ENVIRONMENT] == "previous-value"
    assert FAKE_KEY not in "\n".join(ui.messages)
    assert FAKE_KEY not in (tmp_path / ".lsr/launcher/validation.json").read_text("utf-8")
    assert settings.storage.database_path != tmp_path / ".lsr/state.sqlite3"


def test_failed_validation_never_saves_credentials_or_starts_runtime(tmp_path):
    launches, requests = [], []
    credentials = MemoryCredentials()
    result = run_launcher(
        tmp_path,
        ui=FakeUI(),
        credentials=credentials,
        validator=validator(probe_factory(requests, failure_status=401)),
        launch=lambda config: launches.append(config),
    )
    assert result == 1 and not launches and not credentials.values
    assert not (tmp_path / ".lsr/launcher/config.toml").exists()
    assert not (tmp_path / ".lsr/real/state.sqlite3").exists()
    assert len(requests) == 1


def test_verify_only_does_not_launch_and_configure_forces_local_reentry(tmp_path):
    ui, credentials = FakeUI(), MemoryCredentials()
    requests = []

    def forbidden(settings):
        pytest.fail("verify-only started the runtime")

    check = validator(probe_factory(requests))
    assert (
        run_launcher(
            tmp_path,
            verify_only=True,
            ui=ui,
            credentials=credentials,
            validator=check,
            launch=forbidden,
        )
        == 0
    )
    assert (
        run_launcher(
            tmp_path,
            configure=True,
            verify_only=True,
            ui=ui,
            credentials=credentials,
            validator=check,
            launch=forbidden,
        )
        == 0
    )
    assert ui.collections == 2 and len(requests) == 6


def test_failed_config_commit_keeps_old_credential_pointer(tmp_path, monkeypatch):
    import lsr.launcher as launcher

    ui, credentials = FakeUI(), MemoryCredentials()
    check = validator(probe_factory([]))
    run_launcher(tmp_path, verify_only=True, ui=ui, credentials=credentials, validator=check)
    config_path = tmp_path / ".lsr/launcher/config.toml"
    previous = config_path.read_bytes()

    def fail(*args, **kwargs):
        raise OSError("simulated disk error")

    monkeypatch.setattr(launcher, "save_config", fail)
    with pytest.raises(OSError):
        run_launcher(
            tmp_path,
            configure=True,
            verify_only=True,
            ui=ui,
            credentials=credentials,
            validator=check,
        )
    assert config_path.read_bytes() == previous


@pytest.mark.parametrize(
    "value,expected",
    [
        ("https://api.lynwe.com/v1/", GUIDE_URL),
        ("https://api.lynwe.com/v1/chat/completions", GUIDE_URL),
        ("http://localhost:8000/v1", "http://localhost:8000/v1"),
    ],
)
def test_base_url_normalization(value, expected):
    assert normalize_base_url(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://remote.invalid/v1",
        "https://host/v1?key=private",
        "https://user:password@host/v1",
        "not a URL",
        "https://host\\evil/v1",
    ],
)
def test_invalid_or_secret_bearing_urls_are_rejected(value):
    with pytest.raises(ValidationError):
        normalize_base_url(value)


def test_generated_toml_roundtrips_paths_and_policy(tmp_path):
    settings = default_settings(tmp_path / "folder with spaces")
    settings.agent.policy = {"allowed_models": ["a", "b"], "nested": {"flag": True}}
    path = tmp_path / "config.toml"
    save_config(path, settings)
    restored = Settings.model_validate(tomllib.loads(path.read_text("utf-8")))
    assert restored == settings


@pytest.mark.skipif(os.name != "nt", reason="Windows current-user DPAPI integration")
def test_windows_dpapi_encrypts_roundtrip_and_rejects_corruption(tmp_path):
    path = tmp_path / "secret.dpapi"
    credentials = CredentialStore(path)
    credentials.save(FAKE_KEY)
    assert FAKE_KEY.encode() not in path.read_bytes()
    assert credentials.load() == FAKE_KEY
    path.write_bytes(b"invalid ciphertext")
    with pytest.raises(CredentialError):
        credentials.load()
