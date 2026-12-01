// Переносим длинные названия по словам. Длинные слова разбиваются, символы не теряются.
export function wrapLabel(text, limit = 22) {
  const lines = []; let line = '';
  for (let word of String(text).trim().split(/\s+/)) {
    if (line && line.length + word.length + 1 > limit) { lines.push(line); line = ''; }
    while (word.length > limit) { lines.push(word.slice(0,limit)); word = word.slice(limit); }
    if (word) line = line ? `${line} ${word}` : word;
  }
  if (line) lines.push(line);
  return lines.length ? lines : ['Без названия'];
}
// Авторасстановка по глубине графа. Даже незавершённый или циклический черновик отображается.
export function arrangeNodes(operations, precedence, positions = {}) {
  const depth = Object.fromEntries(operations.map(o=>[o.id,0]));
  for (let i=0;i<operations.length;i++) {
    let changed=false;
    for (const e of precedence) {
      if (e.before_id in depth && e.after_id in depth && depth[e.before_id]<operations.length-1 && depth[e.after_id]<depth[e.before_id]+1) { depth[e.after_id]=depth[e.before_id]+1; changed=true; }
    }
    if (!changed) break;
  }
  const nextY = {};
  const nodes = operations.map((o,index)=>{
    const d=depth[o.id], lines=wrapLabel(o.name), height=Math.max(82, 67+16*(lines.length-1));
    const y=nextY[d]??24; nextY[d]=y+height+40;
    return {...o,index,lines,height,x:positions[o.id]?.x??(24+d*244),y:positions[o.id]?.y??y};
  });
  return {nodes,byId:Object.fromEntries(nodes.map(n=>[n.id,n])),width:Math.max(320,...nodes.map(n=>n.x+224)),height:Math.max(240,...nodes.map(n=>n.y+n.height+24))};
}
