export const PDB_MAX_BYTES = 800_000

export interface Atom {
  serial: string
  label: string
  element: string
  residue: string
  position: string
  chain: string
  x: number
  y: number
  z: number
}

export function parsePdb(text: string): { atoms: Atom[]; bonds: [number, number][] } {
  const atoms: Atom[] = []
  const connections: [string, string][] = []
  let coordinatesEnded = false
  for (const line of text.split(/\r?\n/)) {
    const record = line.slice(0, 6).trim()
    if (record === 'ENDMDL' || (record === 'MODEL' && atoms.length)) coordinatesEnded = true
    if (record === 'CONECT') {
      const numbers = (line.slice(6).match(/.{1,5}/g) ?? []).map(field => field.trim())
      for (const target of numbers.slice(1)) connections.push([numbers[0], target])
    }
    if (coordinatesEnded || (record !== 'ATOM' && record !== 'HETATM')) continue
    if (line.length < 54) throw new Error('Há uma linha ATOM ou HETATM incompleta no PDB.')
    const fields = [line.slice(30, 38), line.slice(38, 46), line.slice(46, 54)]
    const [x, y, z] = fields.map(Number)
    if (fields.some(field => !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(field.trim()))) {
      throw new Error('O arquivo PDB contém coordenadas inválidas.')
    }
    const atomLabel = line.slice(12, 16).trim()
    atoms.push({
      serial: line.slice(6, 11).trim(), label: atomLabel,
      element: (line.slice(76, 78).trim() || atomLabel.replace(/[^a-z]/gi, '')[0] || '?').toUpperCase(),
      residue: line.slice(17, 20).trim(), position: line.slice(22, 27).trim(),
      chain: line.slice(21, 22).trim(), x, y, z,
    })
  }
  if (!atoms.length) throw new Error('O arquivo PDB precisa ter registros ATOM ou HETATM.')
  const serials = new Map(atoms.map((atom, index) => [atom.serial, index]))
  const bonds = new Map<string, [number, number]>()
  for (const [start, end] of connections) {
    const startIndex = serials.get(start)
    const endIndex = serials.get(end)
    if (startIndex === undefined || endIndex === undefined || startIndex === endIndex) continue
    const a = Math.min(startIndex, endIndex)
    const b = Math.max(startIndex, endIndex)
    bonds.set(`${a}:${b}`, [a, b])
  }
  return { atoms, bonds: [...bonds.values()] }
}
