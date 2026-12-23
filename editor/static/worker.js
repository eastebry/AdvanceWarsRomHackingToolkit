import {loadPyodide} from './pyodide/pyodide.mjs';

async function loadEditor() {
  const python = await loadPyodide();
  const archive = await fetch('./editor.zip');
  if (!archive.ok) throw Error('Could not load the editor library.');
  python.unpackArchive(await archive.arrayBuffer(), 'zip');
  return python.pyimport('editor.browser');
}

let editor;
self.onmessage = async ({data}) => {
  try {
    editor ??= await loadEditor();
    self.postMessage(editor.handle(data));
  } catch (error) {
    console.error(error);
    self.postMessage({error: 'Could not process the ROM. Reload the editor and try again.'});
  }
};
