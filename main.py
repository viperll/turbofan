from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path

from aviation_engine_agent import AgentSettings, AviationEngineAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Aviation Engine Agent")
    parser.add_argument("--config", default="agent_config.json", help="Path to config file")

    subparsers = parser.add_subparsers(dest="command", required=True)

    build_index = subparsers.add_parser("build-index", help="Build the local PDF index")
    build_index.add_argument("--force", action="store_true", help="Rebuild existing PDF indexes")
    build_index.add_argument("--max-pages-per-pdf", type=int, help="Maximum pages to process for each PDF")
    build_index.add_argument("--pdf-limit", type=int, help="Only process the first N PDFs")
    build_index.add_argument("--match", help="Only process PDFs whose filename contains the keyword")
    build_index.add_argument(
        "--pdf-name",
        action="append",
        dest="pdf_names",
        help="Specific PDF file name to process; may be passed multiple times",
    )

    expand = subparsers.add_parser("expand", help="Show the normalized engineering question")
    expand.add_argument("question", help="Original user question")

    ask = subparsers.add_parser("ask", help="Run one complete QA turn")
    ask.add_argument("question", help="Original user question")
    ask.add_argument("--conversation-summary", default="", help="Conversation summary")
    ask.add_argument("--conversation-id", default="", help="Conversation ID for memory continuity")
    ask.add_argument("--no-memory", action="store_true", help="Disable session memory retrieval and write-back")
    ask.add_argument("--local-only", action="store_true", help="Disable external literature retrieval")
    ask.add_argument("--no-priors", action="store_true", help="Disable engineering-prior reasoning")
    ask.add_argument("--json", action="store_true", help="Print JSON output")

    chat = subparsers.add_parser("chat", help="Start interactive mode")
    chat.add_argument("--conversation-summary", default="", help="Initial conversation summary")
    chat.add_argument("--conversation-id", default="", help="Conversation ID")
    chat.add_argument("--no-memory", action="store_true", help="Disable session memory")
    chat.add_argument("--local-only", action="store_true", help="Disable external literature retrieval")
    chat.add_argument("--no-priors", action="store_true", help="Disable engineering priors")

    web = subparsers.add_parser("web", help="Start the local web UI")
    web.add_argument("--host", default="127.0.0.1", help="Bind host")
    web.add_argument("--port", type=int, default=8000, help="Bind port")

    subparsers.add_parser("inspect-config", help="Print current configuration")
    return parser


def print_run_result(result, *, as_json: bool) -> None:
    if as_json:
        payload = {
            "conversation_id": result.conversation_id,
            "memory_written": result.memory_written,
            "normalized_question": result.normalized_question.to_dict(),
            "evidence": [item.to_dict() for item in result.evidence],
            "context_envelope": result.context_envelope.to_dict(),
            "answer": result.answer,
            "llm_used": result.llm_used,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(f"Conversation ID: {result.conversation_id}")
    print("Completed task:")
    print(_console_safe(result.normalized_question.completed_question))
    print()
    print("Evidence:")
    if not result.evidence:
        print("- No evidence retrieved")
    for item in result.evidence:
        source_kind = str((item.chunk.metadata or {}).get("source_kind", "local_pdf"))
        print(
            f"- [{source_kind}] [{item.chunk.source_title} p.{item.chunk.page_start}] "
            f"(score={item.score:.3f}, {item.chunk.extraction_method})"
        )
    print()
    print("Answer:")
    print(_console_safe(result.answer))


def _console_safe(text: str) -> str:
    encoding = sys.stdout.encoding or "utf-8"
    return text.encode(encoding, errors="replace").decode(encoding, errors="replace")


def run_chat(
    agent: AviationEngineAgent,
    *,
    initial_summary: str,
    conversation_id: str,
    enable_memory: bool,
    enable_external_references: bool,
    enable_engineering_priors: bool,
) -> None:
    print("Interactive aviation-engineering mode. Type `exit` to quit.")
    conversation_summary = initial_summary
    active_conversation_id = conversation_id
    while True:
        question = input("\nYou> ").strip()
        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            break
        result = agent.ask(
            question,
            conversation_summary=conversation_summary,
            conversation_id=active_conversation_id,
            enable_memory=enable_memory,
            enable_external_references=enable_external_references,
            enable_engineering_priors=enable_engineering_priors,
        )
        active_conversation_id = result.conversation_id
        print(f"\nAgent>\n{result.answer}")
        if conversation_summary:
            conversation_summary = f"{conversation_summary} | User: {question}"
        else:
            conversation_summary = f"User: {question}"


def _resolve_bind_host(host: str) -> str:
    if host == "localhost":
        return "127.0.0.1"
    if host == "0.0.0.0":
        return "0.0.0.0"
    return host


def _find_available_port(host: str, requested_port: int, max_attempts: int = 20) -> int:
    bind_host = _resolve_bind_host(host)
    for candidate in range(requested_port, requested_port + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((bind_host, candidate))
            except OSError:
                continue
        return candidate
    raise RuntimeError(
        f"No available port found in range {requested_port}-{requested_port + max_attempts - 1}."
    )


def run_web(settings: AgentSettings, host: str, port: int) -> None:
    import uvicorn

    from aviation_engine_agent.webapp import create_app

    app = create_app(settings)
    selected_port = _find_available_port(host, port)
    if selected_port != port:
        print(f"Port {port} is busy, switched to {selected_port}.")
    print(f"Open: http://{host}:{selected_port}")
    uvicorn.run(app, host=host, port=selected_port)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    settings = AgentSettings.load(args.config)
    agent = AviationEngineAgent(settings)

    if args.command == "build-index":
        manifest = agent.build_index(
            force=args.force,
            max_pages_per_pdf=args.max_pages_per_pdf,
            pdf_limit=args.pdf_limit,
            match=args.match,
            include_pdfs=args.pdf_names,
        )
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        return

    if args.command == "expand":
        normalized = agent.expander.expand(args.question)
        print(json.dumps(normalized.to_dict(), ensure_ascii=False, indent=2))
        return

    if args.command == "ask":
        result = agent.ask(
            args.question,
            conversation_summary=args.conversation_summary,
            conversation_id=args.conversation_id,
            enable_memory=not args.no_memory,
            enable_external_references=not args.local_only,
            enable_engineering_priors=not args.no_priors,
        )
        print_run_result(result, as_json=args.json)
        return

    if args.command == "chat":
        run_chat(
            agent,
            initial_summary=args.conversation_summary,
            conversation_id=args.conversation_id,
            enable_memory=not args.no_memory,
            enable_external_references=not args.local_only,
            enable_engineering_priors=not args.no_priors,
        )
        return

    if args.command == "web":
        run_web(settings, args.host, args.port)
        return

    if args.command == "inspect-config":
        payload = settings.to_dict()
        payload["config_path"] = str(Path(args.config).resolve())
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return


if __name__ == "__main__":
    main()
