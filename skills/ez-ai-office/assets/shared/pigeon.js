// The purple pigeon, the author's mark. Frame 0 stands, frames 1 to 6 are one wing beat.
const PLUMAGE = {
  o: '#2a1646', p: '#8b5cf6', d: '#6a3fd0', l: '#c9b0ff', n: '#46d9b4', k: '#ff8ad0',
  w: '#ffffff', e: '#160c2a', b: '#ffb347', f: '#ff8a5c',
};
const DARK_FEATHER = '#4f2ba8', FAR_FEATHERS = ['#573aa8', '#46288f'];
const STANDING = [
  '.........oooo...',
  '........ollppo..',
  '........olpwepo.',
  '........oppeeobb',
  '........onnkpo..',
  'oo....oonknnpo..',
  'oddooooppnnklo..',
  '.odddpppppplllo.',
  '..oddddddppllllo',
  '..oodddddppllllo',
  '...oopdddppllo..',
  '....ooopppooo...',
];
const FEET = [
  '......f...f.....',
  '.....ff..ff.....',
];
const FLYING = [
  '................oooo',
  '...............ollppo',
  '...............olpwepo',
  '...............oppeeobb',
  '.oo.......ooooonnkppo',
  'oddoo..ooopppppnknppo',
  'olpddoopppppppppnnllo',
  '.odddddppppppppplllo',
  '..ooodddpppppplllllo',
  '.....oodddpplllllloo',
  '.......oofoofooooo',
  '........ff.ff',
];
const WING_TIP = [13, 9, 2, -7, -10, -3], BODY_LIFT = [1, 0, 0, -1, -1, 0];

function featherColor(across, along, column) {
  if (across < .18 || Math.abs(along - .38) < .09) return PLUMAGE.l;
  if (along > .62) return column % 2 ? PLUMAGE.d : DARK_FEATHER;
  if (across > .8) return DARK_FEATHER;
  return across > .5 ? PLUMAGE.d : PLUMAGE.p;
}

function pigeonFrame(frame) {
  const pixels = new Map(), put = (x, y, color) => pixels.set(x + ',' + y, [x, y, color]);
  const stamp = (rows, x, y) => rows.forEach((row, j) => [...row].forEach((key, i) => PLUMAGE[key] && put(x + i, y + j, PLUMAGE[key])));
  function wing(shoulderX, shoulderY, tip, far) {
    const length = Math.abs(tip), up = Math.sign(tip), cells = new Set();
    for (let i = -2; i <= length; i++) {
      const along = Math.max(0, i) / length, lead = shoulderX - Math.round(along * along * 6), y = shoulderY - up * i;
      const width = Math.round(lerp(9, 3.4, along * along)) + (i % 3 === 1 && along > .35 ? 1 : 0);
      for (let k = 0; k < width; k++) {
        cells.add((lead - k) + ',' + y);
        put(lead - k, y, far ? FAR_FEATHERS[k / width > .5 ? 1 : 0] : featherColor(k / width, along, k));
      }
    }
    cells.forEach(cell => {
      const [x, y] = cell.split(',').map(Number);
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([i, j]) => {
        const joinsBody = !far && y + j >= shoulderY - 1 && y + j <= shoulderY + 2;
        if (!cells.has((x + i) + ',' + (y + j)) && !joinsBody) put(x + i, y + j, PLUMAGE.o);
      });
    });
  }
  if (frame === 0) {
    stamp(STANDING, 8, 13);
    stamp(FEET, 8, 25);
  } else {
    const tip = WING_TIP[frame - 1], lift = BODY_LIFT[frame - 1];
    wing(20, 17 + lift, Math.round(tip * .85), true);
    stamp(FLYING, 5, 12 + lift);
    wing(17, 18 + lift, tip, false);
  }
  return [1, -1].map(facing => {
    const sprite = canvas(32, 32), g = sprite.getContext('2d');
    pixels.forEach(([x, y, color]) => rect(g, color, facing > 0 ? x : 31 - x, y, 1, 1));
    return sprite;
  });
}

const PIGEON = range(7).map(pigeonFrame);
const flap = t => 1 + Math.floor(t * 17) % 6;
function pigeon(c, x, y, frame, facing = 1, scale = 1) {
  c.imageSmoothingEnabled = false;
  c.drawImage(PIGEON[frame][facing > 0 ? 0 : 1], Math.round(x - 16 * scale), Math.round(y - 27 * scale), 32 * scale, 32 * scale);
}
