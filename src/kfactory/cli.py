"""命令行入口：kfactory serve / seed / run。"""

import typer
import uvicorn

from .curriculum import seed_builtin_series
from .pipeline import run_episode_pipeline

app = typer.Typer(no_args_is_help=True, help="DeepCraft · AI 硬核知识合集工坊命令行工具")


@app.command()
def seed():
    """初始化 3 套内置硬核 AI 连载合集大纲（共 42 讲）。"""
    res = seed_builtin_series()
    typer.echo(f"已初始化 {res['series']} 套硬核合集，新增 {res['episodes_added']} 讲大纲。")


@app.command()
def run(
    episode_id: int | None = typer.Option(None, "--episode", "-e", help="合集中的分集编号 ID"),
    topic: str = typer.Option("", "--topic", "-t", help="自定义单集主题"),
    domain: str = typer.Option("强化学习", "--domain", "-d"),
    aspect: str = typer.Option("16:9", "--aspect", "-a", help="视频画幅：16:9 或 9:16"),
    no_video: bool = typer.Option(False, "--no-video", help="只生成科技图解长图文，不渲染动画视频"),
    mock: bool = typer.Option(False, "--mock", help="离线演示模式"),
):
    """制作单集内容（3Blue1Brown 逐帧动画视频 + Jay Alammar 科技图解长图文双出）。"""
    rec = run_episode_pipeline(
        episode_id=episode_id,
        custom_title=topic,
        domain=domain,  # type: ignore[arg-type]
        aspect=aspect,  # type: ignore[arg-type]
        make_cards=True,
        make_video=not no_video,
        mock=mock,
        report=lambda st, msg: typer.echo(f"[{st}] {msg}"),
    )
    typer.echo(f"完成！作品 ID: {rec['id']} · 目录: outputs/{rec['id']}")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="监听地址"),
    port: int = typer.Option(8100, help="监听端口（默认 8100）"),
):
    """启动 AI 硬核知识合集工坊本地 Web 控制台。"""
    typer.echo(f"DeepCraft · AI 硬核知识合集工坊已启动：http://{host}:{port}")
    uvicorn.run("kfactory.web.app:app", host=host, port=port)
