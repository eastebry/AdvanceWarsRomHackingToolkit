import {hex, HexView} from './hex.js';
import {ObjectList} from './objects.js';

const byId = id => document.getElementById(id);
const units = byId('units');
const fields = byId('fields');
const player = byId('player');
let doc, view, objects, group, original;
let pending = Promise.resolve();
let editFailed = false;
let errorTimer;

function report(message) {
  const box = byId('message');
  box.textContent = message;
  box.hidden = false;
  clearTimeout(errorTimer);
  errorTimer = setTimeout(() => box.hidden = true, 5500);
}

// Open and edit requests are serialized by the editor's pending change queue.
let worker;
function request(action, body = {}) {
  return new Promise((resolve, reject) => {
    worker ??= new Worker(new URL('./worker.js', import.meta.url), {type: 'module'});
    worker.onmessage = ({data}) => {
      if (data.error) reject(Error(data.error));
      else resolve(data.result);
    };
    worker.onerror = () => {
      worker.terminate();
      worker = null;
      reject(Error('Could not start the Python editor. Check the offline setup and reload.'));
    };
    worker.postMessage({action, ...body});
  });
}

async function openRom(file) {
  if (!file || byId('browse').disabled) return;
  if (!/\.gba$/i.test(file.name) || file.size !== 8 * 1024 * 1024) {
    return report('Choose an 8 MiB Advance Wars 2 .gba file.');
  }
  await pending;
  if (view?.edited.size && !confirm('Discard your changes and open another ROM?')) return;
  byId('message').hidden = true;
  byId('browse').disabled = byId('replace').disabled = true;
  byId('editor').inert = byId('toolbar').inert = true;
  try {
    byId('browseLabel').textContent = 'Opening ROM…';
    const data = new Uint8Array(await file.arrayBuffer());
    doc = await request('open', {rom: data});
    editFailed = false;
    original = data.slice();
    byId('filename').textContent = file.name;
    byId('title').textContent = doc.title;
    byId('model').textContent = doc.model;
    byId('welcome').hidden = true;
    for (const id of ['editor', 'toolbar', 'status']) byId(id).hidden = false;
    units.replaceChildren();
    for (const [id, name] of Object.entries(doc.units)) units.add(new Option(name, id));
    objects = new ObjectList(doc.groups, selectGroup);
    view = new HexView(data, doc.groups, selectByte);
    updateToolbar({});
    selectGroup(doc.groups.find(item => item.label === 'Unit'));
  } catch (error) {
    report(error.message);
  } finally {
    byId('browseLabel').textContent = 'Choose ROM';
    byId('browse').disabled = byId('replace').disabled = false;
    byId('editor').inert = byId('toolbar').inert = false;
  }
}

byId('browse').onclick = byId('replace').onclick = () => byId('romFile').click();
byId('romFile').onchange = event => {
  openRom(event.target.files[0]);
  event.target.value = '';
};
const drop = byId('drop');
drop.ondragover = event => {
  event.preventDefault();
  drop.classList.add('hover');
};
drop.ondragleave = () => drop.classList.remove('hover');
drop.ondrop = event => {
  event.preventDefault();
  drop.classList.remove('hover');
  if (!byId('browse').disabled) openRom(event.dataTransfer.files[0]);
};

function switchView(tab) {
  const hexMode = tab === byId('hexTab');
  for (const button of byId('views').children) {
    const selected = button === tab;
    button.setAttribute('aria-selected', selected);
    button.tabIndex = selected ? 0 : -1;
    byId(button.getAttribute('aria-controls')).hidden = !selected;
  }
  for (const id of ['jump', 'locate', 'byteCount']) byId(id).hidden = !hexMode;
  byId('search').hidden = byId('objectCount').hidden = hexMode;
  if (hexMode) {
    view.resize();
    view.reveal();
  } else objects.reveal();
}
for (const tab of byId('views').children) {
  tab.onclick = () => switchView(tab);
  tab.onkeydown = event => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    let target = tab.nextElementSibling || tab.previousElementSibling;
    if (event.key === 'Home') target = byId('hexTab');
    if (event.key === 'End') target = byId('objectsTab');
    target.focus();
    switchView(target);
  };
}

