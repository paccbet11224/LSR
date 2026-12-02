import asyncio
import io
import logging
import sys
from types import SimpleNamespace

from lsr import AgentRuntime, RunStatus
from lsr.channels import cli
from lsr.channels.dashboard import (
    DashboardSnapshot,
    TaskView,
    TerminalSurface,
    cell_width,
    console_logs,
)
from lsr.errors import ProviderError
from lsr.models import IncomingMessage, LLMResponse, Run, Session
from lsr.providers.mock import MockProvider

from .helpers import call, status


async def test_live_cli_shows_model_spawned_parallel_work_and_delivers_answers(
    settings, monkeypatch
):
    settings.runtime.max_concurrent_runs = 4
    settings.runtime.max_concurrent_llm_calls = 4
    release = asyncio.Event()
    parallel_seen, final_seen, completed_seen = asyncio.Event(), asyncio.Event(), asyncio.Event()
    frames = []
    scripted = MockProvider()

    async def respond(request):
        if request.metadata["objective"].startswith("DEMO_RESEARCH_"):
            await release.wait()
        return scripted.demo(request)

    runtime = AgentRuntime(settings, provider=MockProvider(responder=respond))
    stream = io.StringIO()

    class ObservedSurface(TerminalSurface):
        def show(self, snapshot):
            frames.append(snapshot)
            active = [t for t in snapshot.tasks if t.run and t.run.status == RunStatus.RUNNING]
            if sum(t.llm_active for t in active) == 3 and any(
                t.waiting_for for t in snapshot.tasks
            ):
                parallel_seen.set()
            if len(snapshot.tasks) >= 4 and all(
                t.run is None or t.run.status == RunStatus.SUCCEEDED for t in snapshot.tasks
            ):
                completed_seen.set()
            super().show(snapshot)

        def write(self, value):
            if "Mock 综合报告" in value:
                final_seen.set()
            super().write(value)

    channel = cli.CLIChannel()
    channel.surface = ObservedSurface(stream, live=True)
    inputs = asyncio.Queue()
    inputs.put_nowait(IncomingMessage(content="DEMO_PARALLEL"))
    channel.receive = inputs.get
    monkeypatch.setattr(cli, "CLIChannel", lambda **kwargs: channel)
    monkeypatch.setattr(cli, "AgentRuntime", lambda _settings: runtime)
    options = SimpleNamespace(config=None, mock=True, demo=None, message=None)
    task = asyncio.create_task(cli.run_cli(options, settings=settings))
    try:
        async with asyncio.timeout(6):
            await parallel_seen.wait()
            snapshot = frames[-1]
            children = [t for t in snapshot.tasks if t.session.parent_session_id]
            assert len(children) == 3
            assert {t.session.title for t in children} == {
                "Research SQLite",
                "Research asyncio",
                "Research Skills",
            }
            tree = "\n".join(snapshot.render(height=None))
            assert "模型请求 3" in tree and "等待 1" in tree
            assert "职责：DEMO_RESEARCH_SQLite" in tree and "└─" in tree
            assert all(
                t.session.parent_session_id in {p.session.id for p in snapshot.tasks}
                for t in children
            )
            release.set()
            await final_seen.wait()
            await completed_seen.wait()
            await inputs.put(IncomingMessage(content="/tasks"))
            await inputs.put(IncomingMessage(content="/exit"))
            await task
        assert "已完成" in stream.getvalue()
        assert "Run " in stream.getvalue()  # /tasks expands full IDs and duties.
        assert stream.getvalue().count("Mock 综合报告") == 1
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_model_counter_excludes_runs_waiting_for_provider_capacity_and_queued_runs(settings):
    settings.runtime.max_concurrent_llm_calls = 1
    release, entered = asyncio.Event(), asyncio.Event()

    async def respond(request):
        entered.set()
        await release.wait()
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        sessions = [await app.create_session(f"job {i}") for i in range(3)]
        runs = [await app.send(s.id, "go") for s in sessions]
        queued = await app.send(sessions[0].id, "later")
        await entered.wait()
        for run in runs:
            await status(app, run.id, {RunStatus.RUNNING})
        snapshot = await DashboardSnapshot.load(app.store, app.agent.id)
        owner = next(t for t in snapshot.tasks if t.session.id == sessions[0].id)
        assert owner.run.id == runs[0].id and owner.queued == 1
        header = snapshot.render(height=None)[0]
        assert "运行中 3" in header and "模型请求 1" in header and "排队 1" in header
        assert not (await DashboardSnapshot.load(app.store, "different-agent")).tasks
        release.set()
        await app.wait([r.id for r in runs] + [queued.id], timeout=3)
        final = await DashboardSnapshot.load(app.store, app.agent.id)
        assert all(t.run.status == RunStatus.SUCCEEDED for t in final.tasks)
        assert not any(t.llm_active for t in final.tasks)


