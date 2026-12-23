import {hex} from './hex.js';

const panel = document.querySelector('#objectsPanel');
const path = document.querySelector('#path');
const body = document.querySelector('#objects tbody');
const headers = document.querySelectorAll('#objects [data-sort]');
const query = document.querySelector('#query');

export class ObjectList {
  constructor(groups, select) {
    this.select = select;
    this.expanded = new Set();
    this.rows = new Map();
    this.sort = 'tree';
    this.direction = 1;
    query.value = '';

    // The document lists each parent before its members.
    const byPath = new Map();
    for (const group of groups) {
      const parent = byPath.get(group.parent);
      group.children = [];
      group.ancestors = parent ? [...parent.ancestors, parent] : [];
      if (parent) parent.children.push(group);
      else this.expanded.add(group);
      byPath.set(group.path, group);
      this.rows.set(group, this.makeRow(group));
    }
    const branch = group => [group, ...group.children.flatMap(branch)];
    this.tree = groups.filter(group => !group.parent).flatMap(branch);
    for (const button of headers) button.onclick = () => this.orderBy(button.dataset.sort);
    query.oninput = () => {
      this.render();
      if (!query.value) this.reveal();
    };
    this.orderBy('tree');
  }

  makeRow(group) {
    const row = document.querySelector('#objectRow').content.firstElementChild.cloneNode(true);
    row.className = group.label.toLowerCase();
    row.style.setProperty('--depth', group.ancestors.length);
    const toggle = row.querySelector('.expand');
    toggle.setAttribute('aria-label', 'Toggle ' + group.name);
    toggle.onclick = () => {
      if (this.expanded.has(group)) this.expanded.delete(group);
      else this.expanded.add(group);
      this.render();
    };
    const choose = row.querySelector('.choose');
    const prefix = group.ancestors.map(item => item.name).join(' › ');
    row.dataset.search = [prefix, group.name, group.type, group.path].join(' ').toLowerCase();
    choose.querySelector('span').textContent = prefix ? prefix + ' › ' : '';
    choose.querySelector('strong').textContent = group.name;
    choose.title = group.path;
    choose.onclick = () => this.select(group);
    if (group.linked) {
      row.classList.add('linked');
      choose.title += ' (linked by pointer)';
    }
    row.querySelector('.kind').textContent = group.type;
    row.querySelector('.offset').textContent = '0x' + hex(group.offset);
    row.querySelector('.size').textContent = group.size + ' B';
    return row;
  }

  orderBy(key) {
    if (key === 'tree') query.value = '';
    this.direction = key === this.sort && key !== 'tree' ? -this.direction : 1;
    this.sort = key;
    for (const button of headers) {
      const active = button.dataset.sort === key;
      const th = button.parentElement;
      th.removeAttribute('aria-sort');
      if (active && key !== 'tree') {
        th.setAttribute('aria-sort', this.direction === 1 ? 'ascending' : 'descending');
      }
    }
    const groups = [...this.tree];
    if (key !== 'tree') {
      groups.sort((a, b) => {
        const diff = key === 'type' ? a.type.localeCompare(b.type) : a[key] - b[key];
        return diff * this.direction || a.offset - b.offset;
      });
    }
    body.replaceChildren(...groups.map(group => this.rows.get(group)));
    this.render();
    this.reveal();
  }

  render() {
    const filter = query.value.trim().toLowerCase();
    const flat = this.sort !== 'tree' || !!filter;
    body.classList.toggle('flat', flat);
    headers[0].setAttribute('aria-pressed', !flat);
    let count = 0;
    for (const [group, row] of this.rows) {
      row.hidden = flat ? !row.dataset.search.includes(filter)
        : group.ancestors.some(item => !this.expanded.has(item));
      const toggle = row.querySelector('.expand');
      toggle.hidden = flat || !group.children.length;
      toggle.setAttribute('aria-expanded', this.expanded.has(group));
      if (!row.hidden) count++;
    }
    document.querySelector('#noMatches').hidden = count > 0;
    document.querySelector('#objectCount').textContent = filter
      ? count + ' of ' + this.rows.size + ' objects' : this.rows.size + ' objects';
  }

  highlight(group) {
    if (this.active === group) return;
    this.rows.get(this.active)?.removeAttribute('aria-current');
    for (const item of this.active?.ancestors || []) this.rows.get(item).classList.remove('ancestor');
    this.active = group;
    path.replaceChildren();
    if (!group) {
      path.textContent = 'Unmapped byte';
      return;
    }
    for (const item of [...group.ancestors, group]) {
      if (item.parent) path.append(item.linked ? 'via pointer' : '›');
      const button = document.createElement('button');
      button.className = item.label.toLowerCase();
      button.textContent = item.name;
      button.title = item.path;
      const type = document.createElement('small');
      type.textContent = item.type;
      button.append(type);
      button.onclick = () => this.select(item);
      path.append(button);
    }
    path.scrollLeft = path.scrollWidth;
    const row = this.rows.get(group);
    row.setAttribute('aria-current', 'true');
    if (query.value && row.hidden) query.value = '';
    for (const item of group.ancestors) {
      this.expanded.add(item);
      this.rows.get(item).classList.add('ancestor');
    }
    if (group.children.length) this.expanded.add(group);
    this.render();
    this.reveal();
  }

  reveal() {
    if (!panel.hidden) this.rows.get(this.active)?.scrollIntoView({block: 'nearest'});
  }
}
