// Render only the visible rows. The full 8 MiB ROM has over half a million.
export const hex = (n, width = 6) => n.toString(16).toUpperCase().padStart(width, '0');

const scroller = document.querySelector('#scroller');
const rows = document.querySelector('#rows');
const columns = document.querySelector('#columns');
const address = document.querySelector('#address');
const bytes = Array.from({length: 256}, (_, i) => hex(i, 2));

export class HexView {
  constructor(data, groups, select) {
    this.data = data;
    this.edited = new Set();
    this.objects = new Map();
    this.structs = new Map();
    this.fields = new Map();
    // Parents precede children, so clicks resolve to the innermost object.
    for (const group of groups) {
      if (group.type === 'Struct') this.index(group, this.structs);
      this.index(group, this.objects);
      // Transports can share a matrix. Give both inspectors the same fields.
      group.fields = group.fields.map(field => {
        if (this.fields.has(field.offset)) return this.fields.get(field.offset);
        this.index(field, this.fields);
        return field;
      });
    }
    scroller.onscroll = () => this.draw();
    rows.onclick = event => {
      const cell = event.target.closest('[data-offset]');
      if (cell) select(Number(cell.dataset.offset));
    };
    window.onresize = () => this.resize();
    this.resize();
  }

  index(item, map) {
    for (let i = 0; i < item.size; i++) map.set(item.offset + i, item);
  }

  resize() {
    if (!scroller.clientHeight) return;
    const first = this.height ? Math.floor(scroller.scrollTop / this.height) : 0;
    this.height = parseInt(getComputedStyle(scroller).getPropertyValue('--row'));
    document.querySelector('#page').style.height = this.data.length / 16 * this.height + 'px';
    scroller.scrollTop = first * this.height;
    columns.style.paddingRight = '';
    const scrollbar = scroller.offsetWidth - scroller.clientWidth;
    columns.style.paddingRight = parseInt(getComputedStyle(columns).paddingLeft) + scrollbar + 'px';
    this.draw();
  }

  highlight(group, field, offset, center = false) {
    this.active = group;
    this.offset = offset;
    this.container = group?.type === 'DamageMatrix' ? group.ancestors.at(-1) : group;
    this.start = field?.offset ?? offset;
    this.end = this.start + (field?.size ?? 1);
    address.value = hex(offset);
    this.reveal(center);
  }

  reveal(center = true) {
    if (!scroller.clientHeight) return;
    const rowTop = offset => Math.floor(offset / 16) * this.height;
    const top = rowTop(this.offset);
    const bottom = scroller.scrollTop + scroller.clientHeight;
    if (center || top < scroller.scrollTop || top + this.height > bottom) {
      // Keep the full parent in view when jumping to a nested matrix.
      const unit = this.container;
      let start = top - 2 * this.height;
      if (unit?.type === 'Unit') {
        const end = rowTop(unit.offset + unit.size - 1) + this.height;
        if (end - rowTop(unit.offset) <= scroller.clientHeight) {
          start = Math.max(rowTop(unit.offset) - 2 * this.height, end - scroller.clientHeight);
        }
      }
      scroller.scrollTop = Math.max(0, start);
    }
    this.draw();
  }

  draw() {
    if (!scroller.clientHeight) return;
    const first = Math.floor(scroller.scrollTop / this.height);
    const count = Math.ceil(scroller.clientHeight / this.height) + 1;
    const end = Math.min(this.data.length, (first + count) * 16);
    const html = [];
    for (let i = first * 16; i < end; i++) {
      const col = i % 16;
      if (!col) {
        const struct = this.structs.get(i) || this.structs.get(i + 15);
        const rail = struct ? `class="in-struct" title="${struct.name} (Struct)"` : '';
        html.push(`<div class="hexrow"><span ${rail}>${hex(i, 8)}</span>`);
      }
      const group = this.objects.get(i);
      const styles = [];
      if (group) {
        styles.push('mapped', group.label.toLowerCase());
        if (group === this.active || (group.linked && this.active?.offset === group.offset)) {
          styles.push('active');
        }
        if (!col || this.objects.get(i - 1) !== group) styles.push('l');
        if (col === 15 || this.objects.get(i + 1) !== group) styles.push('r');
        if (this.objects.get(i - 16) !== group) styles.push('t');
        if (this.objects.get(i + 16) !== group) styles.push('b');
      }
      // Draw one continuous outer edge around the unit, including both matrices.
      const box = this.container;
      if (box && box.children.length && i >= box.offset && i < box.offset + box.size) {
        styles.push('outline', box.type === 'Unit' ? 'unit-box' : 'struct-box');
        if (!col || i === box.offset) styles.push('left');
        if (col === 15 || i === box.offset + box.size - 1) styles.push('right');
        if (i - 16 < box.offset) styles.push('top');
        if (i + 16 >= box.offset + box.size) styles.push('bottom');
      }
      if (i >= this.start && i < this.end) styles.push('selected');
      if (this.edited.has(i)) styles.push('edited');
      const name = this.fields.get(i)?.name;
      const tip = group ? group.path + (name ? '.' + name : '') : '0x' + hex(i);
      html.push(`<b data-offset="${i}" title="${tip}" class="${styles.join(' ')}">${bytes[this.data[i]]}</b>`);
      if (col === 15) html.push('</div>');
    }
    rows.style.top = first * this.height + 'px';
    rows.innerHTML = html.join('');
  }
}
