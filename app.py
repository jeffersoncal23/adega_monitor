import json
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from flask import Flask, render_template, request, redirect, jsonify, url_for

from database import init_db, ultima_leitura, buscar_leituras, resetar_historico

app = Flask(__name__)

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"
SENSOR_SYSTEMD_UNIT = "adega-monitor-sensor.service"


def status_servico_sensor():
    """Consulta systemd sobre o serviço de coleta do sensor (instalado pelo install_systemd_services.sh)."""
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return {
            "ok": None,
            "label": "Indisponível",
            "detail": "Comando systemctl não encontrado neste ambiente.",
            "load_state": None,
            "active_state": None,
            "sub_state": None,
        }

    try:
        proc = subprocess.run(
            [
                systemctl,
                "show",
                SENSOR_SYSTEMD_UNIT,
                "-p",
                "LoadState",
                "-p",
                "ActiveState",
                "-p",
                "SubState",
                "--no-pager",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "ok": None,
            "label": "Erro",
            "detail": str(exc),
            "load_state": None,
            "active_state": None,
            "sub_state": None,
        }

    props = {}
    for line in (proc.stdout or "").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            props[key.strip()] = value.strip()

    load_state = props.get("LoadState")
    active_state = props.get("ActiveState")
    sub_state = props.get("SubState")

    if load_state == "not-found":
        return {
            "ok": False,
            "label": "Serviço não instalado",
            "detail": f"Unidade {SENSOR_SYSTEMD_UNIT} não encontrada no systemd.",
            "load_state": load_state,
            "active_state": active_state,
            "sub_state": sub_state,
        }

    if proc.returncode != 0 and not active_state:
        err = (proc.stderr or "").strip() or "systemctl retornou erro."
        return {
            "ok": None,
            "label": "Indisponível",
            "detail": err,
            "load_state": load_state,
            "active_state": active_state,
            "sub_state": sub_state,
        }

    if active_state == "active" and sub_state == "running":
        return {
            "ok": True,
            "label": "Ativo",
            "detail": "Coleta do sensor em execução.",
            "load_state": load_state,
            "active_state": active_state,
            "sub_state": sub_state,
        }

    if active_state == "activating":
        return {
            "ok": None,
            "label": "Iniciando",
            "detail": "Serviço ainda está subindo.",
            "load_state": load_state,
            "active_state": active_state,
            "sub_state": sub_state,
        }

    if active_state == "inactive":
        return {
            "ok": False,
            "label": "Parado",
            "detail": "Serviço não está em execução.",
            "load_state": load_state,
            "active_state": active_state,
            "sub_state": sub_state,
        }

    if active_state == "failed" or sub_state == "failed":
        return {
            "ok": False,
            "label": "Falha",
            "detail": "O systemd reportou estado de falha. Verifique os logs do serviço.",
            "load_state": load_state,
            "active_state": active_state,
            "sub_state": sub_state,
        }

    return {
        "ok": False,
        "label": active_state or "Desconhecido",
        "detail": f"Estado: {active_state or '?'} / {sub_state or '?'}",
        "load_state": load_state,
        "active_state": active_state,
        "sub_state": sub_state,
    }

def carregar_config():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)

def salvar_config(config):
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)

@app.template_filter("utc_menos_3")
def utc_menos_3(valor):
    if not valor:
        return ""

    data_utc = datetime.strptime(str(valor), "%Y-%m-%d %H:%M:%S")
    data_utc_menos_3 = data_utc - timedelta(hours=3)
    return data_utc_menos_3.strftime("%d/%m/%Y %H:%M:%S")

@app.route("/")
def index():
    init_db()
    leitura = ultima_leitura()
    return render_template("index.html", leitura=leitura)

@app.route("/api/leituras")
def api_leituras():
    inicio = request.args.get("inicio")
    fim = request.args.get("fim")

    leituras = buscar_leituras(inicio, fim)

    return jsonify([
        {
            "criado_em": row["criado_em"],
            "temperatura": row["temperatura"],
            "umidade": row["umidade"]
        }
        for row in leituras
    ])


@app.route("/api/status-sensor")
def api_status_sensor():
    payload = status_servico_sensor()
    payload["unit"] = SENSOR_SYSTEMD_UNIT
    return jsonify(payload)


@app.route("/config", methods=["GET", "POST"])
def config():
    if request.method == "GET":
        return render_template("config.html", config=carregar_config())

    intervalo = int(request.form.get("intervalo_segundos", 60))

    if intervalo < 5:
        intervalo = 5

    salvar_config({
        "intervalo_segundos": intervalo
    })

    return redirect(url_for("config"))

@app.route("/config/resetar-historico", methods=["POST"])
def resetar_historico_route():
    resetar_historico()
    return redirect(url_for("config"))

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
