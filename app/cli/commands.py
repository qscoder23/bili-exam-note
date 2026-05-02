from __future__ import annotations

import logging
from pathlib import Path

import typer
from rich.console import Console

from app.bilibili.url_parser import parse_bili_url
from app.collection.extractor import extract_manifest
from app.collection.manifest import save_manifest, load_manifest
from app.collection.models import CourseManifest
from app.collection.resolver import resolve_link_type
from app.errors import LLMRequestError, LLMJsonParseError
from app.llm.client import OpenAICompatibleClient
from app.jobs.runner import JobRunner
from app.llm.schemas import StructuredVideoNote
from app.logging import setup_logging
from app.obsidian.vault import VaultManager
from app.obsidian.writer import NoteWriter

app = typer.Typer(name="commands", help="B站课程笔记命令")
console = Console()
logger = logging.getLogger(__name__)


@app.command(name="inspect")
def inspect_url(
    url: str = typer.Argument(..., help="B站视频或合集链接"),
    output: Path = typer.Option(
        ..., "--output", "-o", help="输出 manifest YAML 文件路径"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="详细日志"),
) -> None:
    """解析B站链接，获取视频/合集元信息，生成 CourseManifest YAML。不调用 LLM，不下载音频。"""
    setup_logging(verbose=verbose)

    with console.status(f"[bold green]正在解析链接: {url}[/bold green]"):
        parsed_url = parse_bili_url(url)

    console.print(f"[bold]原始链接:[/bold] {parsed_url.original_url}")
    console.print(f"[bold]BVID:[/bold] {parsed_url.bvid or 'N/A (b23.tv 短链需重定向后解析)'}")

    with console.status(f"[bold green]正在获取视频信息...[/bold green]"):
        link_type = resolve_link_type(url)
        manifest = extract_manifest(parsed_url, link_type)

    console.print(f"[bold]课程标题:[/bold] {manifest.course_title}")
    console.print(f"[bold]UP主:[/bold] {manifest.uploader or '未知'}")
    console.print(f"[bold]视频数:[/bold] {len(manifest.videos)}")
    console.print(f"[bold]章节数:[/bold] {len(manifest.chapters)}")

    # Show chapter breakdown
    for ch in manifest.chapters:
        video_count = len(ch.videos)
        if video_count > 0:
            console.print(f"  [dim]{ch.name}: {video_count} 个视频[/dim]")

    output_path = Path(output)
    save_manifest(manifest, output_path)

    console.print(f"\n[bold green]✓ Manifest 已保存到: {output_path}[/bold green]")
    console.print(f"  下一步: 编辑 {output_path} 填写课程信息，然后运行:")
    console.print(f"  [bold]bili-note run {output_path} --vault PATH[/bold]")


