"""Implantação local e reversível do GPF com imagem imutável."""

import argparse
import fcntl
import os
import re
import subprocess
import sys
from pathlib import Path

IMAGE_RE = re.compile(r"ghcr\.io/fcte-unb-eps6/gerente-de-projetos-do-futuro1@sha256:[0-9a-f]{64}")
ROOT = Path(__file__).resolve().parent
SLOTS = {"homologacao": "18081", "producao": "18080"}


def run(*args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(  # noqa: S603 -- comando e opções fixos, digest validado
        args, check=True, capture_output=True, text=True, timeout=240, env=env
    ).stdout.strip()


def compose(slot: str, image: str, *args: str) -> str:
    return run(
        "docker",
        "compose",
        "--env-file",
        "/dev/null",
        "--project-name",
        f"gpf-home-{slot}",
        "--file",
        str(ROOT / "compose.yaml"),
        *args,
        env={**os.environ, "GPF_HOME_IMAGE": image, "GPF_HOME_PORT": SLOTS[slot]},
    )


def previous_image(slot: str, candidate: str) -> str | None:
    container = compose(slot, candidate, "ps", "--all", "--quiet", "api")
    if not container:
        return None
    image, health = run(
        "docker", "inspect", "--format", "{{.Config.Image}} {{.State.Health.Status}}", container
    ).split()
    if not IMAGE_RE.fullmatch(image) or health != "healthy":
        raise RuntimeError("Versão em execução sem digest do GPF ou não saudável; não substituir.")
    return image


def promote(slot: str, image: str) -> None:
    if not IMAGE_RE.fullmatch(image):
        raise ValueError("Informe uma imagem GHCR deste repositório fixada pelo digest SHA-256.")
    # O lock cobre diagnóstico, atualização e rollback dentro deste checkout.
    with (ROOT / f".{slot}.lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old = previous_image(slot, image)
        if old == image:
            print(f"{slot}: versão solicitada já está saudável: {image}")
            return
        compose(slot, image, "pull", "api")
        options = ("up", "-d", "--wait", "--wait-timeout", "75", "--pull", "never", "api")
        try:
            compose(slot, image, *options)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            try:
                if old:
                    compose(slot, old, *options)
                    print(f"{slot}: rollback saudável para {old}", file=sys.stderr)
                else:
                    compose(slot, image, "stop", "api")
                    print(f"{slot}: primeira versão não ficou saudável e foi parada.", file=sys.stderr)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                raise RuntimeError(f"{slot}: recuperação falhou; inspecione apenas o projeto GPF.") from error
            raise
        print(f"{slot}: saudável; nova versão {image}; anterior: {old or 'nenhuma'}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", choices=SLOTS)
    parser.add_argument("image", help="Referência no GHCR com @sha256, conforme a execução Entrega (CD)")
    args = parser.parse_args()
    try:
        promote(args.slot, args.image)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        print(f"Falha: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
