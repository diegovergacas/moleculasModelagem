import re

from .catalog import timestamp


def markdown(value):
    return re.sub(r"[\\`*_{}\[\]()#+.!|<>~=&]", lambda match: "\\" + match[0], " ".join(str(value).split()))


def dossier(molecule, snapshot, base_url=""):
    m = markdown
    measurements = [row for row in snapshot["measurements"] if row["moleculeId"] == molecule["id"]]
    provenance = {row["evidenceId"] for row in measurements}
    evidence = {row["id"]: row for row in snapshot["evidence"]
                if row["moleculeId"] == molecule["id"] or row["id"] in provenance}
    pdb_status = "arquivo registrado no catálogo" if molecule["pdb"] else "não fornecidas"
    lines = [
        f"# Dossiê de pesquisa — {m(molecule['name'])}", "",
        f"- Registro: {m(molecule['id'])}", f"- Exportado em: {timestamp()}",
        f"- Classe: {m(molecule['kind'])}", f"- Linha de pesquisa: {m(molecule['project'] or 'Não informada')}",
        f"- Coordenadas PDB: {pdb_status}",
    ]
    if molecule["demo"]:
        lines.append("- Origem: demonstração com dados fictícios")
    if molecule["description"]:
        lines.extend(["", "## Observações", "", m(molecule["description"])])
    if molecule["sequence"]:
        lines.extend(["", "## Sequência registrada", "", "```text", molecule["sequence"], "```"])
    lines.extend(["", "## Medições registradas", ""])
    if not measurements:
        lines.append("Nenhuma medição registrada.")
    for row in measurements:
        source = evidence[row["evidenceId"]]
        demo = " · demonstração" if row["demo"] else ""
        lines.extend([
            f"- **{m(row['metric'])}** ({m(row['modality'])}): {row['value']} {m(row['unit'])}",
            f"  - Condição: {m(row['condition'])}",
            f"  - Fonte: {m(source['reference'])} ({m(source['id'])}){demo}",
        ])
    lines.extend(["", "## Evidências e proveniência", ""])
    if not evidence:
        lines.append("Nenhuma evidência vinculada.")
    for source in evidence.values():
        lines.extend([f"### {m(source['title'])}", "", f"- Registro: {m(source['id'])}",
                      f"- Referência: {m(source['reference'])}", f"- Tipo: {m(source['kind'])}"])
        if source["url"]:
            lines.append(f"- URL: {m(source['url'])}")
        if source["demo"]:
            lines.append("- Origem: demonstração com dados fictícios")
        for document in snapshot.get("documents", []):
            if document["evidenceId"] == source["id"]:
                url = f"{base_url}/api/evidence/pdf/{document['id']}"
                lines.append(f"- PDF: [{m(document['filename'])}]({url})")
        if source["content"]:
            lines.extend(["", f"> {m(source['content'])}"])
        lines.append("")
    return "\n".join(lines) + "\n"