@app.command(name="run")
def run_manifest(
    manifest_path: Path = typer.Argument(
        ..., help="manifest YAML 文件路径"
    ),
    vault: Path = typer.Option(
        ..., "--vault", "-V", help="Obsidian Vault 根目录"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="预览模式：只显示将要创建的文件，不实际写入"
    ),
    skip_existing: bool = typer.Option(
        False, "--skip-existing", help="跳过已存在的笔记文件"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="详细日志"),
) -> None:
    """根据 manifest 文件批量创建 Obsidian 笔记结构。"""
    setup_logging(verbose=verbose)

    # Load manifest
    if not manifest_path.exists():
        console.print(f"[bold red]错误:[/bold red] manifest 文件不存在: {manifest_path}")
        raise typer.Exit(code=1)

    with console.status(f"[bold green]正在加载 manifest: {manifest_path}[/bold green]"):
        manifest = load_manifest(manifest_path)

    console.print(f"[bold]课程:[/bold] {manifest.course_title}")
    console.print(f"[bold]来源:[/bold] {manifest.source_url}")
    console.print(f"[bold]视频数:[/bold] {len(manifest.videos)}")
    console.print(f"[bold]章节数:[/bold] {len(manifest.chapters)}")
    if dry_run:
        console.print("[bold yellow]模式: 预览 (dry-run) — 不会实际写入文件[/bold yellow]")

    # Set up vault
    vault_root = Path(vault)
    vm = VaultManager(vault_root)
    paths = vm.ensure_course_structure(manifest)
    writer = NoteWriter(vm, dry_run=dry_run)

    if dry_run:
        console.print(f"\n[bold]将创建课程文件夹:[/bold] {paths.course_root}")
        console.print(f"  ├── 00_课程总览.md")
        console.print(f"  ├── 01_知识图谱.md")
        console.print(f"  ├── 02_高频考点汇总.md")
        console.print(f"  ├── 03_复习路线.md")
        console.print(f"  ├── 04_错题与易混点.md")
        console.print(f"  ├── 05_闪卡汇总.md")
        console.print(f"  ├── 章节/")
        for ch in manifest.chapters:
            console.print(f"  │   └── {ch.order:02d}_{ch.name}/")
            for v in ch.videos:
                from app.obsidian.filename import video_note_filename
                fname = video_note_filename(order=v.order, title=v.title)
                console.print(f"  │       └── {fname}")
        console.print(f"  ├── 概念/")
        console.print(f"  ├── 思维导图/")
        console.print(f"  └── 原始转写/")
    else:
        # Write overview pages
        console.print("\n[bold]正在生成课程总览页面...[/bold]")
        written = writer.write_overview_pages(paths, manifest)
        for p in written:
            console.print(f"  ✓ {p.relative_to(vault_root)}")

        # Write video notes
        console.print("\n[bold]正在生成视频笔记...[/bold]")
        written_notes = writer.write_all_video_notes(
            manifest, paths, skip_existing=skip_existing
        )
        for p in written_notes:
            console.print(f"  ✓ {p.relative_to(vault_root)}")

        console.print(f"\n[bold green]✓ 完成! 共生成 {len(written) + len(written_notes)} 个文件[/bold green]")
        console.print(f"  用 Obsidian 打开: {paths.course_root}")


@app.command(name="transcript")
def transcript_cmd(
    url: str = typer.Argument(..., help="B站视频链接"),
    output: Path = typer.Option(
        None, "--output", "-o", help="输出 transcript 文件路径"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="详细日志"),
) -> None:
    """获取视频字幕或 ASR 转写。不调用 LLM。"""
    setup_logging(verbose=verbose)

    parsed_url = parse_bili_url(url)
    if not parsed_url.bvid:
        console.print("[bold red]错误:[/bold red] 无法从URL提取 BVID")
        raise typer.Exit(code=1)

    bvid = parsed_url.bvid
    cid = parsed_url.page  # In absence of real CID, use page as cid

    console.print(f"[bold]BVID:[/bold] {bvid}")

    # Fetch page info to get cid
    from app.bilibili.metadata import fetch_video_info
    page_title = ""
    with console.status("[bold green]正在获取视频信息...[/bold green]"):
        info = fetch_video_info(bvid)
        if info.pages:
            target_page = parsed_url.page or 1
            page_info = next(
                (p for p in info.pages if p.page == target_page),
                info.pages[0],
            )
            cid = page_info.cid
            page_title = page_info.title
            console.print(f"[bold]标题:[/bold] {page_title}")
            console.print(f"[bold]CID:[/bold] {cid}")
            console.print(f"[bold]时长:[/bold] {page_info.duration}s")
        else:
            page_title = info.title

    # Try fetching subtitle
    segments = None
    source = None
    try:
        from app.bilibili.subtitle import fetch_subtitle
        with console.status("[bold green]正在获取字幕...[/bold green]"):
            segments, source = fetch_subtitle(bvid, cid)
        console.print(f"[bold green]✓ 字幕获取成功 ({source.value})[/bold green]")
    except Exception as exc:
        console.print(f"[yellow]字幕获取失败: {exc}[/yellow]")
        console.print("[yellow]尝试 ASR 语音识别...[/yellow]")
        try:
            from app.bilibili.downloader import download_audio
            from app.asr.whisper_service import transcribe_audio

            with console.status("[bold green]正在下载音频...[/bold green]"):
                audio_path = download_audio(bvid, cid)
            console.print(f"[dim]音频下载完成: {audio_path}[/dim]")

            with console.status("[bold green]正在语音识别...[/bold green]"):
                segments = transcribe_audio(audio_path)
            from app.bilibili.subtitle import SubtitleSource
            source = SubtitleSource.ASR
            console.print(f"[green]✓ ASR 转写成功，{len(segments)} 段[/green]")

            try:
                audio_path.unlink(missing_ok=True)
            except OSError:
                pass
        except Exception as asr_exc:
            console.print(f"[red]ASR 也失败了: {asr_exc}[/red]")
            raise typer.Exit(code=1)

    if not segments:
        raise typer.Exit(code=1)

    # Clean and chunk
    from app.transcript.cleaner import clean_transcript
    cleaned = clean_transcript(segments)
    console.print(f"[dim]清洗后: {len(cleaned)} 段 (原始 {len(segments)} 段)[/dim]")

    # Write output
    if output:
        output_path = Path(output)
    else:
        output_path = Path(f"{bvid}_transcript.md")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# {page_title}\n\n")
        f.write(f"- BVID: {bvid}\n")
        f.write(f"- CID: {cid}\n")
        f.write(f"- 来源: {source.value if source else 'unknown'}\n")
        f.write(f"- 段数: {len(cleaned)}\n\n")
        f.write("---\n\n")
        for seg in cleaned:
            ts = f"{int(seg.start // 60):02d}:{int(seg.start % 60):02d}"
            f.write(f"**[{ts}]** {seg.text}\n\n")

    console.print(f"\n[bold green]✓ Transcript 已保存到: {output_path}[/bold green]")


