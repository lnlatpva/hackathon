// Координаты мест — метры, а не пиксели. Неизвестные позиции не записываем в модель.
export function hasPosition(place) {
  return Number.isFinite(place.x_m) && Number.isFinite(place.y_m);
}
export function makeLayout(places) {
  let pending = 0;
  const points = places.map((p, index) => {
    const confirmed = hasPosition(p);
    if (!confirmed) pending++;
    const i = index;
    return { ...p, index, confirmed, x: confirmed ? p.x_m : (i % 4) * 4,
      y: confirmed ? p.y_m : Math.floor(i / 4) * 3 };
  });
  return { points, byId: Object.fromEntries(points.map(p => [p.id, p])), pending };
}
// Шаг сетки выбирается по масштабу, чтобы подписи оставались читаемыми.
export function gridStep(metersPerPixel) {
  const target = Math.max(0.01, metersPerPixel * 55);
  const power = 10 ** Math.floor(Math.log10(target));
  return ([1, 2, 5, 10].find(n => n * power >= target) || 10) * power;
}
export function roundMeter(value) { return Math.round(value * 100) / 100; }
export function distanceBetween(a, b) { return a?.confirmed && b?.confirmed ? Math.hypot(a.x - b.x, a.y - b.y) : null; }