async def test_dashboard_tracks_suspend_resume_cancel_and_failure(settings):
    release, entered = asyncio.Event(), asyncio.Event()

    async def respond(request):
        if request.metadata["objective"] == "failure":
            raise ProviderError("test failure")
        if not any(m["role"] == "tool" for m in request.messages):
            entered.set()
            await release.wait()
            return call("file_exists", path="x")
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        session = await app.create_session("pause")
        run = await app.send(session.id, "go")
        await entered.wait()
        await app.coordinator.suspend(run.id)
        release.set()
        await status(app, run.id, {RunStatus.SUSPENDED})
        snapshot = await DashboardSnapshot.load(app.store, app.agent.id)
        assert "已暂停" in snapshot.tasks[0].state
        if run.id in app.coordinator.tasks:
            await app.coordinator.tasks[run.id]
        await app.coordinator.resume(run.id)
        await app.wait([run.id], timeout=3)
        assert "已完成" in (await DashboardSnapshot.load(app.store, app.agent.id)).tasks[0].state
        release.clear()
        entered.clear()
        cancel_session = await app.create_session("cancel")
        cancel_run = await app.send(cancel_session.id, "go")
        await entered.wait()
        await app.coordinator.cancel(cancel_run.id)
        failed_session = await app.create_session("failure")
        failed_run = await app.send(failed_session.id, "go")
        await app.wait([failed_run.id], timeout=3)
        snapshot = await DashboardSnapshot.load(app.store, app.agent.id)
        states = {t.session.objective: t.state for t in snapshot.tasks}
        assert "已取消" in states["cancel"] and "失败" in states["failure"]
        assert "模型请求 0" in snapshot.render(height=None)[0]


def sample_task(title, *, parent=None, state=RunStatus.RUNNING, objective="职责" * 40):
    session = Session(agent_id="agent", title=title, objective=objective, parent_session_id=parent)
    return TaskView(
        session,
        Run(
            session_id=session.id,
            input_message_id="input",
            model="mock",
            deadline_at=9999999999,
            status=state,
        ),
    )


def test_small_terminal_keeps_running_siblings_and_sanitizes_model_text():
    parent = sample_task("parent", state=RunStatus.WAITING)
    left = sample_task("left", parent=parent.session.id)
    finished = sample_task("old", parent=left.session.id, state=RunStatus.SUCCEEDED)
    right = sample_task(
        "right\x1b[2J\r\n", parent=parent.session.id, objective="CJK职责\x1b[31m" * 30
    )
    snapshot = DashboardSnapshot([parent, left, finished, right])
    lines = snapshot.render(width=45, height=9)  # Three visible Sessions.
    text = "\n".join(lines)
    assert "left" in text and "right" in text and "old" not in text
    assert "另有 1" in text and "\x1b" not in text and "\r" not in text
    assert all(cell_width(line) <= 45 for line in lines)
    assert len(lines) <= 9
    expanded = "\n".join(snapshot.render(height=None))
    assert (
        finished.session.id in expanded and right.session.objective.replace("\x1b", " ") in expanded
    )


def test_live_surface_keeps_unsubmitted_chinese_input_across_refreshes_and_answers():
    stream = io.StringIO()
    surface = TerminalSurface(stream, live=True)
    surface.size = lambda: (55, 11)
    task = sample_task("模型发现的任务")
    surface.show(DashboardSnapshot([task]))
    surface.begin_input()
    draft = "补充需求😀：" + "中文" * 40
    surface.update_input(draft)
    task.run.status = RunStatus.WAITING
    surface.show(DashboardSnapshot([task]))
    surface.write("最终回答\n第二行")
    assert surface.prompt == draft
    assert stream.getvalue().endswith("中文")
    before = len(stream.getvalue())
    surface.show(DashboardSnapshot([task]))
    assert len(stream.getvalue()) == before  # No redraw for unchanged frames.
    surface.end_input(draft)
    surface.close()
    assert surface.prompt is None and surface.painted_lines == 0
    assert "最终回答\n第二行" in stream.getvalue()


async def test_console_input_keeps_unicode_draft_while_background_panel_refreshes(monkeypatch):
    keys = ["新"] * 300 + ["需", "\ud83d", "\ude00", "\b", "求", "\r"]
    channel = cli.CLIChannel()
    channel.surface = TerminalSurface(io.StringIO(), live=True)
    channel.surface.begin_input()
    monkeypatch.setitem(
        sys.modules, "msvcrt", SimpleNamespace(kbhit=lambda: bool(keys), getwch=lambda: keys.pop(0))
    )
    reader = asyncio.create_task(channel.read_windows_console())
    await asyncio.sleep(0)
    assert channel.surface.prompt == "新" * 256
    channel.surface.show(DashboardSnapshot([sample_task("后台刚创建的任务")]))
    assert await reader == "新" * 300 + "需求\n"
    assert channel.surface.prompt is None


def test_non_tty_fallback_emits_readable_changes_without_ansi():
    stream = io.StringIO()
    surface = TerminalSurface(stream, live=False)
    task = sample_task("offline terminal")
    surface.show(DashboardSnapshot([task]))
    surface.begin_input()
    surface.update_input("补充")
    task.run.status = RunStatus.SUCCEEDED
    surface.show(DashboardSnapshot([task]))
    surface.write("answer")
    surface.close()
    assert "运行中" in stream.getvalue() and "已完成" in stream.getvalue()
    assert "\x1b" not in stream.getvalue() and "answer\n> 补充" in stream.getvalue()


def test_console_logging_retains_prompt_and_restores_existing_handlers():
    stream = io.StringIO()
    surface = TerminalSurface(stream, live=True)
    surface.begin_input()
    surface.update_input("草稿")
    handler = logging.StreamHandler(sys.stderr)
    root = logging.getLogger()
    root.addHandler(handler)
    try:
        with console_logs(surface):
            handler.handle(logging.LogRecord("test", logging.WARNING, "", 0, "运行提示", (), None))
            assert surface.prompt == "草稿" and "运行提示" in stream.getvalue()
            assert stream.getvalue().endswith("> 草稿")
        assert handler.stream is sys.stderr
    finally:
        root.removeHandler(handler)
