#!/usr/bin/env python3
import argparse
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "adega.db"


@dataclass(frozen=True)
class Leitura:
    id: int
    criado_em: str
    temperatura: float
    umidade: float


@dataclass(frozen=True)
class Outlier:
    leitura: Leitura
    media_temp: float | None
    media_umidade: float | None
    delta_temp: float | None
    delta_umidade: float | None
    motivo: str


def carregar_leituras(db_path: Path) -> list[Leitura]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, criado_em, temperatura, umidade
            FROM leituras
            ORDER BY criado_em ASC, id ASC
            """
        ).fetchall()

    return [
        Leitura(
            id=row["id"],
            criado_em=row["criado_em"],
            temperatura=float(row["temperatura"]),
            umidade=float(row["umidade"]),
        )
        for row in rows
    ]


def media(valores: list[float]) -> float | None:
    if not valores:
        return None
    return sum(valores) / len(valores)


def detectar_outliers(
    leituras: list[Leitura],
    janela: int,
    minimo_vizinhos: int,
    temp_delta: float,
    umidade_delta: float,
) -> list[Outlier]:
    outliers: list[Outlier] = []
    leituras_aceitas: list[Leitura] = []

    for leitura in leituras:
        base = leituras_aceitas[-janela:]
        if len(base) < minimo_vizinhos:
            leituras_aceitas.append(leitura)
            continue

        media_temp = media([x.temperatura for x in base])
        media_umidade = media([x.umidade for x in base])
        delta_temp = abs(leitura.temperatura - media_temp) if media_temp is not None else None
        delta_umidade = abs(leitura.umidade - media_umidade) if media_umidade is not None else None

        motivos = []
        if delta_temp is not None and delta_temp >= temp_delta:
            motivos.append(f"temperatura difere {delta_temp:.2f} C da media movel")
        if delta_umidade is not None and delta_umidade >= umidade_delta:
            motivos.append(f"umidade difere {delta_umidade:.2f}% da media movel")

        if motivos:
            outliers.append(
                Outlier(
                    leitura=leitura,
                    media_temp=media_temp,
                    media_umidade=media_umidade,
                    delta_temp=delta_temp,
                    delta_umidade=delta_umidade,
                    motivo="; ".join(motivos),
                )
            )
            continue

        leituras_aceitas.append(leitura)

    return outliers


def criar_backup(db_path: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = db_path.with_suffix(f".backup_{timestamp}.db")
    shutil.copy2(db_path, backup_path)
    return backup_path


def remover_outliers(db_path: Path, outliers: list[Outlier]) -> None:
    ids = [outlier.leitura.id for outlier in outliers]
    if not ids:
        return

    placeholders = ",".join("?" for _ in ids)
    with sqlite3.connect(db_path) as conn:
        conn.execute(f"DELETE FROM leituras WHERE id IN ({placeholders})", ids)
        conn.commit()


def imprimir_outliers(outliers: list[Outlier]) -> None:
    if not outliers:
        print("Nenhum outlier encontrado com os parametros atuais.")
        return

    print("Outliers encontrados:")
    print("id | criado_em | temperatura | umidade | media_temp | media_umidade | motivo")
    for outlier in outliers:
        leitura = outlier.leitura
        media_temp = "--" if outlier.media_temp is None else f"{outlier.media_temp:.2f}"
        media_umidade = "--" if outlier.media_umidade is None else f"{outlier.media_umidade:.2f}"
        print(
            f"{leitura.id} | {leitura.criado_em} | {leitura.temperatura:.2f} | "
            f"{leitura.umidade:.2f} | {media_temp} | {media_umidade} | {outlier.motivo}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Detecta e remove leituras discrepantes comparando com a media movel dos vizinhos."
    )
    parser.add_argument("--db", type=Path, default=DB_PATH, help="Caminho do arquivo SQLite.")
    parser.add_argument(
        "--window",
        type=int,
        default=12,
        help="Quantidade de leituras validas anteriores usadas na media movel.",
    )
    parser.add_argument(
        "--min-neighbors",
        type=int,
        default=6,
        help="Minimo de vizinhos necessarios para avaliar uma leitura.",
    )
    parser.add_argument(
        "--temp-delta",
        type=float,
        default=5.0,
        help="Diferenca minima em graus Celsius para marcar temperatura como outlier.",
    )
    parser.add_argument(
        "--humidity-delta",
        type=float,
        default=20.0,
        help="Diferenca minima em pontos percentuais para marcar umidade como outlier.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Remove os outliers encontrados. Sem esta flag, apenas mostra uma previa.",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Nao cria backup do banco antes de remover. Use apenas se ja tiver backup.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    db_path = args.db.expanduser().resolve()

    if not db_path.exists():
        raise SystemExit(f"Banco nao encontrado: {db_path}")
    if args.window < 1:
        raise SystemExit("--window deve ser maior ou igual a 1")
    if args.min_neighbors < 1:
        raise SystemExit("--min-neighbors deve ser maior ou igual a 1")

    leituras = carregar_leituras(db_path)
    outliers = detectar_outliers(
        leituras=leituras,
        janela=args.window,
        minimo_vizinhos=args.min_neighbors,
        temp_delta=args.temp_delta,
        umidade_delta=args.humidity_delta,
    )

    imprimir_outliers(outliers)
    print(f"\nTotal de leituras analisadas: {len(leituras)}")
    print(f"Total de outliers encontrados: {len(outliers)}")

    if not args.apply:
        print("\nModo previa: nenhum registro foi removido. Use --apply para limpar o banco.")
        return

    if not outliers:
        return

    if not args.no_backup:
        backup_path = criar_backup(db_path)
        print(f"Backup criado em: {backup_path}")

    remover_outliers(db_path, outliers)
    print(f"Removidos {len(outliers)} registros da tabela leituras.")


if __name__ == "__main__":
    main()
