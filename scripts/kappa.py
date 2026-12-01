"""Gera a planilha cega e calcula o kappa após a segunda classificação."""
import argparse
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score

from common import CATEGORIAS, load_cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=["make", "score"])
    parser.add_argument("--planilha", type=Path, default=Path("data/anotacao_cega.csv"))
    args = parser.parse_args()
    cases = load_cases().set_index("id")
    if not cases.index.is_unique:
        parser.exit(1, "A base contém IDs repetidos.\n")
    path = args.planilha
    if args.acao == "make":
        if path.exists():
            parser.exit(message=f"Planilha já disponível em {path}.\n")
        sheet = cases[["repo", "commit", "test"]].assign(categoria_a2="", fix_tipo_a2="")
        sheet.to_csv(path)
        return

    sheet = pd.read_csv(path, keep_default_na=False).set_index("id")
    if not sheet.index.is_unique or set(sheet.index) != set(cases.index):
        parser.exit(1, "Os IDs devem corresponder aos casos originais, sem duplicatas.\n")
    sheet = sheet.loc[cases.index]
    fields = [("categoria", "categoria_a2", CATEGORIAS),
              ("estrategia", "fix_tipo_a2", ["corrige", "contorna"])]
    for _, column, allowed in fields:
        if column not in sheet:
            parser.exit(1, f"Coluna ausente: {column}.\n")
        values = sheet[column].str.strip()
        missing = values.eq("")
        if missing.any():
            parser.exit(1, f"Anotação pendente: {int(missing.sum())}/{len(sheet)} casos sem {column}.\n")
        if not values.isin(allowed).all():
            parser.exit(1, f"Rótulo inválido em {column}. Valores aceitos: {', '.join(allowed)}.\n")
        sheet[column] = values

    for original, second, _ in fields:
        first, other = cases[original], sheet[second]
        different = first.ne(other)
        kappa = cohen_kappa_score(first, other)
        print(f"{second}: kappa = {kappa:.3f}; acordo = {(~different).sum()}/{len(first)}")
        if different.any():
            print(pd.concat([first, other], axis=1).loc[different].to_string())


if __name__ == "__main__":
    main()