function selectUnit(id) {
  const groups = doc.groups.filter(item => item.unit === id);
  selectGroup(groups.find(item => item.label === group.label) || groups[0]);
}
units.onchange = () => selectUnit(units.value);
byId('next').onclick = () => selectUnit(units.options[(units.selectedIndex + 1) % units.length].value);
byId('prev').onclick = () => selectUnit(units.options[(units.selectedIndex + units.length - 1) % units.length].value);

function selectGroup(target, offset) {
  group = target;
  const container = !group.unit;
  for (const id of ['prev', 'next', 'units', 'tabs']) byId(id).hidden = container;
  byId('structName').hidden = !container;
  byId('structName').textContent = group.name;
  if (!container) units.value = group.unit;
  const tabs = byId('tabs');
  tabs.replaceChildren();
  for (const item of doc.groups.filter(item => item.unit && item.unit === group.unit)) {
    const button = document.createElement('button');
    button.className = item.label.toLowerCase();
    button.classList.toggle('active', item === group);
    button.textContent = item.label;
    button.onclick = () => selectGroup(item);
    tabs.append(button);
  }
  const header = byId('object');
  header.className = group.label.toLowerCase();
  header.firstElementChild.textContent = group.type;
  header.lastElementChild.textContent = '0x' + hex(group.offset) + ' · ' + group.size + ' bytes';
  if (container) {
    fields.replaceChildren(...group.children.map(memberRow));
    fields.scrollTop = 0;
    selectField(null, offset ?? group.offset, true);
    return;
  }
  fields.replaceChildren(...group.fields.map(fieldRow));
  fields.scrollTop = 0;
  const first = group.fields.find(f => f.name === 'price') || group.fields[0];
  selectField(offset === undefined ? first : view.fields.get(offset), offset ?? first.offset, true);
}

function memberRow(child) {
  const button = document.createElement('button');
  button.className = 'member ' + child.label.toLowerCase();
  const type = document.createElement('small');
  type.textContent = child.type;
  button.append(child.name, type, '›');
  button.onclick = () => selectGroup(child);
  return button;
}

function fieldRow(field) {
  const label = byId('row').content.firstElementChild.cloneNode(true);
  const input = label.querySelector('input');
  label.id = 'f' + field.offset;
  const name = field.name.replaceAll('_', ' ');
  label.querySelector('span').textContent = doc.units[field.name] || name[0].toUpperCase() + name.slice(1);
  label.querySelector('small').textContent = field.type;
  if (field.readonly) {
    input.type = 'text';
    input.readOnly = true;
  } else if (field.type === 'Bool') {
    input.type = 'checkbox';
  } else {
    input.max = field.max;
  }
  displayValue(label, field);
  input.onfocus = () => selectField(field, field.offset);
  input.onkeydown = event => {
    if (event.key === 'Escape') displayValue(label, field);
    if (['Escape', 'Enter'].includes(event.key)) input.blur();
  };
  input.onchange = () => {
    const value = input.type === 'checkbox' ? input.checked : input.valueAsNumber;
    if (!input.checkValidity() || !Number.isFinite(Number(value))) {
      editFailed = true;
      report('Enter a whole number from 0 to ' + field.max + '.');
      displayValue(label, field);
      return;
    }
    change('edit', {offset: field.offset, value});
  };
  return label;
}

function displayValue(label, field) {
  const input = label.querySelector('input');
  if (input.type === 'checkbox') input.checked = field.value;
  else input.value = field.value;
  const modified = view.data.subarray(field.offset, field.offset + field.size)
    .some((byte, i) => byte !== original[field.offset + i]);
  label.classList.toggle('edited', modified);
}

function selectField(field, offset, center = false) {
  fields.querySelector('.active')?.classList.remove('active');
  const label = field && byId('f' + field.offset);
  if (label) {
    label.classList.add('active');
    label.scrollIntoView({block: 'nearest'});
  }
  const owner = view.objects.has(offset) ? group : null;
  objects.highlight(owner);
  view.highlight(owner, field, offset, center);
  if (owner && !owner.unit) {
    byId('fieldName').textContent = owner.path;
    byId('position').textContent = owner.children.length + ' objects';
    byId('hint').textContent = 'Select a member to inspect its fields.';
    return;
  }
  const name = byId('fieldName');
  name.textContent = field ? group.path + '.' : 'Unmapped byte';
  if (field) {
    if (group.linked) name.append(document.createElement('wbr'), 'dereference().');
    name.append(document.createElement('wbr'), field.name);
  }
  byId('position').textContent = '0x' + hex(field?.offset ?? offset) + ' · ' + (field?.size ?? 1) + ' B';
  byId('hint').textContent = field ? field.hint || (field.type === 'Bool'
    ? 'Toggle to enable or disable.' : 'Whole number from 0 to ' + field.max + '.')
    : 'This byte has no editable field in the current ROM model.';
}