@app.command(name="video")
def video_cmd(
    url: str = typer.Argument(..., help="B站视频链接"),
    subject: str = typer.Option(None, "--subject", "-s", help="考试科目，如 408"),
    course: str = typer.Option(None, "--course", "-c", help="课程名称，如 计算机组成原理"),
    vault: Path = typer.Option(
        None, "--vault", "-V", help="Obsidian Vault 根目录"
    ),
    output: Path = typer.Option(
        None, "--output", "-o", help="直接输出到指定 .md 文件"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="只显示将要生成的内容，不调用 LLM"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="详细日志"),
) -> None:
    """处理单个B站视频，获取字幕并调用 LLM 生成考研笔记。"""
    import asyncio
    setup_logging(verbose=verbose)

    # Parse URL
    parsed_url = parse_bili_url(url)
    if not parsed_url.bvid:
        console.print("[bold red]错误:[/bold red] 无法从 URL 提取 BVID")
        raise typer.Exit(code=1)

    bvid = parsed_url.bvid

    # Fetch metadata
    from app.bilibili.metadata import fetch_video_info
    with console.status("[bold green]正在获取视频信息...[/bold green]"):
        info = fetch_video_info(bvid)
        target_page = parsed_url.page or 1
        page_info = next(
            (p for p in info.pages if p.page == target_page),
            info.pages[0],
        )
        cid = page_info.cid

    console.print(f"[bold]标题:[/bold] {page_info.title}")
    console.print(f"[bold]UP主:[/bold] {info.uploader}")
    console.print(f"[bold]时长:[/bold] {page_info.duration}s")

    # Get transcript
    segments = None
    source_str = "unknown"
    try:
        from app.bilibili.subtitle import fetch_subtitle
        with console.status("[bold green]正在获取字幕...[/bold green]"):
            segments, source = fetch_subtitle(bvid, cid)
        source_str = source.value
        console.print(f"[green]✓ 字幕获取成功 ({source_str})，{len(segments)} 段[/green]")
    except Exception as exc:
        console.print(f"[yellow]字幕获取失败: {exc}[/yellow]")
        console.print("[yellow]尝试 ASR 语音识别...[/yellow]")
        try:
            from app.bilibili.downloader import download_audio
            from app.asr.whisper_service import transcribe_audio

            with console.status("[bold green]正在下载音频...[/bold green]"):
                audio_path = download_audio(bvid, cid)
            console.print(f"[dim]音频下载完成: {audio_path}[/dim]")

            with console.status("[bold green]正在语音识别...[/bold green]"):
                segments = transcribe_audio(audio_path)
            source_str = "asr"
            console.print(f"[green]✓ ASR 转写成功，{len(segments)} 段[/green]")

            # Clean up audio file
            try:
                audio_path.unlink(missing_ok=True)
            except OSError:
                pass
        except Exception as asr_exc:
            console.print(f"[red]ASR 也失败了: {asr_exc}[/red]")
            raise typer.Exit(code=1)

    if not segments:
        console.print("[red]未获取到任何字幕或转写内容[/red]")
        raise typer.Exit(code=1)

    # Clean and chunk
    from app.transcript.cleaner import clean_transcript
    from app.transcript.chunker import chunk_transcript
    cleaned = clean_transcript(segments)
    chunks = chunk_transcript(cleaned)
    transcript_text = "\n".join(s.text for s in cleaned)
    console.print(f"[dim]清洗: {len(cleaned)} 段, 切块: {len(chunks)} 块[/dim]")

    if dry_run:
        console.print("\n[bold yellow]预览模式 — 不调用 LLM[/bold yellow]")
        console.print(f"将使用 LLM 处理 {len(chunks)} 个文本块 (~{len(transcript_text)} 字符)")
        console.print("模板输出: 10 段笔记结构 (定位/脉络/概念/考点/易混/导图/背诵/闪卡/时间线/关联)")
        return

    # Call LLM
    console.print("\n[bold]正在调用 LLM 生成笔记...[/bold]")
    try:
        llm = OpenAICompatibleClient()
        console.print(f"[dim]模型: {llm.model}[/dim]")

        if len(chunks) <= 3 and len(transcript_text) < 6000:
            # Short video: single pass
            console.print("[dim]短文本模式：直接生成[/dim]")
            note = asyncio.run(_generate_video_note_direct(llm, transcript_text))
        else:
            # Long video: chunk → summarize → combine
            console.print(f"[dim]长文本模式：分块总结 ({len(chunks)} 块)[/dim]")
            note = asyncio.run(_generate_video_note_chunked(llm, chunks))

        console.print("[green]✓ LLM 笔记生成完成[/green]")

    except LLMRequestError as exc:
        console.print(f"[red]LLM 请求失败: {exc}[/red]")
        raise typer.Exit(code=1)
    except LLMJsonParseError as exc:
        console.print(f"[red]LLM 返回格式异常: {exc}[/red]")
        raise typer.Exit(code=1)

    # Render markdown
    from app.obsidian.templates import render_video_note
    markdown = render_video_note(
        title=note.title or page_info.title,
        course=course or "",
        subject=subject or "",
        collection=info.title,
        chapter="",
        bvid=bvid,
        cid=cid,
        url=parsed_url.normalized_url,
        duration=page_info.duration,
        one_sentence_summary=note.one_sentence_summary,
        knowledge_outline=note.knowledge_outline,
        core_concepts=note.core_concepts,
        exam_points=[ep.model_dump() for ep in note.exam_points],
        confusing_points=[cp.model_dump() for cp in note.confusing_points],
        recitable_summary=note.recitable_summary,
        flashcards=[fc.model_dump() for fc in note.flashcards],
        mermaid_mindmap=note.mermaid_mindmap,
        timeline=[ti.model_dump() for ti in note.timeline],
        related_concepts=note.related_concepts,
    )

    # Write output
    if output:
        output_path = Path(output)
    elif vault:
        from app.obsidian.vault import VaultManager
        from app.obsidian.filename import video_note_filename
        vm = VaultManager(Path(vault))
        course_dir = vm.resolve_course_root(CourseManifest(
            course_title=info.title,
            source_url=parsed_url.normalized_url,
            subject=subject,
            course=course,
        ))
        course_dir.mkdir(parents=True, exist_ok=True)
        filename = video_note_filename(order=page_info.page, title=page_info.title)
        output_path = course_dir / filename
    else:
        from app.obsidian.filename import video_note_filename
        filename = video_note_filename(order=page_info.page, title=page_info.title)
        output_path = Path(filename)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")

    console.print(f"\n[bold green]✓ 笔记已保存到: {output_path}[/bold green]")
    console.print(f"  前 200 字符预览:")
    console.print(f"  [dim]{markdown[markdown.index(chr(10)) + 1:markdown.index(chr(10)) + 200]}...[/dim]")


