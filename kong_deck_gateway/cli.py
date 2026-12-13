from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from kong_deck_gateway.plugin_change_approval import plugin_change_report


VALID_COLORS = {"blue", "green"}
VALID_RATE_LIMIT_POLICIES = {"local", "cluster", "redis"}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def read_active_color(active_file: Path) -> str:
    try:
        value = active_file.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return "blue"
    return value if value in VALID_COLORS else "blue"


def validate_color(color: str) -> str:
    if color not in VALID_COLORS:
        raise ValueError("target color must be blue or green")
    return color


def deck_template_values(active_color: str, env: dict[str, str] | None = None) -> dict[str, str]:
    source = os.environ if env is None else env
    minute = source.get("KONG_RATE_LIMIT_MINUTE", "60")
    policy = source.get("KONG_RATE_LIMIT_POLICY", "local")
    fault_tolerant = source.get("KONG_RATE_LIMIT_FAULT_TOLERANT", "true").lower()

    if not minute.isdigit() or int(minute) <= 0:
        raise ValueError("KONG_RATE_LIMIT_MINUTE must be a positive integer")
    if policy not in VALID_RATE_LIMIT_POLICIES:
        raise ValueError("KONG_RATE_LIMIT_POLICY must be local, cluster, or redis")
    if fault_tolerant not in {"true", "false"}:
        raise ValueError("KONG_RATE_LIMIT_FAULT_TOLERANT must be true or false")

    return {
        "ACTIVE_COLOR": active_color,
        "RATE_LIMIT_MINUTE": minute,
        "RATE_LIMIT_POLICY": policy,
        "RATE_LIMIT_FAULT_TOLERANT": fault_tolerant,
    }


def render_deck_state_text(template: Path, active_color: str) -> str:
    rendered = template.read_text(encoding="utf-8")
    for key, value in deck_template_values(active_color).items():
        rendered = rendered.replace(f"{{{{{key}}}}}", value)
    return rendered


def render_deck_state(template: Path, output: Path, active_color: str) -> None:
    rendered = render_deck_state_text(template, active_color)
    output.write_text(rendered, encoding="utf-8")


def deck_script(root: Path, action: str) -> Path:
    if action not in {"diff", "sync"}:
        raise ValueError("decK action must be diff or sync")
    return root / f"scripts/deck-{action}.sh"


def compose_command(compose_file: Path, env_file: Path, *args: str) -> list[str]:
    return ["docker", "compose", "-f", str(compose_file), "--env-file", str(env_file), *args]


def promotion_plan(
    *,
    current_color: str,
    target_color: str,
    service: str,
    deck_state: Path,
    run_diff: bool,
    stop_old: bool,
) -> dict[str, str | bool | None]:
    previous_color = None if current_color == target_color else current_color
    return {
        "current_color": current_color,
        "target_color": target_color,
        "previous_color": previous_color,
        "service": service,
        "deck_state": str(deck_state),
        "will_run_diff": run_diff,
        "will_apply_sync": False,
        "will_stop_previous_color": bool(previous_color and stop_old),
    }


def run(command: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def get_container_id(compose_file: Path, env_file: Path, service: str) -> str:
    result = run(compose_command(compose_file, env_file, "ps", "-q", service), capture=True)
    container_id = result.stdout.strip()
    if not container_id:
        raise RuntimeError(f"Could not find {service} container")
    return container_id


def container_health(container_id: str) -> str:
    result = run(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .State}}",
            container_id,
        ],
        capture=True,
    )
    state = json.loads(result.stdout)
    status = state["Status"]
    if status != "running":
        return status
    health = state.get("Health")
    return health["Status"] if health is not None else "running"


def wait_for_ready(container_id: str, service: str, attempts: int, interval: float) -> None:
    validate_health_wait(attempts, interval)
    for _ in range(attempts):
        status = container_health(container_id)
        if status in {"healthy", "running"}:
            return
        if status in {"unhealthy", "exited", "dead", "removing"}:
            run(["docker", "logs", container_id], check=False)
            raise RuntimeError(f"{service} is {status}")
        time.sleep(interval)
    raise TimeoutError(f"{service} did not become ready")


