import { parsePdb } from './formats.mjs';
const palette = { C: '#76d5bd', O: '#ff9c92', N: '#9caeff', P: '#ffc97d', S: '#f6e179', H: '#e2ebed' };
export function createViewer(canvas, detail) {
    const renderingContext = canvas.getContext('2d');
    if (!renderingContext)
        throw new Error('O navegador não oferece suporte ao visor 2D.');
    const context = renderingContext;
    let positions = [];
    let bonds = [];
    let projected = [];
    let focus = null;
    let drag = null;
    let pitch = -0.3;
    let yaw = 0.45;
    let zoom = 1;
    let extent = 1;
    let frame = 0;
    function render() {
        const width = canvas.clientWidth;
        const height = canvas.clientHeight;
        if (!width || !height)
            return;
        const density = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.round(width * density);
        canvas.height = Math.round(height * density);
        context.scale(density, density);
        if (!positions.length)
            return;
        const cx = Math.cos(pitch);
        const sx = Math.sin(pitch);
        const cy = Math.cos(yaw);
        const sy = Math.sin(yaw);
        const scale = Math.min(width, height) * 0.39 / extent * zoom;
        const atomSize = Math.max(2, Math.min(9, 30 / Math.sqrt(positions.length))) * Math.min(1.5, zoom);
        projected = positions.map((atom, index) => {
            const x = atom.x * cy - atom.z * sy;
            const z = atom.x * sy + atom.z * cy;
            const depth = atom.y * sx + z * cx;
            const perspective = 1 / (1.25 - 0.22 * depth / extent);
            return { atom, index, depth, x: width / 2 + x * scale * perspective,
                y: height / 2 - (atom.y * cx - z * sx) * scale * perspective, radius: atomSize * perspective };
        });
        context.strokeStyle = '#8ab8af';
        context.lineWidth = Math.max(0.5, atomSize / 4);
        for (const [start, end] of bonds) {
            context.beginPath();
            context.moveTo(projected[start].x, projected[start].y);
            context.lineTo(projected[end].x, projected[end].y);
            context.stroke();
        }
        projected.sort((a, b) => a.depth - b.depth);
        for (const point of projected) {
            context.fillStyle = palette[point.atom.element] ?? '#c3d9df';
            context.beginPath();
            context.arc(point.x, point.y, point.radius, 0, Math.PI * 2);
            context.fill();
            if (point.index === focus) {
                context.strokeStyle = '#ffffff';
                context.lineWidth = 1.5;
                context.beginPath();
                context.arc(point.x, point.y, point.radius + 4, 0, Math.PI * 2);
                context.stroke();
            }
        }
    }
    function schedule() {
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(render);
    }
    function reset() {
        pitch = -0.3;
        yaw = 0.45;
        zoom = 1;
        focus = null;
        detail.textContent = positions.length ? `${positions.length.toLocaleString('pt-BR')} átomos` : '';
        schedule();
    }
    function setStructure(pdb) {
        const parsed = pdb ? parsePdb(pdb) : { atoms: [], bonds: [] };
        const mean = { x: 0, y: 0, z: 0 };
        for (const atom of parsed.atoms) {
            for (const axis of ['x', 'y', 'z'])
                mean[axis] += atom[axis] / parsed.atoms.length;
        }
        positions = parsed.atoms.map(atom => ({ ...atom, x: atom.x - mean.x, y: atom.y - mean.y, z: atom.z - mean.z }));
        bonds = parsed.bonds;
        extent = positions.reduce((max, atom) => Math.max(max, Math.hypot(atom.x, atom.y, atom.z)), 1);
        projected = [];
        reset();
        return { atoms: positions.length, bonds: bonds.length };
    }
    function changeZoom(factor) {
        zoom = Math.min(5, Math.max(0.3, zoom * factor));
        schedule();
    }
    canvas.addEventListener('pointerdown', event => {
        if (drag || event.button !== 0)
            return;
        drag = { id: event.pointerId, x: event.offsetX, y: event.offsetY, travel: 0 };
        canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener('pointermove', event => {
        if (drag?.id !== event.pointerId)
            return;
        const dx = event.offsetX - drag.x;
        const dy = event.offsetY - drag.y;
        yaw += dx * 0.012;
        pitch += dy * 0.012;
        drag = { ...drag, x: event.offsetX, y: event.offsetY, travel: drag.travel + Math.hypot(dx, dy) };
        schedule();
    });
    canvas.addEventListener('pointerup', event => {
        if (drag?.id !== event.pointerId)
            return;
        if (drag.travel < 5) {
            const point = projected.findLast(({ x, y, radius }) => Math.hypot(event.offsetX - x, event.offsetY - y) <= radius + 3);
            if (point) {
                const { atom } = point;
                focus = point.index;
                detail.textContent = [atom.label + ' · ' + atom.element, [atom.residue, atom.position].filter(Boolean).join(' '),
                    atom.chain && 'Cadeia ' + atom.chain].filter(Boolean).join(' / ');
                schedule();
            }
        }
        drag = null;
    });
    canvas.addEventListener('lostpointercapture', () => { drag = null; });
    canvas.addEventListener('wheel', event => {
        event.preventDefault();
        changeZoom(event.deltaY > 0 ? 0.92 : 1.09);
    }, { passive: false });
    canvas.addEventListener('keydown', event => {
        const angles = { ArrowUp: [0.12, 0], ArrowDown: [-0.12, 0], ArrowLeft: [0, -0.12], ArrowRight: [0, 0.12] };
        const delta = angles[event.key];
        if (delta) {
            event.preventDefault();
            pitch += delta[0];
            yaw += delta[1];
            schedule();
        }
        else if (['+', '=', '-'].includes(event.key)) {
            event.preventDefault();
            changeZoom(event.key === '-' ? 0.9 : 1.1);
        }
    });
    new ResizeObserver(schedule).observe(canvas);
    return { reset, setStructure };
}
