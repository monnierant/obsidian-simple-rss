"""Porte Trivy de la CI : ventile, assainit, puis bloque ce qui se corrige.

Bloquant : vulnérabilité HIGH/CRITICAL dotée d'une version corrigée, tout secret,
ou mauvaise configuration HIGH/CRITICAL. Le journal et le résumé ne portent que
des décomptes et des consignes de correction (paquet, version, fichier, règle),
jamais d'identifiant d'avis ni de contenu de fichier. Le rapport assaini, seul
à quitter le runner, garde le schéma Trivy mais perd tout extrait de code et
toute correspondance de secret : Trivy masque le secret détecté, pas les lignes
voisines qu'il cite en contexte.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")
SCANNERS = ("Vulnerabilities", "Secrets", "Misconfigurations")
GRAVE = {"CRITICAL", "HIGH"}
REDACTED = "[redacted]"


def _results(report: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    return report.get("Results") or []


def _severity(entry: Dict[str, Any]) -> str:
    severity = str(entry.get("Severity") or "UNKNOWN").upper()
    return severity if severity in SEVERITIES else "UNKNOWN"


def _failed(entry: Dict[str, Any]) -> bool:
    return entry.get("Status", "FAIL") == "FAIL"


def breakdown(report: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    counts: Dict[str, Dict[str, int]] = {
        scanner: {severity: 0 for severity in SEVERITIES} for scanner in SCANNERS}
    for result in _results(report):
        for scanner in SCANNERS:
            for entry in result.get(scanner) or []:
                if scanner == "Misconfigurations" and not _failed(entry):
                    continue
                counts[scanner][_severity(entry)] += 1
    return counts


def blocking(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for result in _results(report):
        target = result.get("Target", "?")
        for entry in result.get("Vulnerabilities") or []:
            if _severity(entry) in GRAVE and entry.get("FixedVersion"):
                findings.append({
                    "kind": "vulnerability", "target": target, "severity": _severity(entry),
                    "package": entry.get("PkgName", "?"),
                    "installed": entry.get("InstalledVersion", "?"),
                    "fixed": entry["FixedVersion"]})
        for entry in result.get("Secrets") or []:
            findings.append({
                "kind": "secret", "target": target, "severity": _severity(entry),
                "rule": entry.get("RuleID", "?"), "line": entry.get("StartLine", "?")})
        for entry in result.get("Misconfigurations") or []:
            if _severity(entry) in GRAVE and _failed(entry):
                findings.append({
                    "kind": "misconfiguration", "target": target, "severity": _severity(entry),
                    "rule": entry.get("ID", "?"),
                    "line": (entry.get("CauseMetadata") or {}).get("StartLine", "?")})
    return findings


def sanitize(report: Dict[str, Any]) -> Dict[str, Any]:
    clean = copy.deepcopy(report)
    for result in _results(clean):
        for entry in result.get("Secrets") or []:
            entry.pop("Code", None)
            entry["Match"] = REDACTED
        for entry in result.get("Misconfigurations") or []:
            (entry.get("CauseMetadata") or {}).pop("Code", None)
    return clean


def _remediation_lines(findings: List[Dict[str, Any]]) -> List[str]:
    upgrades: Dict[tuple, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    lines: List[str] = []
    for finding in findings:
        if finding["kind"] == "vulnerability":
            key = (finding["target"], finding["package"], finding["installed"], finding["fixed"])
            upgrades[key][finding["severity"]] += 1
        else:
            lines.append(f"- {finding['kind']} — {finding['target']}:{finding['line']} "
                         f"{finding['rule']} ({finding['severity']})")
    for (target, package, installed, fixed), by_severity in sorted(upgrades.items()):
        detail = ", ".join(f"{s} {by_severity[s]}" for s in SEVERITIES if by_severity.get(s))
        lines.append(f"- vulnerability — {target}: {package} {installed} -> {fixed} ({detail})")
    return lines


def render_summary(report: Dict[str, Any]) -> str:
    counts = breakdown(report)
    rows = ["## Trivy — ventilation par gravité", "",
            "| Scanner | " + " | ".join(SEVERITIES) + " |",
            "|---|" + "---|" * len(SEVERITIES)]
    for scanner in SCANNERS:
        rows.append(f"| {scanner} | " + " | ".join(str(counts[scanner][s]) for s in SEVERITIES) + " |")
    findings = blocking(report)
    rows.append("")
    if findings:
        rows.append(f"### Bloquant : {len(findings)} résultat(s) à corriger")
        rows.append("")
        rows.extend(_remediation_lines(findings))
        rows.append("")
        rows.append("Détail par identifiant : artefact `trivy-sanitized` (rapport assaini).")
    else:
        rows.append("Aucun résultat bloquant (vulnérabilité HIGH/CRITICAL corrigeable, secret ou configuration grave).")
    return "\n".join(rows) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="rapport JSON brut de Trivy")
    parser.add_argument("--sanitized", type=Path, required=True,
                        help="rapport assaini à écrire (seul à quitter le runner)")
    parser.add_argument("--summary", type=Path, help="fichier Markdown auquel ajouter le résumé")
    args = parser.parse_args(argv)
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.exit(2, f"rapport Trivy illisible : {type(exc).__name__}\n")

    args.sanitized.write_text(json.dumps(sanitize(report)), encoding="utf-8")
    summary = render_summary(report)
    print(summary)
    if args.summary:
        with args.summary.open("a", encoding="utf-8") as handle:
            handle.write(summary)
    return 1 if blocking(report) else 0


if __name__ == "__main__":
    sys.exit(main())