def validate_health_wait(attempts: int, interval: float) -> None:
    if attempts < 1:
        raise ValueError("health attempts must be at least one")
    if interval < 0:
        raise ValueError("health interval must not be negative")


def switch(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else repo_root()
    compose_file = Path(os.environ.get("COMPOSE_FILE", root / "docker-compose.yml"))
    env_file = Path(os.environ.get("ENV_FILE", root / ".env"))
    active_file = Path(os.environ.get("ACTIVE_FILE", root / ".active-color"))
    stop_old = os.environ.get("STOP_OLD_AFTER_SWITCH", "true").lower() == "true"

    target_color = validate_color(args.color)
    validate_health_wait(args.health_attempts, args.health_interval)
    current_color = read_active_color(active_file)
    service = f"sample-api-{target_color}"
    deck_state = root / "deck/kong.yaml"
    render_deck_state_text(root / "deck/kong.yaml.tpl", target_color)
    plan = promotion_plan(
        current_color=current_color,
        target_color=target_color,
        service=service,
        deck_state=deck_state,
        run_diff=not args.skip_diff,
        stop_old=stop_old,
    )

    if args.dry_run:
        if args.plan_json:
            print(json.dumps(plan, indent=2, sort_keys=True))
            return 0
        print(f"Dry run target color: {target_color}")
        print(f"Dry run deck state: {deck_state}")
        print("No containers, decK commands, active-color updates, or deck files were changed")
        return 0

    print(f"Starting {service}")
    run(compose_command(compose_file, env_file, "--profile", target_color, "up", "-d", service))

    container_id = get_container_id(compose_file, env_file, service)
    print(f"Waiting for {service} health check")
    wait_for_ready(container_id, service, args.health_attempts, args.health_interval)

    render_deck_state(root / "deck/kong.yaml.tpl", deck_state, target_color)

    if not args.skip_diff:
        print("Reviewing Kong state with decK diff")
        run([str(deck_script(root, "diff"))])

    print("Applying Kong state with decK")
    run([str(deck_script(root, "sync"))])

    active_file.write_text(f"{target_color}\n", encoding="utf-8")
    print(f"Kong route switched to {target_color}")

    if current_color != target_color and stop_old:
        run(compose_command(compose_file, env_file, "stop", f"sample-api-{current_color}"), check=False)

    return 0


def load_json_object(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("plugin change input must be a JSON object")
    return payload


def check_plugin_change(args: argparse.Namespace) -> int:
    payload = load_json_object(args.input)
    changes = payload.get("changes")
    if not isinstance(changes, list):
        raise ValueError("plugin changes must be a JSON array")
    report = plugin_change_report(
        changes,
        approved_by=payload.get("approved_by"),
        change_ticket=payload.get("change_ticket"),
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["approved"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Kong decK blue/green gateway helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    switch_parser = subparsers.add_parser("switch", help="Switch Kong traffic to a target color")
    switch_parser.add_argument("color", choices=sorted(VALID_COLORS))
    switch_parser.add_argument("--root", help="Repository root. Defaults to the current package root.")
    switch_parser.add_argument("--health-attempts", type=int, default=60)
    switch_parser.add_argument("--health-interval", type=float, default=2.0)
    switch_parser.add_argument(
        "--skip-diff",
        action="store_true",
        help="Skip decK diff and apply sync directly. Intended only for controlled automation.",
    )
    switch_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print the promotion plan without changing containers or deck files.",
    )
    switch_parser.add_argument("--plan-json", action="store_true", help="Print dry-run promotion plan as JSON.")
    switch_parser.set_defaults(func=switch)

    approval_parser = subparsers.add_parser("check-plugin-change", help="Validate protected plugin change approval")
    approval_parser.add_argument("input", type=Path, help="Path to a JSON plugin change request.")
    approval_parser.set_defaults(func=check_plugin_change)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
