"""Testy skryptu przygotuj_ai.ps1: decyzje dla różnego sprzętu, bez ruszania systemu.

Parametry Override* podstawiają RAM, miejsce na dysku, ścieżkę Ollamy i listę modeli,
więc nic nie jest pobierane ani instalowane.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "przygotuj_ai.ps1"
PS = shutil.which("powershell")

pytestmark = pytest.mark.skipif(
    not (sys.platform == "win32" and PS), reason="wymaga Windows PowerShell"
)


def _plan(ram, free, ollama="none", models="none"):
    r = subprocess.run(
        [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), "-Plan",
         "-OverrideRamGB", str(ram), "-OverrideFreeGB", str(free),
         "-OverrideOllamaPath", ollama, "-OverrideModels", models],
        capture_output=True, text=True, timeout=60,
    )
    return r.returncode, r.stdout


def test_script_is_ascii_only():
    # Windows PowerShell 5.1 czyta plik bez BOM jako ANSI - polskie znaki psułyby skrypt
    SCRIPT.read_bytes().decode("ascii")


def test_ready_when_ollama_and_chat_model_present():
    code, out = _plan(16, 100, ollama="C:/x/ollama.exe", models="bielik:latest")
    assert code == 0 and "gotowy" in out


def test_embedding_only_models_do_not_count():
    code, out = _plan(16, 100, ollama="C:/x/ollama.exe", models="bge-m3:latest,nomic-embed-text:latest")
    assert code == 10 and "Bielik" in out


def test_strong_machine_gets_bielik_11b_with_installer_size():
    code, out = _plan(16, 100)
    assert code == 10
    assert "MODEL=hf.co/speakleash/Bielik-11B-v3.0-Instruct-GGUF:Q4_K_M" in out
    assert "ROZMIAR_GB=8.2" in out  # model 6.7 + instalator Ollamy 1.5


def test_mid_high_machine_gets_bielik_4_5b():
    code, out = _plan(12, 100)
    assert code == 10
    assert "MODEL=hf.co/speakleash/Bielik-4.5B-v3.0-Instruct-GGUF:Q8_0" in out
    assert "ROZMIAR_GB=6.6" in out  # model 5.1 + instalator 1.5


def test_existing_ollama_means_no_installer_in_size():
    code, out = _plan(16, 100, ollama="C:/x/ollama.exe", models="none")
    assert code == 10 and "ROZMIAR_GB=6.7" in out


def test_mid_machine_gets_lite_model():
    code, out = _plan(8, 100)
    assert code == 10 and "MODEL=llama3.2:3b" in out


@pytest.mark.parametrize("ram", [2, 4, 7.9])
def test_weak_machine_skips_ai(ram):
    code, out = _plan(ram, 100)
    assert code == 20 and "RAM" in out


def test_boundaries_between_model_tiers():
    assert "Bielik-11B" in _plan(15, 100)[1]  # komputer "16 GB" zgłasza ok. 15,x
    assert "Bielik-4.5B" in _plan(14.9, 100)[1]
    assert "Bielik-4.5B" in _plan(12, 100)[1]
    assert "llama3.2:3b" in _plan(11.9, 100)[1]


def test_not_enough_disk_skips_ai():
    code, out = _plan(16, 5)
    assert code == 20 and "miejsca" in out


def test_disk_threshold_includes_installer_and_slack():
    # potrzeba: model 6.7 + instalator 1.5 + zapas 2 = 10.2 GB
    assert _plan(16, 10.1)[0] == 20
    assert _plan(16, 10.2)[0] == 10
    # z zainstalowaną Ollamą bez instalatora: 6.7 + 2 = 8.7 GB
    assert _plan(16, 8.6, ollama="C:/x/ollama.exe")[0] == 20
    assert _plan(16, 8.7, ollama="C:/x/ollama.exe")[0] == 10
