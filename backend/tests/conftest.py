import os
import re
import shutil
import signal
import socket
import subprocess
import time
from pathlib import Path

import pytest

EMULATOR_HOST = "localhost"
EMULATOR_PORT = 8086
EMULATOR_PROJECT = "llm-eval-webhook-hub-test"


def _find_gcloud() -> str | None:
    found = shutil.which("gcloud")
    if found:
        return found
    candidate = Path.home() / "google-cloud-sdk" / "bin" / "gcloud"
    return str(candidate) if candidate.exists() else None


def _java_major_version(java_executable: str) -> int | None:
    try:
        result = subprocess.run([java_executable, "-version"], capture_output=True, text=True, timeout=10)
    except OSError:
        return None
    match = re.search(r'version "(\d+)', result.stderr or result.stdout)
    return int(match.group(1)) if match else None


def _find_java25_plus_bin_dir() -> Path | None:
    """O emulador do Firestore exige um JRE 25+; procura um no PATH e, senão, nos
    candidatos do SDKMAN (sem mudar a versão padrão do sistema)."""
    system_java = shutil.which("java")
    if system_java and (_java_major_version(system_java) or 0) >= 25:
        return Path(system_java).parent

    sdkman_java_dir = Path.home() / ".sdkman" / "candidates" / "java"
    if not sdkman_java_dir.is_dir():
        return None

    best: tuple[int, Path] | None = None
    for entry in sdkman_java_dir.iterdir():
        if entry.name == "current" or not entry.is_dir():
            continue
        candidate_java = entry / "bin" / "java"
        if not candidate_java.exists():
            continue
        major = _java_major_version(str(candidate_java))
        if major is not None and major >= 25 and (best is None or major > best[0]):
            best = (major, entry / "bin")
    return best[1] if best else None


def _wait_for_port(host: str, port: int, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    last_error: OSError | None = None
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1):
                return
        except OSError as error:
            last_error = error
            time.sleep(0.5)
    raise RuntimeError(f"Emulador do Firestore não respondeu em {host}:{port}") from last_error


@pytest.fixture(scope="session")
def firestore_emulator():
    """Sobe o emulador oficial do Firestore (via gcloud) pra sessão de testes.

    Decisão da etapa 4.2: usar o emulador de verdade em vez de mockar a lib —
    sem credenciais reais, só o endpoint local exposto em
    FIRESTORE_EMULATOR_HOST. Pula (em vez de falhar) os testes que dependem
    disso quando o gcloud ou um JRE 25+ não estão disponíveis no ambiente —
    por exemplo, antes do runner de CI instalar essas dependências (etapa 7).
    """
    gcloud = _find_gcloud()
    if gcloud is None:
        pytest.skip("gcloud não encontrado — necessário pra subir o emulador do Firestore")

    java_bin_dir = _find_java25_plus_bin_dir()
    if java_bin_dir is None:
        pytest.skip("Nenhum JRE 25+ encontrado — exigido pelo emulador do Firestore")

    env = os.environ.copy()
    env["PATH"] = f"{java_bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["JAVA_HOME"] = str(java_bin_dir.parent)

    process = subprocess.Popen(
        [gcloud, "emulators", "firestore", "start", f"--host-port={EMULATOR_HOST}:{EMULATOR_PORT}"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        _wait_for_port(EMULATOR_HOST, EMULATOR_PORT, timeout=30)
    except Exception:
        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        process.wait(timeout=10)
        raise

    previous_env_value = os.environ.get("FIRESTORE_EMULATOR_HOST")
    os.environ["FIRESTORE_EMULATOR_HOST"] = f"{EMULATOR_HOST}:{EMULATOR_PORT}"
    try:
        yield f"{EMULATOR_HOST}:{EMULATOR_PORT}"
    finally:
        if previous_env_value is None:
            del os.environ["FIRESTORE_EMULATOR_HOST"]
        else:
            os.environ["FIRESTORE_EMULATOR_HOST"] = previous_env_value

        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)


@pytest.fixture
def firestore_repository(firestore_emulator):
    """FirestoreEvaluationRepository ligado ao emulador, com a coleção limpa
    antes e depois de cada teste (emulador persiste dados pra sessão toda)."""
    from google.cloud import firestore

    from app.repositories.firestore_evaluation_repository import FirestoreEvaluationRepository

    client = firestore.Client(project=EMULATOR_PROJECT)
    collection_name = "evaluations"

    def _clear() -> None:
        for doc in client.collection(collection_name).stream():
            doc.reference.delete()

    _clear()
    try:
        yield FirestoreEvaluationRepository(client=client, collection_name=collection_name)
    finally:
        _clear()