@app.command(name="batch")
def batch_cmd(
    manifest_path: Path = typer.Argument(
        ..., help="manifest YAML 文件路径"
    ),
    resume: bool = typer.Option(
        False, "--resume", help="从中断处恢复处理"
    ),
    limit: int | None = typer.Option(
        None, "--limit", "-n", help="最多处理 N 个视频"
    ),
    skip_existing: bool = typer.Option(
        False, "--skip-existing", help="跳过已存在输出文件的视频"
    ),
    output_dir: Path = typer.Option(
        None, "--output-dir", "-o", help="输出目录（默认当前目录）"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="详细日志"
    ),
    concurrency: int | None = typer.Option(
        None, "--concurrency", "-c",
        help="最大并发视频数 (默认 3，由 BATCH_CONCURRENCY 环境变量控制)",
    ),
    retry_failed: bool = typer.Option(
        False, "--retry-failed",
        help="仅重新处理状态为 failed 的视频",
    ),
) -> None:
    """批量处理合集 manifest 中的所有视频，生成考研笔记。

    并发处理每个视频：获取字幕 → 清洗 → 分块 → LLM 总结 → 生成笔记。
    支持中断恢复（--resume）、限制数量（--limit）、跳过已存在（--skip-existing）、
    控制并发数（--concurrency）、仅重试失败（--retry-failed）。
    """
    import asyncio

    setup_logging(verbose=verbose)

    if not manifest_path.exists():
        console.print(
            f"[bold red]错误:[/bold red] manifest 文件不存在: {manifest_path}"
        )
        raise typer.Exit(code=1)

    console.print(f"[bold]Manifest:[/bold] {manifest_path}")
    if resume:
        console.print("[bold yellow]模式: 恢复 (--resume)[/bold yellow]")
    if limit is not None:
        console.print(f"[bold]限制:[/bold] 最多处理 {limit} 个视频")
    if skip_existing:
        console.print("[bold]跳过:[/bold] 已存在输出文件的视频")
    if concurrency is not None:
        console.print(f"[bold]并发数:[/bold] {concurrency}")
    else:
        from app.config import settings
        console.print(f"[bold]并发数:[/bold] {settings.batch_concurrency} (默认)")
    if retry_failed:
        console.print("[bold yellow]模式: 仅重试失败视频 (--retry-failed)[/bold yellow]")

    runner = JobRunner(
        manifest_path=manifest_path,
        resume=resume,
        limit=limit,
        skip_existing=skip_existing,
        output_dir=output_dir,
        concurrency=concurrency,
        retry_failed=retry_failed,
    )

    console.print("[bold green]开始批量处理...[/bold green]")
    asyncio.run(runner.run())


async def _generate_video_note_chunked(llm: OpenAICompatibleClient, chunks) -> StructuredVideoNote:
    from app.llm.summarizer import summarize_chunks, ChunkSummary, generate_video_note
    summaries: list[ChunkSummary] = await summarize_chunks(llm, chunks)
    return await generate_video_note(llm, summaries)


async def _generate_video_note_direct(llm: OpenAICompatibleClient, text: str) -> StructuredVideoNote:
    from app.llm.summarizer import generate_video_note_direct
    return await generate_video_note_direct(llm, text)