function selectByte(offset) {
  const target = view.objects.get(offset);
  const shared = target?.linked && group.linked && target.offset === group.offset;
  if (target && target !== group && !shared) selectGroup(target, offset);
  else selectField(view.fields.get(offset), offset);
}

byId('jump').onsubmit = event => {
  event.preventDefault();
  const value = byId('address').value.trim();
  const offset = parseInt(value, 16);
  if (!/^(0x)?[0-9a-f]+$/i.test(value) || offset >= view.data.length) {
    return report('Enter a hex offset from 000000 to ' + hex(view.data.length - 1) + '.');
  }
  selectByte(offset);
};
byId('locate').onclick = () => view.reveal();

function updateToolbar(patch) {
  byId('undo').disabled = !patch.undo;
  byId('redo').disabled = !patch.redo;
  const n = view.edited.size;
  byId('changes').textContent = n ? n + (n === 1 ? ' byte edited' : ' bytes edited') : 'No edits';
  byId('changes').classList.toggle('dirty', n > 0);
}

// A click on Run or Export can immediately follow the blur that saves a field.
function change(action, body = {}) {
  pending = pending.then(async () => {
    const patch = await request(action, body);
    editFailed = false;
    byId('message').hidden = true;
    const field = view.fields.get(patch.offset);
    field.value = patch.value;
    view.data.set(patch.data, patch.offset);
    patch.data.forEach((byte, i) => {
      const at = patch.offset + i;
      if (byte !== original[at]) view.edited.add(at);
      else view.edited.delete(at);
    });
    updateToolbar(patch);
    if (action !== 'edit') selectByte(patch.offset);
    const label = byId('f' + patch.offset);
    if (label) displayValue(label, field);
    view.draw();
  }).catch(error => {
    editFailed = true;
    report(error.message);
    const label = byId('f' + body.offset);
    if (label) displayValue(label, view.fields.get(body.offset));
  });
}
byId('undo').onclick = () => change('undo');
byId('redo').onclick = () => change('redo');
document.onkeydown = event => {
  if (!doc || byId('editor').inert || player.open || event.target.matches('input')) return;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
    event.preventDefault();
    byId(event.shiftKey ? 'redo' : 'undo').click();
  }
};

async function editsReady() {
  await pending;
  if (!editFailed) return true;
  editFailed = false;
  report('The last change was rejected. Check the field before continuing.');
  return false;
}

byId('export').onclick = async () => {
  if (!await editsReady()) return;
  const filename = byId('filename').textContent.replace(/\.gba$/i, '-edited.gba');
  // The hex view already contains the bytes returned by every Python edit.
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([view.data], {type: 'application/octet-stream'}));
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
};

byId('run').onclick = async () => {
  if (!await editsReady()) return;
  if (!document.createElement('canvas').getContext('webgl2')) {
    return report('Run needs WebGL 2. Try a browser with hardware acceleration enabled.');
  }
  player.showModal();
  const frame = player.querySelector('iframe');
  frame.onload = () => {
    const host = frame.contentWindow;
    // The player accepts a File directly. Keep the game inside the iframe.
    host.EJS_gameUrl = new host.File([view.data], 'preview.gba');
    host.EJS_player = '#game';
    host.EJS_gameName = 'preview';
    host.EJS_core = 'gba';
    host.EJS_pathtodata = new URL('./data/', document.baseURI).href;
    host.EJS_startOnLoaded = true;
    host.EJS_disableDatabases = true;
    host.EJS_disableAutoLang = false;
    const script = host.document.createElement('script');
    script.src = './data/loader.js';
    host.document.body.append(script);
    frame.focus();
  };
  frame.srcdoc = '<style>body { margin: 0 } #game { height: 100vh }</style><div id="game"></div>';
};
byId('close').onclick = () => player.close();
player.onclose = () => {
  const frame = player.querySelector('iframe');
  frame.onload = null;
  frame.removeAttribute('srcdoc');
};
