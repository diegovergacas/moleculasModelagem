"""Read and describe local sequence and structure records."""

from collections import Counter
from importlib.metadata import PackageNotFoundError, version
from io import StringIO


def versions():
    installed = {}
    for name in ("biopython", "MDAnalysis"):
        try:
            installed[name.lower()] = version(name)
        except PackageNotFoundError:
            installed[name.lower()] = None
    return installed


def read_fasta(text):
    from Bio import SeqIO

    try:
        record = SeqIO.read(StringIO(text), "fasta")
    except ValueError:
        return {"error": "Importe um único registro FASTA válido."}
    return {"sequence": "".join(str(record.seq).split()).upper()}


def describe_sequence(sequence, kind, library_version):
    from Bio.Seq import Seq
    from Bio.SeqUtils import gc_fraction

    seq = Seq(sequence)
    counts = dict(sorted(Counter(seq).items()))
    result = {
        "version": library_version,
        "length": len(seq),
        "composition": counts,
    }
    if kind in ("RNA", "Oligonucleotídeo"):
        canonical = set("ACGU" if kind == "RNA" else "ACGTU")
        bases = "".join(base for base in seq if base in canonical)
        result["gcPercent"] = round(gc_fraction(bases) * 100, 2) if bases else None
        result["ambiguousCount"] = len(seq) - len(bases)
    return result


def describe_structure(pdb, library_version):
    import MDAnalysis as mda
    with StringIO(pdb) as source:
        universe = mda.Universe(source, topology_format="PDB", format="PDB")
        try:
            atoms = universe.atoms
            positions = universe.trajectory[0].positions
            dimensions = positions.max(axis=0) - positions.min(axis=0)
            return {
                "version": library_version,
                "atoms": atoms.n_atoms,
                "residues": atoms.n_residues,
                "chains": sorted({chain for chain in atoms.chainIDs if chain.strip()}),
                "proteinChains": sorted({chain for chain in atoms.select_atoms("protein").chainIDs if chain.strip()}),
                "models": len(universe.trajectory),
                "extentAngstrom": [round(float(dimension), 3) for dimension in dimensions],
            }
        finally:
            universe.trajectory.close()


def chain_contacts(pdb, chain_a, chain_b, cutoff):
    import MDAnalysis as mda
    from MDAnalysis.exceptions import NoDataError
    from MDAnalysis.lib.distances import capped_distance

    with StringIO(pdb) as source:
        universe = mda.Universe(source, topology_format="PDB", format="PDB")
        try:
            atoms = universe.atoms
            chains = set(atoms.chainIDs)
            if chain_a == chain_b or chain_a not in chains or chain_b not in chains:
                raise ValueError("Selecione duas cadeias distintas existentes no arquivo.")
            # Hydrogen elements are excluded; PDB files without element annotations use atom names.
            try:
                elements = atoms.elements
            except NoDataError:
                elements = [""] * len(atoms)
            heavy = [atom.index for atom, element in zip(atoms, elements) if
                     (element.strip().upper() or atom.name.strip().lstrip("0123456789")[:1].upper()) not in ("H", "D")]
            group = atoms[heavy]
            a = group[group.chainIDs == chain_a]
            b = group[group.chainIDs == chain_b]
            if not len(a) or not len(b):
                raise ValueError("As cadeias selecionadas precisam conter átomos pesados.")
            pairs, distances = capped_distance(a.positions, b.positions, max_cutoff=cutoff)
            contacts = {}
            for (index_a, index_b), distance in zip(pairs, distances):
                atom_a, atom_b = a[index_a], b[index_b]
                key = (atom_a.resindex, atom_b.resindex)
                if key not in contacts or distance < contacts[key]["distance"]:
                    contacts[key] = {
                        "residueA": {"name": atom_a.resname, "number": int(atom_a.resid),
                                     "insertion": atom_a.icode.strip()},
                        "residueB": {"name": atom_b.resname, "number": int(atom_b.resid),
                                     "insertion": atom_b.icode.strip()},
                        "distance": float(distance),
                    }
            results = sorted(contacts.values(), key=lambda item: item["distance"])
            for item in results:
                item["distance"] = round(item["distance"], 3)
            return {"chainA": chain_a, "chainB": chain_b, "cutoff": cutoff,
                    "atomPairs": len(pairs), "residuePairs": len(results), "contacts": results}
        finally:
            universe.trajectory.close()


def inspect_record(data):
    installed = versions()
    result = {"sequence": None, "structure": None, "notices": []}
    if data["sequence"]:
        if installed["biopython"]:
            result["sequence"] = describe_sequence(data["sequence"], data["kind"], installed["biopython"])
        else:
            result["notices"].append("Instale o Biopython para analisar a sequência.")
    if data["pdb"]:
        if installed["mdanalysis"]:
            try:
                result["structure"] = describe_structure(data["pdb"], installed["mdanalysis"])
            except (ValueError, IndexError, OverflowError):
                result["notices"].append("O MDAnalysis não conseguiu interpretar o PDB deste registro.")
        else:
            result["notices"].append("Instale o MDAnalysis para analisar o PDB.")
    return result
