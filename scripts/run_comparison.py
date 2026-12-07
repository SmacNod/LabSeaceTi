import csv
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)


def run(cmd, check=True):
    print("$", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=check)


def wait_health(url, seconds=90):
    import urllib.request
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(2)
    raise RuntimeError(f"El servicio no respondió en {url}")


def one_profile(profile, base_url):
    run(["docker", "compose", "--profile", "baseline", "--profile", "itil", "down", "-v", "--remove-orphans"], check=False)
    services = ["api-baseline", "prometheus", "grafana"] if profile == "baseline" else ["api-itil", "worker", "redis", "nginx", "prometheus", "grafana"]
    cmd = ["docker", "compose", "--profile", profile, "up", "-d", "--build"]
    if profile == "itil":
        cmd += ["--scale", "api-itil=4"]
    cmd += services
    run(cmd)
    wait_health(base_url + "/health")

    summary = RESULTS / f"k6_{profile}.json"
    stream = RESULTS / f"k6_{profile}.ndjson"
    k6_cmd = [
        "docker", "run", "--rm", "-i",
        "-v", f"{ROOT / 'k6'}:/scripts",
        "-v", f"{RESULTS}:/results",
        "-e", f"BASE_URL={base_url}",
        "grafana/k6:0.54.0", "run",
        "--out", f"json=/results/{stream.name}",
        "--summary-export=/results/" + summary.name,
        "/scripts/load.js",
    ]
    run(k6_cmd)
    return summary, stream


def minute_availability(stream_path):
    buckets = {}
    start_time = None
    with stream_path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                sample = json.loads(line)
            except json.JSONDecodeError:
                continue
            if sample.get("metric") != "http_req_failed":
                continue
            data = sample.get("data", {})
            raw_time = data.get("time")
            if not raw_time:
                continue
            timestamp = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
            if start_time is None:
                start_time = timestamp
            bucket = int((timestamp - start_time).total_seconds() // 60)
            record = buckets.setdefault(bucket, {"total": 0, "failed": 0})
            record["total"] += 1
            if float(data.get("value", 0)) > 0:
                record["failed"] += 1

    total_minutes = (max(buckets) + 1) if buckets else 0
    available_minutes = sum(
        1 for record in buckets.values()
        if record["failed"] / record["total"] < 0.01
    )
    return available_minutes, total_minutes


def read_metrics(summary_path, stream_path, profile):
    data = json.loads(summary_path.read_text(encoding="utf-8"))
    metrics = data.get("metrics", {})
    duration = metrics.get("http_req_duration", {}).get("values", {})
    failed = metrics.get("http_req_failed", {}).get("values", {})
    reqs = metrics.get("http_reqs", {}).get("values", {})
    error_pct = float(failed.get("rate", 0)) * 100
    available, total = minute_availability(stream_path)
    availability = (available / total * 100) if total else 0
    return {
        "perfil": profile,
        "solicitudes": int(reqs.get("count", 0)),
        "tasa_error_pct": round(error_pct, 3),
        "latencia_p95_ms": round(float(duration.get("p(95)", 0)), 2),
        "minutos_disponibles": available,
        "minutos_totales": total,
        "minutos_no_disponibles": total - available,
        "disponibilidad_pct": round(availability, 3),
    }


def make_outputs(rows):
    csv_path = RESULTS / "comparacion.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    try:
        import matplotlib.pyplot as plt
        labels = [r["perfil"] for r in rows]
        fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
        charts = [
            ("tasa_error_pct", "Tasa de error (%)", "#c0392b"),
            ("latencia_p95_ms", "Latencia p95 (ms)", "#2980b9"),
            ("disponibilidad_pct", "Disponibilidad por minuto (%)", "#27ae60"),
        ]
        for ax, (key, title, color) in zip(axes, charts):
            vals = [float(r[key]) for r in rows]
            ax.bar(labels, vals, color=color)
            ax.set_title(title)
            ax.grid(axis="y", alpha=.25)
            for i, value in enumerate(vals):
                ax.text(i, value, f"{value:.2f}", ha="center", va="bottom", fontsize=9)
        fig.suptitle("SEACE-lite: baseline vs ITIL | laboratorio reproducible")
        fig.tight_layout()
        fig.savefig(RESULTS / "comparacion.png", dpi=160)
        plt.close(fig)
    except ImportError:
        print("Aviso: instala matplotlib para generar el PNG.")
    print(f"CSV: {csv_path}")
    print(f"PNG: {RESULTS / 'comparacion.png'}")


if __name__ == "__main__":
    try:
        baseline = one_profile("baseline", "http://host.docker.internal:8001")
        itil = one_profile("itil", "http://host.docker.internal:8081")
        rows = [
            read_metrics(*baseline, "baseline"),
            read_metrics(*itil, "itil"),
        ]
        make_outputs(rows)
    finally:
        run(["docker", "compose", "--profile", "baseline", "--profile", "itil", "down", "-v", "--remove-orphans"], check=False)
