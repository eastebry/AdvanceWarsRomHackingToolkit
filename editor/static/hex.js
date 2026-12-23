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
    this.fields = new Map();
    // Nested damage matrices take precedence over their parent unit.
    for (const group of groups) {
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
    this.start = field?.offset ?? offset;
    this.end = this.start + (field?.size ?? 1);
    address.value = hex(offset);
    const top = Math.floor(offset / 16) * this.height;
    if (center || top < scroller.scrollTop || top + this.height > scroller.scrollTop + scroller.clientHeight) {
      scroller.scrollTop = Math.max(0, top - 2 * this.height);
    }
    this.draw();
  }

  draw() {
    const first = Math.floor(scroller.scrollTop / this.height);
    const count = Math.ceil(scroller.clientHeight / this.height) + 1;
    const end = Math.min(this.data.length, (first + count) * 16);
    const html = [];
    for (let i = first * 16; i < end; i++) {
      const col = i % 16;
      if (!col) html.push('<div class="hexrow"><span>' + hex(i, 8) + '</span>');
      const group = this.objects.get(i);
      const styles = [];
      if (group) {
        styles.push('mapped', group.label.toLowerCase());
        if (group.offset === this.active?.offset) styles.push('active');
        if (!col || this.objects.get(i - 1) !== group) styles.push('l');
        if (col === 15 || this.objects.get(i + 1) !== group) styles.push('r');
        if (this.objects.get(i - 16) !== group) styles.push('t');
        if (this.objects.get(i + 16) !== group) styles.push('b');
      }
      if (i >= this.start && i < this.end) styles.push('selected');
      if (this.edited.has(i)) styles.push('edited');
      const name = this.fields.get(i)?.name ?? '';
      const tip = group ? group.unit + '.' + group.label + '.' + name : '0x' + hex(i);
      html.push(`<b data-offset="${i}" title="${tip}" class="${styles.join(' ')}">${bytes[this.data[i]]}</b>`);
      if (col === 15) html.push('</div>');
    }
    rows.style.top = first * this.height + 'px';
    rows.innerHTML = html.join('');
  }
}
